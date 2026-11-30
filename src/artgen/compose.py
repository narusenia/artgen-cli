"""`artgen compose`: a background and a character from different models, put together, then redrawn lightly as one picture.

compose.json:

    {"background": {"workflow": "krea2_hires", "prompt": "..."},      # a job, or {"file": "<picture>"}
     "character":  {"preset": "mia/stance"},                          # a job (cut out with rembg), or {"file": "<picture>"}
     "place": {"x": 0.5, "y": 1.0, "scale": 0.8},                      # bottom centre of the character, height vs background
     "blend": {"denoise": 0.3},                                        # img2img over the composite; false to skip
     "tag": "shrine"}

Job stages run in one Modal session. The blend takes the character job's workflow, model, prompt and references,
so the finished picture is painted like the character. The i-th background goes with the i-th character;
a file stage goes with every picture of the other. Every stage's pictures are kept in the output folder.
"""

import io
import json
import tempfile
import time
from datetime import datetime
from pathlib import Path

from PIL import Image

from artgen import gen, models, runs, workflow
from artgen.project import Project

PLACE = {"x": 0.5, "y": 1.0, "scale": 0.8}
# Character job keys the blend does not take over: the cut-out, the size (the composite sets it) and the passes that only made the character.
# A blend redraws once; the passes a multi-pass character workflow adds would redo its upscale and detailers.
SINGLE_PASS = {"anima_hires_detailer": "anima_t2i", "sdxl_hires_detailer": "sdxl_txt2img", "sdxl_hires_eyes": "sdxl_txt2img",
               "krea2_hires": "krea2_t2i"}
NOT_BLENDED = {"rembg", "upscale", "tag", "n", "image", "mask", "denoise", "width", "height", "control", "stages", "seed"}


def place(background: Image.Image, character: Image.Image, x: float, y: float, scale: float) -> Image.Image:
    """The character, scaled to `scale` of the background's height, with its bottom centre at (x, y) of the background."""
    h = max(1, round(background.height * scale))
    ch = character.convert("RGBA").resize((max(1, round(character.width * h / character.height)), h), Image.LANCZOS)
    out = background.convert("RGB")
    out.paste(ch, (round(x * out.width - ch.width / 2), round(y * out.height - ch.height)), ch)
    return out


def _jobs(project: Project, stage: dict, extra: dict) -> list[dict]:
    return gen.plan(project, project.gen, stage | extra)  # a given seed replaces a preset's seeds, as in gen


def _transparent(path: str) -> bool:
    with Image.open(path) as im:
        return im.convert("RGBA").getchannel("A").getextrema()[0] < 255


def _pictures(stage: dict) -> int:
    """How many pictures a stage gives: n per job, one for a file or a post / edit job."""
    if "file" in stage:
        return 1
    return sum(1 if j["workflow"] in ("post", "ph3_edit") else j["n"] for j in stage["jobs"])


def plan(project: Project, spec: dict) -> dict:
    """The jobs of every stage, checked before a GPU is rented; the blend is checked against a stand-in picture."""
    if unknown := set(spec) - {"background", "character", "place", "blend", "tag", "seed"}:
        raise SystemExit(f"unknown compose keys {sorted(unknown)}")
    if not spec.get("background") or not spec.get("character"):
        raise SystemExit("compose needs background and character")
    if bad := set(spec.get("place", {})) - set(PLACE):
        raise SystemExit(f"unknown keys in place: {sorted(bad)}")
    seed = {"seed": spec["seed"]} if "seed" in spec else {}
    stages = {}
    for name, extra in (("background", seed), ("character", seed | {"rembg": True})):
        s = spec[name]
        if "file" in s:
            if set(s) != {"file"}:
                raise SystemExit(f"{name}: a file stage takes only file")
            stages[name] = {"file": str(project.resolve(s["file"]))}
            try:  # a missing or broken picture fails here, not after a GPU is rented
                Image.open(stages[name]["file"]).verify()
            except OSError as e:
                raise SystemExit(f"{name}: cannot read {s['file']}: {e}")
            if name == "character" and not _transparent(stages[name]["file"]):  # cut it out first
                stages[name]["cutout"] = project.gen | {"workflow": "post", "image": stages[name]["file"], "rembg": True,
                                                        "prompt": "", "tag": "", "n": 1}
        else:
            stages[name] = {"jobs": _jobs(project, s, extra)}
    blend = spec.get("blend", {})
    if blend is not False:
        base = stages["character"]["jobs"][0] if "jobs" in stages["character"] else {"workflow": project.gen["workflow"]}
        base = base | {"workflow": SINGLE_PASS.get(base["workflow"], base["workflow"])}
        job = project.gen | {k: v for k, v in base.items() if k not in NOT_BLENDED} | {"denoise": 0.3} | seed | blend | {"n": 1}
        if not job.get("prompt"):
            raise SystemExit("blend needs a prompt when the character is a file")
        stages["blend"] = job
    bg, ch = _pictures(stages["background"]), _pictures(stages["character"])
    if bg != ch and "file" not in stages["background"] and "file" not in stages["character"]:
        raise SystemExit(f"{bg} backgrounds and {ch} characters: the i-th of each go together, so give both the same n")
    return stages


def run(project: Project, spec: dict, gpu: str, out: Path | None = None, backend: str | None = None, dry_run: bool = False) -> Path | None:
    out = out or project.out
    backend = backend or project.comfy["backend"]
    if backend == "modal":
        project.check_gpu(gpu)
    stages = plan(project, spec)
    cat = models.catalog(project.models, str(project.root / "artgen.toml"))
    dirs = [project.workflows] if project.workflows else []
    todo = [j for n in ("background", "character") for j in stages[n].get("jobs", [])]
    if "cutout" in stages["character"]:
        todo.append(stages["character"]["cutout"])
    if backend == "modal" and any(j.get("gpu", gpu) != gpu for j in todo + [stages.get("blend", {})]):
        raise SystemExit(f"a compose stage asks for a different gpu than {gpu}")
    built = [workflow.build(j, cat, dirs) for j in todo]
    with tempfile.TemporaryDirectory() as tmp:
        if "blend" in stages:
            stand_in = Path(tmp, "composite.png")
            Image.new("RGB", (8, 8)).save(stand_in)
            built.append(workflow.build(stages["blend"] | {"image": str(stand_in)}, cat, dirs))
    if dry_run:
        print(json.dumps(stages, ensure_ascii=False, indent=2))
        return None
    wanted = list({m["key"]: m for wf, _ in built for m in models.resolve(wf, cat)}.values())
    if nc := models.noncommercial(wanted):
        print(f"note: non-commercial weights in this run: {', '.join(nc)}")

    dest = gen.folder(out, datetime.now().strftime("%Y%m%d-%H%M%S") + "_compose" + (f"_{spec['tag']}" if spec.get("tag") else ""))
    dest.mkdir(parents=True)
    total = len(todo) + (max(_pictures(stages["background"]), _pictures(stages["character"])) if "blend" in stages else 0)
    with runs.marker(out, {"jobs": total}) as record, gen._session(project, gpu, backend, wanted) as call:
        t0, done = time.time(), 0

        def step(name: str, job: dict) -> list[bytes]:
            nonlocal done
            wf, inputs = workflow.build(job, cat, dirs)
            models.resolve(wf, cat)
            pics = [data for n, data in call(wf, inputs) if n.startswith("artgen")]
            done += 1
            record()
            print(f"[{done}/{total}] {name}: {len(pics)} pictures, {time.time() - t0:.0f}s")
            return pics

        def pictures(name: str) -> list[Image.Image]:
            if "file" in stages[name]:
                if "cutout" in stages[name]:
                    return [Image.open(io.BytesIO(b)) for b in step("character cut-out", stages[name]["cutout"])]
                return [Image.open(stages[name]["file"])]
            return [Image.open(io.BytesIO(b)) for j in stages[name]["jobs"] for b in step(name, j)]

        backgrounds, characters = pictures("background"), pictures("character")
        if not backgrounds or not characters:
            raise RuntimeError("a stage returned no pictures")
        for name, pics in (("background", backgrounds), ("character", characters)):
            for i, im in enumerate(pics):
                im.save(dest / f"{name}_{i}.png")
        p = PLACE | spec.get("place", {})
        pairs = max(len(backgrounds), len(characters))
        for i in range(pairs):
            comp = place(backgrounds[i % len(backgrounds)], characters[i % len(characters)], p["x"], p["y"], p["scale"])
            comp.save(dest / f"composite_{i}.png")
            if "blend" in stages:
                (dest / f"blend_{i}.png").write_bytes(step(f"blend {i + 1}/{pairs}", stages["blend"] | {"image": str(dest / f"composite_{i}.png")})[0])
        (dest / "compose.json").write_text(json.dumps(spec | {"stages": stages}, ensure_ascii=False, indent=2))
        record(dest, step=False)
    print(f"-> {dest}")
    return dest
