import tempfile
import unittest
from pathlib import Path

from artgen import models, workflow

BASE = {"prompt": "1girl", "negative": "", "seed": 5, "width": 832, "height": 1216, "n": 2, "tag": "", "workflow": "sdxl_hires_detailer"}


def plain(inputs: dict) -> list[str]:
    """Upload names without the content hash in front."""
    return sorted(n.split("_", 1)[1] for n in inputs)


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        for n in ("src.png", "mask.png", "depth.png", "pose.png"):
            (d / n).write_bytes(n.encode())
        self.d = d

    def tearDown(self):
        self.tmp.cleanup()

    def test_inpaint_feeds_masked_latent_to_first_sampler(self):
        wf, inputs = workflow.build(BASE | {"image": str(self.d / "src.png"), "mask": str(self.d / "mask.png")})
        s = wf[workflow.SAMPLER]["inputs"]
        self.assertEqual(s["latent_image"], ["42", 0])
        self.assertEqual(wf["42"]["inputs"]["samples"], ["44", 0])
        self.assertEqual(s["denoise"], 0.9)
        self.assertNotIn(workflow.LATENT, wf)
        self.assertEqual(plain(inputs), ["mask.png", "src.png"])

    def test_controls_chain_onto_every_sampler(self):
        control = [{"image": str(self.d / "depth.png")}, {"image": str(self.d / "pose.png"), "type": "openpose", "strength": 0.5}]
        wf, _ = workflow.build(BASE | {"control": control})
        self.assertEqual(wf["55"]["inputs"]["positive"], ["52", 0])
        self.assertEqual(wf["54"]["inputs"]["control_net_name"], "$controlnet_openpose")
        for n in wf.values():
            if n["class_type"] in ("KSampler", "FaceDetailer"):
                self.assertEqual((n["inputs"]["positive"], n["inputs"]["negative"]), (["55", 0], ["55", 1]))

    def test_post_upscales_then_cuts_out(self):
        wf, inputs = workflow.build(BASE | {"workflow": "post", "image": str(self.d / "src.png"), "upscale": 2, "rembg": True})
        self.assertEqual(wf["9"]["inputs"]["images"], ["73", 0])
        self.assertEqual(wf["71"]["inputs"]["image"], ["62", 0])
        self.assertEqual(wf["62"]["inputs"]["scale_by"], 0.5)
        self.assertEqual(plain(inputs), ["src.png"])

    def test_ph3_edit_takes_instruction_and_extra_pictures(self):
        job = BASE | {"workflow": "ph3_edit", "prompt": "Put the hat from <Picture 2> on her.", "image": str(self.d / "src.png"),
                      "images": [str(self.d / "pose.png")]}
        wf, inputs = workflow.build(job)
        c = wf["30"]["inputs"]
        self.assertEqual((c["prompt"], c["images.image_2"]), (job["prompt"], ["82", 0]))
        self.assertEqual(wf["33"]["inputs"]["noise_seed"], 5)
        self.assertEqual(sorted(m["key"] for m in models.resolve(wf, models.catalog())), ["ph3_model", "ph3_text_encoder", "ph3_vae"])
        self.assertEqual(plain(inputs), ["pose.png", "src.png"])

    def test_loras_chain_after_checkpoint_and_add_triggers(self):
        cat = models.catalog([{"key": "mia", "folder": "loras", "repo": "me/mia", "file": "mia.safetensors", "trigger": "mia_girl"},
                              {"key": "ink", "folder": "loras", "repo": "me/ink", "file": "ink.safetensors"}])
        wf, _ = workflow.build(BASE | {"loras": [{"model": "mia"}, {"model": "ink", "strength": 0.5}], "ref": str(self.d / "src.png")}, cat)
        self.assertEqual(wf[workflow.POS]["inputs"]["text"], "1girl, mia_girl")
        self.assertEqual(wf["91"]["inputs"]["model"], ["90", 0])
        self.assertEqual(wf["23"]["inputs"]["model"], ["91", 0])  # IP-Adapter sits on top of the LoRAs
        self.assertEqual(wf[workflow.POS]["inputs"]["clip"], ["91", 1])
        self.assertEqual(wf[workflow.STAGE1_DECODE]["inputs"]["vae"], ["4", 2])
        self.assertEqual(sorted(m["key"] for m in models.resolve(wf, cat))[:3], ["checkpoint", "clip_vision", "detector_face"])

    def test_hires_eyes_upscales_with_the_model_and_ends_with_the_eye_pass(self):
        cat = models.catalog([{"key": "upscaler", "folder": "upscale_models", "repo": "me/x2", "file": "x2.pth", "scale": 2}])
        wf, _ = workflow.build(BASE | {"workflow": "sdxl_hires_eyes"}, cat)
        self.assertEqual(wf["11"]["inputs"]["scale_by"], 0.75)
        self.assertEqual(wf["9"]["inputs"]["images"], ["28", 0])
        self.assertIn("detector_eyes", [m["key"] for m in models.resolve(wf, cat)])

    def test_resolve_names_models_and_reports_them(self):
        cat = models.catalog([{"key": "checkpoint", "folder": "checkpoints", "repo": "me/other", "file": "other.safetensors"}])
        wf, _ = workflow.build(BASE, cat)
        used = models.resolve(wf, cat)
        self.assertEqual(wf["4"]["inputs"]["ckpt_name"], "other.safetensors")
        self.assertEqual(wf["15"]["inputs"]["model_name"], "bbox/face_yolov8m.pt")
        self.assertEqual(sorted(m["key"] for m in used), ["checkpoint", "detector_face", "detector_hand"])
        wf = {"1": {"class_type": "CLIPTextEncode", "inputs": {"text": "$100 budget"}}}
        self.assertEqual(models.resolve(wf, cat), [])
        self.assertEqual(wf["1"]["inputs"]["text"], "$100 budget")
        with self.assertRaises(SystemExit):
            workflow.build(BASE | {"loras": [{"model": "x"}] * 11})

    def test_loaders_found_by_class_in_a_split_workflow(self):
        wf = {"4": {"class_type": "UNETLoader", "inputs": {}}, "11": {"class_type": "CLIPLoader", "inputs": {}},
              "12": {"class_type": "VAELoader", "inputs": {}}}
        self.assertEqual(workflow.loaders(wf), {"main": "4", "model": ["4", 0], "clip": ["11", 0], "vae": ["12", 0]})
        self.assertEqual(workflow.loaders({"9": {"class_type": "SaveImage", "inputs": {}}}), {})

    def test_model_replaces_the_main_loader_of_the_same_kind(self):
        cat = models.catalog([{"key": "noob", "folder": "checkpoints", "repo": "me/noob", "file": "noob.safetensors"},
                              {"key": "unet", "folder": "diffusion_models", "repo": "me/u", "file": "u.safetensors"}])
        wf, _ = workflow.build(BASE | {"model": "noob"}, cat)
        self.assertEqual(wf["4"]["inputs"]["ckpt_name"], "$noob")
        with self.assertRaises(SystemExit):
            workflow.build(BASE | {"model": "unet"}, cat)

    def test_sampling_keys_reach_their_passes(self):
        wf, _ = workflow.build(BASE | {"steps": 30, "cfg": 4.0, "scheduler": "karras", "hires": {"denoise": 0.3}, "detailer": {"steps": 12}})
        self.assertEqual([wf["3"]["inputs"][k] for k in ("steps", "cfg", "scheduler")], [30, 4.0, "karras"])
        self.assertEqual([wf["13"]["inputs"][k] for k in ("steps", "denoise", "scheduler")], [20, 0.3, "karras"])
        self.assertEqual([wf["17"]["inputs"][k] for k in ("steps", "denoise")], [12, 0.4])
        with self.assertRaises(SystemExit):
            workflow.build(BASE | {"workflow": "sdxl_txt2img", "hires": {"denoise": 0.3}})

    def test_a_work_adds_and_replaces_workflows(self):
        mine = self.d / "workflows"
        mine.mkdir()
        (mine / "post.json").write_text('{"40": {"class_type": "LoadImage", "inputs": {}}, '
                                        '"9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "artgen", "images": ["40", 0]}}, '
                                        '"8": {"class_type": "Note", "inputs": {}}}')
        (mine / "extra.json").write_text("{}")
        self.assertIn("extra", workflow.names([mine]))
        wf, _ = workflow.build(BASE | {"workflow": "post", "image": str(self.d / "src.png")}, dirs=[mine])
        self.assertIn("8", wf)

    def test_keys_the_workflow_cannot_use_are_refused(self):
        for job in (BASE | {"sheduler": "karras"},
                    BASE | {"workflow": "post", "image": str(self.d / "src.png"), "loras": [{"model": "x"}]},
                    BASE | {"workflow": "sdxl_txt2img", "stages": True},
                    BASE | {"images": [str(self.d / "src.png")]}):
            with self.assertRaises(SystemExit):
                workflow.build(job)
        split = self.d / "wf"
        split.mkdir()
        (split / "split.json").write_text('{"4": {"class_type": "UNETLoader", "inputs": {"unet_name": "plain.safetensors"}}, "3": {"class_type": "KSampler", "inputs": {}}}')
        with self.assertRaises(SystemExit):
            workflow.build(BASE | {"workflow": "split", "ref": str(self.d / "src.png")}, dirs=[split])

    def test_anima_img2img_and_loras_use_the_split_loaders(self):
        cat = models.catalog([{"key": "tweak", "folder": "loras", "repo": "me/t", "file": "t.safetensors"}])
        wf, _ = workflow.build(BASE | {"workflow": "anima_t2i", "image": str(self.d / "src.png"), "loras": [{"model": "tweak"}]}, cat)
        self.assertEqual(wf["41"]["inputs"]["vae"], ["12", 0])
        self.assertEqual((wf["90"]["inputs"]["model"], wf["90"]["inputs"]["clip"]), (["4", 0], ["11", 0]))
        self.assertEqual((wf["3"]["inputs"]["model"], wf["6"]["inputs"]["clip"]), (["90", 0], ["90", 1]))
        self.assertEqual(sorted(m["key"] for m in models.resolve(wf, cat)), ["anima", "anima_text_encoder", "anima_vae", "tweak"])

    def test_ref_on_anima_goes_through_snapref(self):
        job = BASE | {"workflow": "anima_t2i", "refs": [{"image": str(self.d / "src.png")}, {"image": str(self.d / "pose.png"), "weight": 0.4}],
                      "ref_mode": "style"}
        wf, inputs = workflow.build(job)
        s = wf["23"]["inputs"]
        self.assertEqual((wf["23"]["class_type"], s["mode"], s["image_2"], s["weight_2"]), ("SnapRef", "style", ["26", 0], 0.4))
        self.assertEqual((s["model"], s["vae"], wf["3"]["inputs"]["model"]), (["4", 0], ["12", 0], ["23", 0]))
        self.assertEqual(plain(inputs), ["pose.png", "src.png"])
        for bad in ({"ref_mode": "style", "ref": str(self.d / "src.png")} | {"workflow": "sdxl_txt2img"},
                    {"workflow": "krea2_t2i", "control": [{"image": str(self.d / "depth.png")}] * 2},
                    {"workflow": "krea2_t2i", "control": [{"image": str(self.d / "depth.png"), "end_at": 0.5}]},
                    {"workflow": "anima_t2i", "control": [{"image": str(self.d / "pose.png"), "type": "openpose"}]}):
            with self.assertRaises(SystemExit):
                workflow.build(BASE | bad)

    def test_control_on_anima_patches_the_samplers_with_lllite(self):
        depth = {"image": str(self.d / "depth.png"), "strength": 0.8}
        wf, inputs = workflow.build(BASE | {"workflow": "anima_t2i", "control": [depth], "loras": [{"model": "anima_detail_tweaker"}]})
        self.assertEqual((wf["51"]["inputs"]["name"], wf["52"]["class_type"]), ("$anima_lllite_depth", "AnimaLLLiteApply"))
        self.assertEqual((wf["52"]["inputs"]["model"], wf["52"]["inputs"]["strength"]), (["90", 0], 0.8))  # after the LoRA
        self.assertEqual((wf["3"]["inputs"]["model"], wf["3"]["inputs"]["positive"]), (["52", 0], ["6", 0]))
        self.assertEqual(plain(inputs), ["depth.png"])
        # two underlays chain; the second pass gets them, the face and hand passes do not
        wf, _ = workflow.build(BASE | {"workflow": "anima_hires_detailer", "control": [depth, depth]})
        self.assertEqual((wf["55"]["inputs"]["model"], wf["3"]["inputs"]["model"], wf["13"]["inputs"]["model"]), (["52", 0], ["55", 0], ["55", 0]))
        self.assertFalse(any(n["inputs"]["model"] in (["52", 0], ["55", 0]) for n in wf.values() if n["class_type"] == "FaceDetailer"))
        # SnapRef only on the first pass: the second pass gets its own chain on the plain model
        wf, _ = workflow.build(BASE | {"workflow": "anima_hires_detailer", "control": [depth], "ref": str(self.d / "src.png")})
        self.assertEqual((wf["52"]["inputs"]["model"], wf["3"]["inputs"]["model"]), (["23", 0], ["52", 0]))
        self.assertEqual((wf["100"]["inputs"]["model"], wf["13"]["inputs"]["model"]), (wf["23"]["inputs"]["model"], ["100", 0]))

    def test_artists_patch_the_model_and_replace_the_positive(self):
        wf, _ = workflow.build(BASE | {"workflow": "anima_t2i", "artists": "@a, @b", "ref": str(self.d / "src.png")})
        self.assertEqual(wf["32"]["inputs"]["base_prompt"], "1girl")
        self.assertEqual(wf["33"]["inputs"]["model"], ["23", 0])  # on top of SnapRef
        self.assertEqual((wf["3"]["inputs"]["model"], wf["3"]["inputs"]["positive"]), (["33", 0], ["33", 1]))
        with self.assertRaises(SystemExit):
            workflow.build(BASE | {"artists": "@a"})

    def test_control_on_krea2_rides_on_the_model_of_every_pass(self):
        depth = {"image": str(self.d / "depth.png"), "strength": 0.7}
        wf, inputs = workflow.build(BASE | {"workflow": "krea2_hires", "control": [depth]})
        self.assertEqual((wf["52"]["inputs"]["lora_name"], wf["52"]["inputs"]["strength"]), ("$krea2_depth_control", 0.7))
        self.assertEqual(wf["51"]["inputs"]["latent"], wf["3"]["inputs"]["latent_image"])
        self.assertEqual((wf["53"]["inputs"]["model"], wf["3"]["inputs"]["model"], wf["13"]["inputs"]["model"]), (["52", 0], ["53", 0], ["53", 0]))
        self.assertEqual(plain(inputs), ["depth.png"])
        self.assertIn("krea2_depth_control", [m["key"] for m in models.resolve(wf, models.catalog())])

    def test_krea2_zeroes_the_negative_and_refuses_ref(self):
        wf, _ = workflow.build(BASE | {"workflow": "krea2_t2i", "negative": "blurry"})
        self.assertEqual(wf["7"]["inputs"], {"conditioning": ["6", 0]})
        self.assertIn("krea2_gguf", [m["key"] for m in models.resolve(workflow.build(BASE | {"workflow": "krea2_gguf_t2i"})[0], models.catalog())])
        for bad in ({"workflow": "krea2_t2i", "ref": str(self.d / "src.png")}, {"workflow": "krea2_t2i", "model": "krea2_gguf"}):
            with self.assertRaises(SystemExit):
                workflow.build(BASE | bad)

    def test_variants_wire_their_split_loaders(self):
        wf, _ = workflow.build(BASE | {"workflow": "anima_hires_detailer", "hires": {"denoise": 0.4}})
        self.assertEqual((wf["17"]["inputs"]["clip"], wf["17"]["inputs"]["vae"], wf["13"]["inputs"]["denoise"]), (["1", 0], ["2", 0], 0.4))
        self.assertNotIn(["4", 1], [v for n in wf.values() for v in n["inputs"].values()])
        wf, _ = workflow.build(BASE | {"workflow": "krea2_hires", "stages": True})
        self.assertEqual((wf["11"]["inputs"]["scale_by"], wf["12"]["inputs"]["vae"], wf["31"]["inputs"]["images"]), (0.375, ["2", 0], ["14", 0]))
        wf, _ = workflow.build(BASE | {"workflow": "anima_turbo_t2i", "ref": str(self.d / "src.png")})
        self.assertEqual((wf["4"]["inputs"]["unet_name"], wf["3"]["inputs"]["cfg"], wf["23"]["class_type"]), ("$anima_turbo", 1.0, "SnapRef"))

    def test_review_fixes(self):
        for bad in ({"workflow": "anima_t2i", "model": "krea2"},          # another family's UNET
                    {"loras": [{"model": "checkpoint"}]},                 # not a LoRA
                    {"denoise": 0.3},                                     # no image to redraw
                    {"workflow": "sdxl_txt2img", "ref": str(self.d / "src.png"), "ref_hires": True},
                    {"control": [{"image": str(self.d / "depth.png")}] * 4}):
            with self.assertRaises(SystemExit, msg=bad):
                workflow.build(BASE | bad)
        wf, _ = workflow.build(BASE | {"workflow": "anima_hires_detailer", "artists": "@a"})
        self.assertTrue(all(n["inputs"]["model"] == ["33", 0] for n in wf.values() if n["class_type"] in ("KSampler", "FaceDetailer")))
        other = self.d / "other"
        other.mkdir()
        (other / "src.png").write_bytes(b"another picture")
        _, inputs = workflow.build(BASE | {"image": str(self.d / "src.png"), "ref": str(other / "src.png")})
        self.assertEqual(len(inputs), 2)
        cat = models.catalog([{"key": "checkpoint", "folder": "checkpoints", "repo": "me/x", "file": "x.safetensors"}])
        self.assertEqual(cat["checkpoint"]["arch"], "sdxl")  # a replaced checkpoint keeps its family

    def test_catalog_rejects_url_without_sha256(self):
        with self.assertRaises(SystemExit):
            models.catalog([{"key": "x", "folder": "loras", "url": "https://e.x/a", "file": "a"}])


class ExamplesTest(unittest.TestCase):
    def test_sample_config_and_presets_load(self):
        from artgen import presets, project

        root = Path(__file__).parent.parent / "examples"
        p = project.load(root / "artgen.toml")
        self.assertEqual(models.catalog(p.models)["checkpoint"]["file"], "Illustrious-XL-v2.0.safetensors")
        p = project.Project(**{**p.__dict__, "prompts": root / "prompts"})
        self.assertEqual(len(presets.load(p, "mia/stance")), 2)
        self.assertEqual(presets.load(p, "mia/stance_underlay")[0]["control"][1]["type"], "openpose")


    def test_templates_load_and_build(self):
        import json
        from unittest import mock

        from artgen import gen, project

        for d in sorted((Path(__file__).parent.parent / "examples" / "templates").iterdir()):
            p = project.load(d / "artgen.toml")
            todo = gen.plan(p, p.gen, {}, d / "jobs.json")
            with mock.patch.object(workflow, "_load", lambda inputs, path: Path(path).name):  # the pictures are placeholders
                for j in todo:
                    workflow.build(j, models.catalog(p.models))
            self.assertTrue(json.loads((d / "jobs.json").read_text()))


if __name__ == "__main__":
    unittest.main()
