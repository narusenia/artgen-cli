# Changelog

[日本語](CHANGELOG.ja.md)

## 0.5.1 — 2026-11-30

### Fixed

- `artgen stop` and the S key of the TUI stop apps again. Modal now asks for confirmation before stopping an app, so the stop never finished; artgen now answers yes. When one app fails to stop, the others are still stopped, and each failure is printed.
- `artgen wait` exits non-zero when a run failed or its process was killed. Before, it printed the folders written so far and exited 0. It also takes `--out`, for runs started with `gen --out`.
- `artgen wait` no longer returns early when it reads a run's record while the run is updating it.
- A prompt that starts with `$`, such as `$100 budget`, stays text. Before, it was read as a model name and the job stopped.
- With more than 10 LoRAs, a LoRA could replace the second-pass underlay node of Anima. More than 10 LoRAs now stop before a GPU is rented.
- With a local ComfyUI, two jobs queued at once no longer use each other's input pictures when the files have the same name. Uploaded pictures are named by their content.
- With a local ComfyUI, each HTTP call times out after 120 seconds, so a server that stops answering no longer keeps the run waiting.
- On Windows, JSON and text files are read and written as UTF-8, so Japanese prompts no longer fail when `workflow.json` is saved.
- `artgen show` with several paths works on Linux.
- The font download for sheets times out after 5 minutes. When a download by URL fails to open, the temporary file is closed.

## 0.5.0 — 2026-11-30

### Added

- `control` on Krea 2: one depth underlay from `artgen underlay` through a control LoRA (Patil/Krea-2-depth-controlnet, Krea 2 Community License), loaded by the custom node facok/comfyui-krea2-controlnet (pinned at 79ebfd3; its repository has no license file, and artgen only clones it into the Modal image). Only `strength` can be set (default 1.0). It also applies to the second pass of `krea2_hires`. It ran on a T4.
- A settings reference in `FEATURES.md` and `FEATURES.ja.md`: every key of `artgen.toml`, jobs, presets, painting styles and `compose.json`, with defaults.

### Changed

- On Krea 2, `control` is now allowed. More than one underlay, `start_at`, `end_at` and `type = "openpose"` stop before a GPU is rented, with a message naming the key.
- The TUI screenshots in `FEATURES.md` are PNG instead of SVG, which showed in a different font depending on the viewer.

## 0.4.0 — 2026-11-30

### Added

- `control` on Anima: depth underlays from `artgen underlay` through ControlNet-LLLite (kohya-ss/Anima-LLLite, depth; a non-commercial license). The defaults are strength 1.0 and end_at 1.0. The underlay applies to the first and second passes, not to the face and hand passes. It uses the LLLite node of ComfyUI itself, so no custom node is added. On a T4 it adds almost no time.
- A features guide with pictures, `FEATURES.md` (English) and `FEATURES.ja.md` (Japanese).

### Changed

- `control` with `type = "openpose"` on Anima, and `control` on Krea 2, stop before a GPU is rented, with a message naming the key.

## 0.3.0 — 2026-11-30

### Added

- Anima workflows: `anima_t2i`, `anima_turbo_t2i` (10 steps at cfg 1, for searching compositions cheaply) and `anima_hires_detailer` (two passes, then face and hand passes).
- SnapRef v2s for Anima through the existing `ref` key, with `refs` (up to three pictures with their own weights), `ref_mode` (`cs`, `char`, `style`) and `ref_fidelity`.
- `artists`: mix artists on Anima with Anima-Artist-Mixer, e.g. `"1::@a, 2::@b"`.
- The Anima Detail Tweaker LoRA in the bundled models.
- Krea 2 Turbo workflows: `krea2_t2i` (fp8), `krea2_gguf_t2i` (GGUF Q5_1) and `krea2_hires` (model upscale and a light second pass, for detailed backgrounds). All three run on a T4.
- `artgen compose`: paint a background and a character with different models, put the character on the background and redraw the whole picture with the character's model. Any stage can be an existing picture.
- `artgen tui`: browse outputs with thumbnails and mark them yes or no (kept in `<out>/.marks.json`), view workflows as a tree, and watch runs with progress bars and stop Modal apps.
- Job keys `model` (swap the checkpoint or UNET), `scheduler`, `hires` and `detailer` (`{steps, denoise, cfg}` for the later passes).
- A work can keep its own workflows in a `workflows` directory of `artgen.toml`; they are searched before the bundled ones. Node ids are described in `docs/workflows.md`.
- Model fields `arch` (which family a checkpoint or UNET belongs to) and `license`; runs that use non-commercial weights print a note.
- Templates per model family in `examples/templates/` (anima, krea2, sdxl), `examples/compose.json` and a gallery in the README.

### Changed

These can stop jobs that ran before; each stops before a GPU is rented, with a message naming the key.

- Unknown job keys and unknown preset keys are errors instead of being ignored.
- Keys a workflow cannot use are errors: for example `control` on Anima, `stages` without a second pass, `denoise` or `mask` without `image`, more than three `control` underlays, `ref_weight` together with `refs`.
- `ref` and `control` follow the model's `arch`. A work's checkpoint that replaces a bundled key keeps the bundled `arch`; a new checkpoint or UNET needs `arch` for `ref` to work.
- `model` and `loras` are checked against the model list: `model` must be in the same folder and family as the workflow's model, and `loras` must name entries in the `loras` folder.

### Fixed

- Loaders are found by node class, so img2img, inpaint, LoRAs and ControlNet work with UNET workflows (Anima, Krea 2), not only with a checkpoint.
- Downloads by URL stream to disk while hashing instead of holding the whole file in memory, and clean up after a failure.
- The download image installs numpy, which `safetensors` needs to rewrite `strip` weights.
- The model volume is saved after each file, so a failed download does not lose the files fetched before it.
- A weight whose `repo`, `rev`, `url` or `sha256` changed is downloaded again; files fetched before this release are kept.
- The ComfyUI wait follows `[modal] timeout` instead of a fixed 840 seconds, and the model fetch may take an hour.
- Output folders made in the same second get `-2`, `-3`, … instead of overwriting each other.
- Two input pictures with the same file name no longer replace each other.
