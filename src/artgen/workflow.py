"""Fills a bundled ComfyUI workflow (API format) with one job's values."""

import hashlib
import json
from importlib.resources import files
from pathlib import Path

from artgen import models


# Node ids shared by the bundled workflows (see docs/workflows.md); loaders are found by class instead.
LATENT, POS, NEG, SAMPLER, HIRES_SAMPLER = "5", "6", "7", "3", "13"
STAGE1_DECODE, STAGE2_DECODE = "10", "14"
# Main model loaders: the volume folder its weights live in, and the input that names them.
LOADERS = {"CheckpointLoaderSimple": ("checkpoints", "ckpt_name"), "UNETLoader": ("diffusion_models", "unet_name"),
           "UnetLoaderGGUF": ("diffusion_models", "unet_name")}
# Every key a job may carry; GEN_ONLY ones need a workflow that samples (not post or ph3_edit).
GEN_ONLY = {"mask", "denoise", "ref", "ref_mask", "ref_model", "ref_weight", "ref_end_at", "ref_weight_type", "ref_embeds_scaling",
            "ref_hires", "refs", "ref_mode", "ref_fidelity", "artists", "control", "loras", "stages", "steps", "cfg", "sampler", "scheduler", "model", "hires", "detailer"}
JOB_KEYS = {"prompt", "negative", "seed", "width", "height", "n", "tag", "workflow", "style", "gpu", "image", "upscale", "rembg",
            "images", "megapixels", *GEN_ONLY}
# Keys that only one family of main model can take (models.toml `arch`); ref itself works for both.
ARCH_ONLY = {"sdxl": {"ref_mask", "ref_model", "ref_weight_type", "ref_embeds_scaling", "ref_hires"},
             "anima": {"refs", "ref_mode", "ref_fidelity", "artists"}}
# Underlay types per family: ControlNet on SDXL, ControlNet-LLLite (a model patch) on Anima, a control LoRA on Krea 2.
CONTROL = {"sdxl": {"depth", "openpose"}, "anima": {"depth"}, "krea2": {"depth"}}
CLIP_LOADERS = ("CLIPLoader", "DualCLIPLoader", "CLIPLoaderGGUF", "DualCLIPLoaderGGUF")


def _sources(dirs=()) -> dict:
    """name -> workflow file; a work's directories come first and may replace a bundled workflow."""
    found = {}
    for d in [*dirs, files("artgen").joinpath("workflows")]:
        for p in d.iterdir() if d.is_dir() else []:
            if p.name.endswith(".json"):
                found.setdefault(p.name.removesuffix(".json"), p)
    return found


def names(dirs=()) -> list[str]:
    return sorted(_sources(dirs))


def _load(inputs: dict[str, bytes], path: str) -> str:
    p = Path(path)
    data = p.read_bytes()
    # named by content: two pictures with the same name, in one job or in jobs queued on one server, never replace each other
    name = f"{hashlib.sha256(data).hexdigest()[:12]}_{p.name}"
    inputs[name] = data
    return name


def loaders(wf: dict) -> dict:
    """Where the model, text encoder and VAE come from: one checkpoint, or separate UNET, CLIP and VAE loaders."""
    main = next((k for k, n in wf.items() if n["class_type"] in LOADERS), None)
    link = wf.get(SAMPLER, {}).get("inputs", {}).get("model")
    while isinstance(link, list) and link[0] in wf:  # follow the first sampler's model back to its loader
        if wf[link[0]]["class_type"] in LOADERS:
            main = link[0]
            break
        link = wf[link[0]]["inputs"].get("model")
    if main is None:
        return {}
    if wf[main]["class_type"] == "CheckpointLoaderSimple":
        return {"main": main, "model": [main, 0], "clip": [main, 1], "vae": [main, 2]}
    first = lambda *classes: next(([k, 0] for k, n in wf.items() if n["class_type"] in classes), None)
    return {"main": main, "model": [main, 0], "clip": first(*CLIP_LOADERS), "vae": first("VAELoader")}


def _check(job: dict, wf: dict) -> None:
    """Refuses keys the workflow would drop or wire wrongly, before a GPU is paid for."""
    if unknown := set(job) - JOB_KEYS:
        raise SystemExit(f"unknown job keys {sorted(unknown)}; known: {sorted(JOB_KEYS)}")
    has = {k for k in job if job[k] not in (None, False, "", [], {})}
    cannot = has & {"images", "megapixels"} if job["workflow"] != "ph3_edit" else set()
    if SAMPLER not in wf:  # post and ph3_edit
        cannot |= has & GEN_ONLY
    else:
        if STAGE2_DECODE not in wf:
            cannot |= has & {"stages", "ref_hires"}
        if not job.get("image"):
            cannot |= has & {"denoise", "mask"}
        if len(job.get("control", [])) > 3:  # node ids 50-58; 60 and up belong to upscale and rembg
            raise SystemExit("control takes at most three underlays")
        if job.get("refs") and "ref_weight" in job:
            raise SystemExit("with refs, give each picture its own weight instead of ref_weight")
    if cannot:
        raise SystemExit(f"workflow {job['workflow']} cannot use {sorted(cannot)}")


def _lllite(wf: dict, job: dict, inputs: dict) -> None:
    """Anima underlays: ControlNet-LLLite patches chained onto the model each KSampler reads.

    The first pass and a second pass can read different models (SnapRef patches only the first), so each distinct model
    gets its own chain: ids 52, 55, 58 for the first pass's, 100-102 for the other. FaceDetailers keep theirs:
    LLLite stretches the underlay to the latent it samples, which for a FaceDetailer is a crop of the face.
    """
    for i, c in enumerate(job.get("control", [])):
        wf[str(50 + 3 * i)] = {"class_type": "LoadImage", "inputs": {"image": _load(inputs, c["image"])}}
        wf[str(51 + 3 * i)] = {"class_type": "ModelPatchLoader", "inputs": {"name": f"$anima_lllite_{c.get('type', 'depth')}"}}
    samplers = sorted((k for k, n in wf.items() if n["class_type"] == "KSampler"), key=lambda k: k != SAMPLER)
    distinct = []
    for k in samplers:
        if wf[k]["inputs"]["model"] not in distinct:
            distinct.append(wf[k]["inputs"]["model"])
    if len(distinct) > 2:
        raise SystemExit(f"{job['workflow']}: control supports at most two different sampler models")
    ends = []
    for j, model in enumerate(distinct):
        for i, c in enumerate(job.get("control", [])):
            apply = str(52 + 3 * i) if j == 0 else str(100 + i)
            wf[apply] = {"class_type": "AnimaLLLiteApply", "inputs": {
                "model": model, "model_patch": [str(51 + 3 * i), 0], "image": [str(50 + 3 * i), 0], "strength": c.get("strength", 1.0),
                "start_percent": c.get("start_at", 0.0), "end_percent": c.get("end_at", 1.0)}}
            model = [apply, 0]
        ends.append(model)
    for k in samplers:
        wf[k]["inputs"]["model"] = ends[distinct.index(wf[k]["inputs"]["model"])]


def _krea2_control(wf: dict, job: dict, L: dict, inputs: dict) -> None:
    """Krea 2 underlay (facok/comfyui-krea2-controlnet): the depth picture, VAE-encoded at the first pass's size, rides on the model.

    The node scales the control latent to whatever latent a sampler draws, so a second pass at a larger size takes it too.
    Grayscale and per-picture min-max normalisation are the node's advice for the public depth LoRA.
    """
    if not job.get("control"):
        return
    c = job["control"][0]
    base = wf[SAMPLER]["inputs"]["model"]
    wf["50"] = {"class_type": "LoadImage", "inputs": {"image": _load(inputs, c["image"])}}
    wf["51"] = {"class_type": "Krea2ControlImageEncode", "inputs": {
        "control_image": ["50", 0], "vae": L["vae"], "latent": wf[SAMPLER]["inputs"]["latent_image"], "resize": "match_latent_size",
        "upscale_method": "lanczos", "crop": "center", "channel_mode": "grayscale", "normalize": "per_image_minmax", "invert": False,
        "batch_mode": "independent_images"}}
    wf["52"] = {"class_type": "Krea2ControlLoRALoader", "inputs": {
        "model": base, "lora_name": f"$krea2_{c.get('type', 'depth')}_control", "strength": c.get("strength", 1.0)}}
    wf["53"] = {"class_type": "Krea2ControlApply", "inputs": {"model": ["52", 0], "control_latent": ["51", 0]}}
    for node in wf.values():
        if node["class_type"] == "KSampler" and node["inputs"]["model"] == base:
            node["inputs"]["model"] = ["53", 0]


def _final(wf: dict) -> dict:
    """The SaveImage node that writes the finished picture."""
    return next(n for n in wf.values() if n["class_type"] == "SaveImage" and n["inputs"]["filename_prefix"] == "artgen")


def build(job: dict, cat: dict[str, dict] | None = None, dirs=()) -> tuple[dict, dict[str, bytes]]:
    """Returns the workflow, with models still as "$key" (see models.resolve), and the images its LoadImage nodes read.

    On Anima (arch anima) ref, or refs ([{image, weight}], up to three), goes through SnapRef with ref_mode
    (cs, char or style), ref_fidelity and ref_end_at; see _snapref. On SDXL a reference image (ref) drives IP-Adapter on the first sampler only, up to ref_end_at (default 0.6).
    ref_hires=true adds it to the second pass too; running it to the end, or into the second pass,
    left the reference's ground colour and flat shading in, like an unfinished drawing.

    Sampling: steps (first pass), cfg, sampler and scheduler (every pass), hires and detailer ({steps, denoise, cfg}
    for the second pass and the face/hand/eye passes; they win over cfg).

    Other job keys: image (img2img at denoise), mask (inpaint inside image; white is repainted),
    model (a [[model]] key that replaces the workflow's checkpoint or UNET), control (underlays: ControlNet on SDXL, ControlNet-LLLite depth on Anima), loras ([{model, strength}], models declared with folder "loras"),
    upscale (factor) and rembg (transparent background).
    The post workflow only loads image and applies upscale and rembg.
    ph3_edit edits image by the instruction in prompt with P-H3-Image; images adds pictures the instruction
    calls <Picture 2>, <Picture 3>, ...; megapixels sets the size of the edit (default 4).
    artists ("@a, @b", or weighted "1::@a, 2::@b") mixes artists on Anima through Anima-Artist-Mixer.
    """
    src = _sources(dirs)
    if job["workflow"] not in src:
        raise SystemExit(f"unknown workflow {job['workflow']!r}; choose from {sorted(src)}")
    wf = json.loads(src[job["workflow"]].read_text(encoding="utf-8"))
    _check(job, wf)
    cat = cat or models.catalog()
    scale = cat["upscaler"].get("scale", 4)
    if "25" in wf and wf["25"]["class_type"] == "UpscaleModelLoader":  # sdxl_hires_eyes: model upscale, then down to 1.5x
        wf["11"]["inputs"]["scale_by"] = 1.5 / scale
    inputs: dict[str, bytes] = {}
    if job["workflow"] == "ph3_edit":
        if not job.get("image"):
            raise SystemExit("ph3_edit needs image")
        wf["40"]["inputs"]["image"] = _load(inputs, job["image"])
        wf["31"]["inputs"]["megapixels"] = job.get("megapixels", 4.0)
        wf["30"]["inputs"]["prompt"] = job["prompt"]
        wf["33"]["inputs"]["noise_seed"] = job["seed"]
        for i, extra in enumerate(job.get("images", []), start=2):  # shortcut: n is ignored (one edit per job); repeat jobs for more
            wf[str(80 + i)] = {"class_type": "LoadImage", "inputs": {"image": _load(inputs, extra)}}
            wf["30"]["inputs"][f"images.image_{i}"] = [str(80 + i), 0]
        _post(wf, job, scale)
        return wf, inputs
    if job["workflow"] == "post":
        if not job.get("image"):
            raise SystemExit("the post workflow needs image")
        wf["40"]["inputs"]["image"] = _load(inputs, job["image"])
        _post(wf, job, scale)
        return wf, inputs

    L = loaders(wf)
    if key := job.get("model"):  # another weight of the same kind for the main loader (a checkpoint, or a UNET)
        folder, field = LOADERS[wf[L["main"]]["class_type"]]
        if key not in cat:
            raise SystemExit(f"unknown model {key!r}; declare it with [[model]]")
        if cat[key]["folder"] != folder:
            raise SystemExit(f"model {key!r} is in {cat[key]['folder']!r}; {job['workflow']} loads one from {folder!r}")
        if cat[key]["file"].endswith(".gguf") != (wf[L["main"]]["class_type"] == "UnetLoaderGGUF"):
            raise SystemExit(f"model {key!r} needs the {'GGUF' if cat[key]['file'].endswith('.gguf') else 'plain'} loader; pick the matching workflow")
        was = wf[L["main"]]["inputs"][field]
        before, after = (cat.get(was[1:], {}).get("arch") if was.startswith("$") else None), cat[key].get("arch")
        if before and after and before != after:
            raise SystemExit(f"model {key!r} is arch {after!r}; {job['workflow']} runs {before!r}")
        wf[L["main"]]["inputs"][field] = f"${key}"
    main = wf[L["main"]]["inputs"][LOADERS[wf[L["main"]]["class_type"]][1]]
    arch = cat.get(main[1:], {}).get("arch") if main.startswith("$") else None
    has = {k for k in job if job[k] not in (None, False, "", [], {})}
    cannot = has & set().union(*(keys for a, keys in ARCH_ONLY.items() if a != arch))
    if arch not in ARCH_ONLY:
        cannot |= has & {"ref"}
    if arch not in CONTROL:
        cannot |= has & {"control"}
    elif bad := {c.get("type", "depth") for c in job.get("control", [])} - CONTROL[arch]:
        raise SystemExit(f"{arch} takes control types {sorted(CONTROL[arch])}, not {sorted(bad)}")
    elif arch == "krea2" and job.get("control"):  # the node keeps one control latent and has no start or end
        if len(job["control"]) > 1:
            raise SystemExit("krea2 takes one control underlay")
        if bad := set(job["control"][0]) - {"image", "type", "strength"}:
            raise SystemExit(f"krea2 control takes image, type and strength, not {sorted(bad)}")
    if cannot:
        raise SystemExit(f"{job['workflow']} runs a {arch or 'unknown'} model (models.toml arch) and cannot use {sorted(cannot)}")
    loras = job.get("loras", [])
    if len(loras) > 10:  # their nodes take ids 90-99; 100 and up belong to the second underlay chain
        raise SystemExit(f"at most 10 loras, not {len(loras)}")
    for lo in loras:
        if cat.get(lo["model"], {}).get("folder") != "loras":
            raise SystemExit(f"unknown lora {lo['model']!r}; declare it with [[model]] and folder = \"loras\"")
    if loras and not L.get("clip"):
        raise SystemExit(f"{job['workflow']} has no CLIP loader for the LoRAs")
    triggers = [cat[lo["model"]]["trigger"] for lo in loras if cat[lo["model"]].get("trigger")]
    wf[POS]["inputs"]["text"] = ", ".join([job["prompt"], *triggers])
    if "text" in wf[NEG]["inputs"]:  # a distilled model at cfg 1 zeroes the negative out instead (krea2)
        wf[NEG]["inputs"]["text"] = job["negative"]
    wf[LATENT]["inputs"].update(width=job["width"], height=job["height"], batch_size=job["n"])
    if "steps" in job:  # first pass only; the second pass and the detailer keep the workflow's value
        wf[SAMPLER]["inputs"]["steps"] = job["steps"]
    for node in wf.values():
        i = node["inputs"]
        if "seed" in i:  # one seed for both passes and the detailer
            i["seed"] = job["seed"]
        for key, jk in (("cfg", "cfg"), ("sampler_name", "sampler"), ("scheduler", "scheduler")):
            if key in i and jk in job:
                i[key] = job[jk]
    for jk, nodes in (("hires", [HIRES_SAMPLER] if HIRES_SAMPLER in wf else []),
                      ("detailer", [k for k, n in wf.items() if n["class_type"] == "FaceDetailer"])):
        if jk not in job:
            continue
        if not nodes:
            raise SystemExit(f"{job['workflow']} has no {jk} pass")
        if bad := set(job[jk]) - {"steps", "denoise", "cfg"}:
            raise SystemExit(f"unknown keys in {jk}: {sorted(bad)}")
        for k in nodes:
            wf[k]["inputs"].update(job[jk])

    if job.get("image"):  # the picture is redrawn at the image's own size; width and height are ignored
        wf["40"] = {"class_type": "LoadImage", "inputs": {"image": _load(inputs, job["image"])}}
        wf["41"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["40", 0], "vae": L["vae"]}}
        latent = ["41", 0]
        if job.get("mask"):
            wf["43"] = {"class_type": "LoadImageMask", "inputs": {"image": _load(inputs, job["mask"]), "channel": "red"}}
            wf["44"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": latent, "mask": ["43", 0]}}
            latent = ["44", 0]
        wf["42"] = {"class_type": "RepeatLatentBatch", "inputs": {"samples": latent, "amount": job["n"]}}
        wf[SAMPLER]["inputs"]["latent_image"] = ["42", 0]
        wf[SAMPLER]["inputs"]["denoise"] = job.get("denoise", 0.9 if job.get("mask") else 0.55)
        del wf[LATENT]
    elif job.get("mask"):
        raise SystemExit("mask needs image")

    if arch == "anima" and (job.get("ref") or job.get("refs")):
        _snapref(wf, job, L, inputs)
    elif job.get("ref"):
        wf["20"] = {"class_type": "LoadImage", "inputs": {"image": _load(inputs, job["ref"])}}
        wf["21"] = {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file": f"$ipadapter_{job.get('ref_model', 'plus')}"}}
        wf["22"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "$clip_vision"}}
        wf["23"] = {"class_type": "IPAdapterAdvanced", "inputs": {
            "model": wf[SAMPLER]["inputs"]["model"], "ipadapter": ["21", 0], "image": ["20", 0], "clip_vision": ["22", 0],
            "weight": job.get("ref_weight", 0.6), "weight_type": job.get("ref_weight_type", "linear"), "combine_embeds": "concat",
            "start_at": 0.0, "end_at": job.get("ref_end_at", 0.6), "embeds_scaling": job.get("ref_embeds_scaling", "V only")}}
        if job.get("ref_mask"):  # white is where the reference applies
            wf["24"] = {"class_type": "LoadImageMask", "inputs": {"image": _load(inputs, job["ref_mask"]), "channel": "red"}}
            wf["23"]["inputs"]["attn_mask"] = ["24", 0]
        wf[SAMPLER]["inputs"]["model"] = ["23", 0]
        if job.get("ref_hires") and HIRES_SAMPLER in wf:
            wf[HIRES_SAMPLER]["inputs"]["model"] = ["23", 0]

    pos, neg = [POS, 0], [NEG, 0]
    if job.get("artists"):  # Anima-Artist-Mixer: each artist encoded on its own, mixed in cross-attention
        wf["32"] = {"class_type": "AnimaArtistPack", "inputs": {"clip": L["clip"], "artist_chain": job["artists"],
                                                                 "base_prompt": wf[POS]["inputs"]["text"]}}
        wf["33"] = {"class_type": "AnimaArtistCrossAttn", "inputs": {
            "model": wf[SAMPLER]["inputs"]["model"], "artist_pack": ["32", 0], "combine_mode": "output_avg",
            "fusion_mode": "interpolate", "strength": 1.0, "enabled": True, "apply_to_uncond": False, "uncond_strength": 1.0}}
        for node in wf.values():  # every pass reads the artists' prompt, so every pass needs the patched model
            if node["class_type"] in ("KSampler", "FaceDetailer"):
                node["inputs"]["model"] = ["33", 0]
        pos = ["33", 1]  # the prompt without artists, encoded by the pack
    if arch == "anima":  # LLLite patches the model, not the conditioning
        _lllite(wf, job, inputs)
    elif arch == "krea2":
        _krea2_control(wf, job, L, inputs)
    for i, c in enumerate(job.get("control", []) if arch == "sdxl" else []):  # each underlay chains onto the conditioning of every sampler
        img, loader, apply = (str(50 + 3 * i + k) for k in range(3))
        wf[img] = {"class_type": "LoadImage", "inputs": {"image": _load(inputs, c["image"])}}
        wf[loader] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": f"$controlnet_{c.get('type', 'depth')}"}}
        wf[apply] = {"class_type": "ControlNetApplyAdvanced", "inputs": {
            "positive": pos, "negative": neg, "control_net": [loader, 0], "image": [img, 0], "vae": L["vae"],
            "strength": c.get("strength", 0.7), "start_percent": c.get("start_at", 0.0), "end_percent": c.get("end_at", 0.8)}}
        pos, neg = [apply, 0], [apply, 1]
    for node in wf.values():
        if node["class_type"] in ("KSampler", "FaceDetailer"):
            node["inputs"].update(positive=pos, negative=neg)

    if loras:  # chain the LoRAs after the loaders and move everything that read them onto the last one
        last = str(90 + len(loras) - 1)
        for node in wf.values():
            for k, v in node["inputs"].items():
                if v == L["model"]:
                    node["inputs"][k] = [last, 0]
                elif v == L["clip"]:
                    node["inputs"][k] = [last, 1]
        model, clip = L["model"], L["clip"]
        for i, lo in enumerate(loras):
            s = lo.get("strength", 0.8)
            wf[str(90 + i)] = {"class_type": "LoraLoader", "inputs": {"model": model, "clip": clip,
                               "lora_name": f"${lo['model']}", "strength_model": s, "strength_clip": lo.get("strength_clip", s)}}
            model, clip = [str(90 + i), 0], [str(90 + i), 1]

    if job.get("stages") and STAGE2_DECODE in wf:  # keep both passes to see where a picture went wrong
        wf["30"] = {"class_type": "SaveImage", "inputs": {"filename_prefix": "stage1", "images": [STAGE1_DECODE, 0]}}
        wf["31"] = {"class_type": "SaveImage", "inputs": {"filename_prefix": "stage2", "images": [STAGE2_DECODE, 0]}}
    _post(wf, job, scale)
    return wf, inputs


def _snapref(wf: dict, job: dict, L: dict, inputs: dict[str, bytes]) -> None:
    """SnapRef keeps a character (cs, char) or only the painting style (style) of up to three pictures on Anima."""
    if job.get("ref") and job.get("refs"):
        raise SystemExit("give ref or refs, not both")
    refs = job.get("refs") or [{"image": job["ref"], "weight": job.get("ref_weight", 1.0)}]
    if not 1 <= len(refs) <= 3:
        raise SystemExit("refs takes one to three pictures")
    if job.get("ref_mode", "cs") not in ("cs", "char", "style"):
        raise SystemExit("ref_mode is cs (character and style), char or style")
    node = {"model": wf[SAMPLER]["inputs"]["model"], "clip": L["clip"], "vae": L["vae"], "adapter": "$snapref",
            "mode": job.get("ref_mode", "cs"), "ref_in_uncond": False, "ref_megapixels": 1.0,
            "fidelity": job.get("ref_fidelity", 1.0), "ref_end": job.get("ref_end_at", 1.0)}
    for i, (r, img) in enumerate(zip(refs, ("20", "26", "27")), start=1):
        wf[img] = {"class_type": "LoadImage", "inputs": {"image": _load(inputs, r["image"])}}
        node["image" if i == 1 else f"image_{i}"] = [img, 0]
        node[f"weight_{i}"] = r.get("weight", 1.0)
    wf["23"] = {"class_type": "SnapRef", "inputs": node}
    wf[SAMPLER]["inputs"]["model"] = ["23", 0]


def _post(wf: dict, job: dict, scale: float) -> None:
    """Upscale, then cut out, right before the final SaveImage."""
    save = _final(wf)
    if factor := job.get("upscale"):
        wf["60"] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": "$upscaler"}}
        wf["61"] = {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["60", 0], "image": save["inputs"]["images"]}}
        wf["62"] = {"class_type": "ImageScaleBy", "inputs": {"image": ["61", 0], "upscale_method": "lanczos", "scale_by": factor / scale}}
        save["inputs"]["images"] = ["62", 0]
    if job.get("rembg"):
        wf["70"] = {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": "$birefnet"}}
        wf["71"] = {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["70", 0], "image": save["inputs"]["images"]}}
        wf["72"] = {"class_type": "InvertMask", "inputs": {"mask": ["71", 0]}}  # JoinImageWithAlpha inverts it back
        wf["73"] = {"class_type": "JoinImageWithAlpha", "inputs": {"image": save["inputs"]["images"], "alpha": ["72", 0]}}
        save["inputs"]["images"] = ["73", 0]
