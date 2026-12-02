# artgen

[日本語](README.ja.md)

A command-line image pipeline for character sheets and composition references. It drives ComfyUI on a [Modal](https://modal.com) GPU and renders pose underlays with Blender on the local CPU. It is not tied to any one work: each work describes itself in an `artgen.toml`.

[![AI Slop](https://narusenia.github.io/ai-slop-badge/badges/ai-slop-mini-clean.svg)](https://narusenia.github.io/ai-slop-badge/)

Each feature is described with pictures in [FEATURES.md](FEATURES.md).

## Gallery

Test pictures on a T4, at low resolution, one per job. Times are per job and include loading the model the first time. They were made to check that the workflows run, with no tuning of prompts or settings, so take their quality only as a rough guide.

| `anima_t2i` (107 s) | `anima_turbo_t2i` (14 s) | `anima_hires_detailer` (133 s) | `ref` through SnapRef `char` (93 s) |
| --- | --- | --- | --- |
| ![anima_t2i](docs/gallery/anima_t2i.jpg) | ![anima_turbo_t2i](docs/gallery/anima_turbo_t2i.jpg) | ![anima_hires_detailer](docs/gallery/anima_hires_detailer.jpg) | ![snapref char](docs/gallery/snapref_char.jpg) |

The SnapRef picture takes the `anima_t2i` picture on the left as its reference and puts the character in another scene.

| `krea2_t2i` (73 s) | `krea2_hires` (75 s) | `artgen compose`, composite | `artgen compose`, redrawn (125 s in all) |
| --- | --- | --- | --- |
| ![krea2_t2i](docs/gallery/krea2_t2i.jpg) | ![krea2_hires](docs/gallery/krea2_hires.jpg) | ![composite](docs/gallery/compose_composite.jpg) | ![blend](docs/gallery/compose_blend.jpg) |

The compose example takes the `krea2_hires` picture as the background and the `anima_t2i` picture as the character, and redraws them with Anima.

| Depth underlay | `anima_t2i` without `control` (65 s) | with `control` (37 s) | `krea2_t2i` without `control` (76 s) | with `control` (31 s) |
| --- | --- | --- | --- | --- |
| ![underlay](docs/gallery/anima_depth_underlay.jpg) | ![Anima without control](docs/gallery/anima_depth_none.jpg) | ![Anima with control](docs/gallery/anima_depth.jpg) | ![Krea 2 without control](docs/gallery/krea2_depth_none.jpg) | ![Krea 2 with control](docs/gallery/krea2_depth.jpg) |

For each model, the pictures with and without `control` have the same prompt and seed. With the depth underlay, the sword and the figure follow it; Krea 2 follows it more closely than Anima.

## Install

Python 3.13 is required (bpy 5.2 LTS ships for 3.13 only).

The recommended way is [mise](https://mise.jdx.dev). Add this to the work's `mise.toml`; `mise install` in the work's directory then installs artgen, and since the version is `latest`, `mise upgrade` moves it to the newest one:

```toml
[tools]
"pipx:git+ssh://git@github.com/narusenia/artgen-cli.git" = { version = "latest", uvx_args = "--python 3.13" }
```

Without mise, install it with uv:

```bash
uv tool install --python 3.13 git+ssh://git@github.com/narusenia/artgen-cli.git
```

Then, once per machine:

```bash
artgen auth    # log in to Modal (interactive)
artgen check   # rent a T4 for a few seconds to confirm access
```

## Commands

| Command | What it does |
| --- | --- |
| `artgen gen` | Generate with ComfyUI on Modal, or on a local ComfyUI with `--backend local`. `--preset <who>/<name>`, `--prompt`, or `--jobs <file.json>` for many jobs in one session. `--dry-run` prints the expanded jobs |
| `artgen edit <image> "<instruction>"` | Edit a picture by an instruction with P-H3-Image (`ph3_edit`). `--images` adds pictures the instruction calls `<Picture 2>`, … Downloads about 20 GB of weights once. On a T4, `--megapixels 1` takes about 3.5 minutes |
| `artgen wait` | Block until `gen` runs started in the background finish, then print their output folders. Exits non-zero if a run failed or was killed. Give `--out` when `gen` had one. For agents |
| `artgen stop` | Stop every artgen app still up on the Modal account |
| `artgen underlay <shot.json>` | Render depth and OpenPose underlays from a shot (local CPU) |
| `artgen sheet <sheet.toml>` | Lay a title, callouts, a spec table and a palette over sheet pictures |
| `artgen show <path>...` | Open images or folders in the system viewer |
| `artgen compose <compose.json>` | Paint a background and a character with different models, put them together and finish them as one picture ([Background and character](#background-and-character)) |
| `artgen tui` | A screen for the author: check outputs and record verdicts, view workflows, watch runs ([TUI](#tui)) |
| `artgen auth` / `artgen check` | Modal login / GPU check |
| `artgen skill [--install DIR]` | Print the agent skill, or write it to `DIR/artgen/SKILL.md` (e.g. `.claude/skills`) |

`artgen <command> --help` lists every option.

## Project config

artgen looks for `artgen.toml` in the current directory and its parents. Paths are relative to that file. Every key is optional.

```toml
out = "art/out"            # generated images
prompts = "art/prompts"    # adopted presets: _style.toml and <who>.toml
poses = "art/poses"        # extra pose shelf, searched before the bundled one
workflows = "art/workflows"  # extra ComfyUI workflows (API format), searched before the bundled ones

[comfy]
backend = "modal"          # "modal" or "local" (a ComfyUI you already run)
url = "http://127.0.0.1:8188"  # the local ComfyUI

[modal]
gpu = "T4"                 # default GPU
gpus = ["T4", "L4"]        # GPUs allowed with --gpu or a preset's gpu
max_apps = 1               # artgen apps allowed up at once on the Modal account
timeout = 900              # seconds per ComfyUI container
scaledown = 30             # seconds an idle container stays up

[gen]                      # defaults for `artgen gen`; the command line wins
workflow = "sdxl_txt2img"  # see the table of bundled workflows below
width = 832
height = 1216
n = 2
negative = ""
```

`max_apps` counts apps started from any machine or work. When the limit is reached, `gen` and `check` refuse to start; use `artgen wait` or `artgen stop`.

### Local ComfyUI

With `backend = "local"` (or `--backend local`), `gen` sends the workflows to the ComfyUI at `url` and uses no Modal app. That ComfyUI needs the custom nodes of the Modal image (`src/artgen/remote.py`) and, in its model folders, the files the run uses under the names in the model list below.

### Models

The bundled model list is [src/artgen/models.toml](src/artgen/models.toml). Workflows refer to a model by key (`$checkpoint`), so a work changes a model, or adds one, with a `[[model]]` of that key in its `artgen.toml`:

```toml
[[model]]
key = "checkpoint"                       # replaces the bundled checkpoint
folder = "checkpoints"                   # ComfyUI model folder type
repo = "OnomaAIResearch/Illustrious-XL-v2.0"
file = "Illustrious-XL-v2.0.safetensors"
# rev = "<commit>"                       # pin; or url = "https://…" with sha256 = "…"
```

On Modal, each run downloads only the models its workflows use, once, to `/models/<folder>/<file>` on the `artgen-models` volume.

A main model (a checkpoint or UNET) may carry `arch` (`sdxl`, `anima`, `krea2`). It decides how `ref` works and which keys a job can use, so give it to a checkpoint or UNET you add.

`license` records the weights' license. When it says non-commercial, every run that uses the model prints a note. Bundled models with such a license, such as Anima and SnapRef, are marked in `models.toml`.

### Bundled workflows

| Workflow | Model | What it does |
| --- | --- | --- |
| `sdxl_txt2img` | NoobAI-XL (SDXL) | One pass |
| `sdxl_hires_detailer` | NoobAI-XL (SDXL) | Two passes, then face and hand passes |
| `sdxl_hires_eyes` | NoobAI-XL (SDXL) | `sdxl_hires_detailer` plus a model upscale and an eye pass |
| `anima_t2i` | Anima base v1.0 | 30 steps, cfg 4; SnapRef (`ref`) and `artists` |
| `anima_turbo_t2i` | Anima Turbo v1.1 | 10 steps, cfg 1: search compositions cheaply, then redraw the chosen one on base |
| `anima_hires_detailer` | Anima base v1.0 | Two passes, then face and hand passes |
| `krea2_t2i`, `krea2_gguf_t2i` | Krea 2 Turbo (12B) | 8 steps, cfg 1, no negative; fp8 or GGUF Q5_1. Try T4, then L4 |
| `krea2_hires` | Krea 2 Turbo | Model upscale to 1.5x, then a light second pass (denoise 0.35): detailed backgrounds |
| `ph3_edit` | P-H3-Image | Edit by instruction (`artgen edit`) |
| `post` | — | Only `upscale` and `rembg` on `image` |

## Job keys

A job (from `--jobs`, a preset or the command line) takes these keys besides the prompt, size and seed:

| Key | What it does |
| --- | --- |
| `ref`, `ref_*` | Reference image: IP-Adapter on SDXL; SnapRef on Anima |
| `refs`, `ref_mode`, `ref_fidelity` | Anima only: up to three references `[{image, weight}]`; mode `cs` (character and style), `char` or `style` |
| `artists` | Anima only: mix artists with Anima-Artist-Mixer, `"@a, @b"` or weighted `"1::@a, 2::@b"` |
| `image`, `denoise` | img2img: redraw `image` at `denoise` (default 0.55) |
| `mask` | Inpaint inside `image`; white is repainted (`denoise` default 0.9) |
| `control` | Underlays: `[{image, type = "depth" \| "openpose", strength, start_at, end_at}]`. ControlNet on SDXL. On Anima only `depth`, through ControlNet-LLLite (strength 1.0 and end_at 1.0 by default). On Krea 2 one `depth` underlay through a control LoRA, with `strength` only (1.0 by default) |
| `upscale` | Enlarge the result by this factor with the upscaler model |
| `rembg` | Remove the background (transparent PNG) |
| `style` | Painting style from `<prompts>/styles/<name>.toml` (positive, negative, loras), put in front of the prompt |
| `loras` | `[{model, strength}]`: LoRAs declared as `[[model]]` with `folder = "loras"`; their `trigger` words join the prompt. Up to 10, counting those of the painting style |
| `images`, `megapixels` | `ph3_edit` only: extra pictures, and the size of the edit (default 4) |
| `model` | A `[[model]]` key that replaces the workflow's checkpoint or UNET; it must sit in the same folder |
| `steps`, `cfg`, `sampler`, `scheduler` | Sampling: `steps` for the first pass, the others for every pass |
| `hires`, `detailer` | `{steps, denoise, cfg}` for the second pass and for the face, hand and eye passes |
| `stages` | Also save the picture after the first and second passes (hires workflows) |

Unknown keys, and keys the workflow cannot use, stop the run before a GPU is started.

The `post` workflow only loads `image` and applies `upscale` and `rembg`: `artgen gen --workflow post --image a.png --upscale 2 --rembg`.

## Background and character

`artgen compose <compose.json>` paints a background and a character with different models (for example the background with Krea 2 and the character with Anima) and finishes them as one picture:

1. Paint the background and the character; the character is cut out to a transparent picture
2. Put the character on the background, where and as large as `place` says
3. Redraw the whole picture lightly with the character's model, prompt and references (`blend`, denoise 0.3 by default)

Every stage that is a job runs in one Modal session. The background or the character can instead be an existing picture, `{"file": "<picture>"}`, so a background you liked stays while the character is redrawn. The background, the character, the composite and the redrawn picture all stay in the output folder. Sample: [examples/compose.json](examples/compose.json).

## TUI

`artgen tui` is a screen for the author with three tabs:

- Outputs: the output folders, with a thumbnail of the first picture of the selected one and counts of yes, no and open. Verdicts are kept in `<out>/.marks.json`
- Workflows: bundled and work workflows as a tree from the output back to the loaders
- Runs: runs in progress, with a progress bar of their jobs, and the artgen apps on Modal

| Key | What it does |
| --- | --- |
| `1` / `2` / `3` | Switch tabs |
| `y` / `n` / `u` | Mark the selected folder yes / no / clear the mark |
| `o` | Open the pictures of the selected folder |
| `w` | Show the filled `workflow.json` of the selected output in the Workflows tab |
| `r` | Reload |
| `S` twice | Stop every artgen app on Modal |
| `q` | Quit |

## Examples

[examples/](examples/) has a sample of every file: `artgen.toml`, `prompts/_style.toml`, `prompts/<who>.toml`, a jobs file, a shot and a sheet. [examples/templates/](examples/templates/) has a starting point per model family (`[gen]` defaults, `[[model]]` entries and a jobs file) to copy into a work.

## Presets

An adopted prompt is saved so it can be generated again. `<prompts>/_style.toml` holds what every character shares, and `<prompts>/<who>.toml` holds one `[[preset]]` per adopted picture:

```toml
[[preset]]
name = "stance"
uses = ["uniform.female"]      # extra tables from _style.toml, joined after `style`
positive = "1girl, standing"   # only the character's part
negative = "..."
seeds = [1234]
width = 832
height = 1216
workflow = "sdxl_hires_detailer"
ref = "art/refs/uniform.png"   # optional IP-Adapter reference
note = "what was adopted and why"
```

`artgen gen --preset <who>/stance` runs one job per seed. A non-zero `--seed` replaces the seeds.

## Formats

- Shots (underlays): [docs/shots.md](docs/shots.md)
- Poses: [docs/poses.md](docs/poses.md)
- Character sheets: [docs/sheets.md](docs/sheets.md)
- Workflows of your own: [docs/workflows.md](docs/workflows.md)

## Cost

Modal bills per second. The defaults stay cheap: T4, short timeouts, idle containers stopped after 30 seconds, weights kept on the `artgen-models` volume and downloaded once. Set a monthly limit in the Modal workspace settings.

## Development

```bash
mise run setup   # uv sync
mise run test    # unit tests
uv run artgen …  # run from the checkout
```

Changes are in [CHANGELOG.md](CHANGELOG.md), plans in [TODO.md](TODO.md). Rules for agents working on this repository are in [AGENTS.md](AGENTS.md).
