# Features

[日本語](FEATURES.ja.md)

What artgen can do, feature by feature, with the commands and job keys that use it. The [README](README.md) has the install steps and the full tables of commands, settings and job keys.

The pictures here are test pictures made on a T4 at low resolution to check that each feature runs. Prompts and settings were not tuned, so take their quality only as a rough guide. Times are per job and include loading the model the first time.

- [Workflows by model family](#workflows-by-model-family)
- [Reference images](#reference-images)
- [Underlays](#underlays)
- [Mixing artists](#mixing-artists)
- [Changing how a picture is sampled](#changing-how-a-picture-is-sampled)
- [Background and character](#background-and-character)
- [TUI](#tui)
- [Checks before a GPU is rented](#checks-before-a-gpu-is-rented)
- [Models, families and licenses](#models-families-and-licenses)
- [Templates](#templates)
- [Keeping the cost down](#keeping-the-cost-down)
- [Settings reference](#settings-reference)

## Workflows by model family

A job names a workflow with `workflow`. The bundled workflows belong to three model families; a work can add its own in the `workflows` directory of `artgen.toml` ([docs/workflows.md](docs/workflows.md)).

### All bundled workflows

| Workflow | Model | What it draws | First pass | Later passes |
| --- | --- | --- | --- | --- |
| `sdxl_txt2img` | NoobAI-XL (SDXL) | One pass | 28 steps, cfg 5, euler_ancestral / normal | — |
| `sdxl_hires_detailer` | NoobAI-XL (SDXL) | One pass, then enlarged 1.5 times and drawn again, then the face and hands redrawn | same as above | Second pass 20 steps at denoise 0.45; face and hand passes 20 steps at denoise 0.4 |
| `sdxl_hires_eyes` | NoobAI-XL (SDXL) | `sdxl_hires_detailer`, but enlarged with the upscale model, and the eyes redrawn after the face and hands | same as above | As above, plus an eye pass at denoise 0.35 |
| `anima_t2i` | Anima base v1.0 | One pass | 30 steps, cfg 4, euler / simple | — |
| `anima_turbo_t2i` | Anima Turbo v1.1 | One pass, for searching cheaply | 10 steps, cfg 1, euler / simple | — |
| `anima_hires_detailer` | Anima base v1.0 | One pass, then enlarged 1.5 times and drawn again, then the face and hands redrawn | 30 steps, cfg 4 | Second pass 20 steps at denoise 0.45; face and hand passes 20 steps at denoise 0.4 |
| `krea2_t2i` | Krea 2 Turbo (fp8) | One pass | 8 steps, cfg 1, euler / simple, no negative | — |
| `krea2_gguf_t2i` | Krea 2 Turbo (GGUF Q5_1) | One pass | as `krea2_t2i` | — |
| `krea2_hires` | Krea 2 Turbo (fp8) | One pass, then enlarged 1.5 times with the upscale model and drawn again lightly | as `krea2_t2i` | Second pass 8 steps at denoise 0.35 |
| `ph3_edit` | P-H3-Image | Edits `image` by the instruction in the prompt (`artgen edit`) | — | — |
| `post` | — | Only `upscale` and `rembg` on `image`; nothing is drawn | — | — |

What a job can add depends on the model family:

| Family | `ref` | `control` | Other |
| --- | --- | --- | --- |
| SDXL | IP-Adapter | depth and OpenPose, up to three | — |
| Anima | SnapRef, also `refs`, `ref_mode`, `ref_fidelity` | depth, up to three | `artists` |
| Krea 2 | — | one depth | — |

Every workflow that draws takes `image` (img2img), `mask` (inpaint), `loras`, `model`, the sampling keys, `upscale` and `rembg`. The step counts and the denoise of each pass can be changed per job ([Changing how a picture is sampled](#changing-how-a-picture-is-sampled)).

### Anima

| `anima_t2i` (107 s) | `anima_turbo_t2i` (14 s) | `anima_hires_detailer` (133 s) |
| --- | --- | --- |
| ![anima_t2i](docs/gallery/anima_t2i.jpg) | ![anima_turbo_t2i](docs/gallery/anima_turbo_t2i.jpg) | ![anima_hires_detailer](docs/gallery/anima_hires_detailer.jpg) |

- `anima_t2i`: Anima base v1.0 in one pass, 30 steps at cfg 4. This is the workflow that takes reference images and `artists`.
- `anima_turbo_t2i`: Anima Turbo v1.1, 10 steps at cfg 1. Use it to try many seeds and compositions cheaply. To finish a composition you chose, redraw it on base with `image` and `denoise`.
- `anima_hires_detailer`: draws once, enlarges and draws again, then redraws the face and the hands.

Anima also takes depth underlays ([Underlays](#underlays)).

The Anima Detail Tweaker LoRA is in the bundled models; a job uses it with `loras`.

### Krea 2

| `krea2_t2i` (73 s) | `krea2_hires` (75 s) |
| --- | --- |
| ![krea2_t2i](docs/gallery/krea2_t2i.jpg) | ![krea2_hires](docs/gallery/krea2_hires.jpg) |

Krea 2 Turbo (12B) is suited to backgrounds. It runs at 8 steps and cfg 1 and does not use the negative prompt, so describe what you want in the prompt itself.

- `krea2_t2i`: the fp8 weights.
- `krea2_gguf_t2i`: the GGUF Q5_1 weights.
- `krea2_hires`: enlarges the picture 1.5 times with an upscale model, then draws it again lightly (denoise 0.35) to add detail.

All three ran on a T4. If a T4 runs out of memory, use an L4. Krea 2 also takes a depth underlay ([Underlays](#underlays)).

### SDXL

`sdxl_txt2img`, `sdxl_hires_detailer` and `sdxl_hires_eyes` use NoobAI-XL. SDXL takes both depth and OpenPose underlays from `artgen underlay` with `control`. There are no test pictures of SDXL here.

## Reference images

`ref` gives the job a reference picture. What it does depends on the model family: IP-Adapter on SDXL, SnapRef v2s on Anima.

| Reference (`anima_t2i`) | Result (`ref_mode = "char"`, 93 s) |
| --- | --- |
| ![reference](docs/gallery/anima_t2i.jpg) | ![snapref char](docs/gallery/snapref_char.jpg) |

The job for the picture on the right puts the character of the left picture on a bench in a park:

```json
{"workflow": "anima_t2i",
 "prompt": "masterpiece, best quality, score_7, safe, 1girl, solo, sitting on a bench, park, autumn, smiling",
 "ref": "out/20261130-154616_a_anima/1_0.png", "ref_mode": "char", "seed": 2}
```

On Anima these keys also work:

- `ref_mode`: what to take from the reference. `cs` takes the character and the style, `char` only the character, `style` only the style.
- `refs`: up to three references, each with its own weight: `[{"image": "a.png", "weight": 1.0}, {"image": "b.png", "weight": 0.5}]`.
- `ref_fidelity`: how closely the result follows the references.

## Underlays

`artgen underlay <shot.json>` renders a depth underlay and an OpenPose underlay of a pose from a shot file, on the local CPU with Blender ([docs/shots.md](docs/shots.md)). `control` passes them to a job.

| | Depth underlay | Without `control` | With `control`, strength 1.0 |
| --- | --- | --- | --- |
| `anima_t2i` | ![underlay](docs/gallery/anima_depth_underlay.jpg) | ![Anima without control](docs/gallery/anima_depth_none.jpg) (65 s) | ![Anima with control](docs/gallery/anima_depth.jpg) (37 s) |
| `krea2_t2i` | ![underlay](docs/gallery/anima_depth_underlay.jpg) | ![Krea 2 without control](docs/gallery/krea2_depth_none.jpg) (76 s) | ![Krea 2 with control](docs/gallery/krea2_depth.jpg) (31 s) |

On each row, the pictures with and without `control` have the same prompt and seed; the time without `control` includes loading the model. On Anima, the angle of the sword, the position and size of the figure and the slope of the ground follow the underlay, and the arms follow it less. On Krea 2 the underlay is followed much more closely, down to the stance of the legs.

```json
{"workflow": "anima_t2i", "prompt": "1boy, solo, knight, armor, holding sword, sword raised, full body, from below, castle courtyard",
 "control": [{"image": "underlay/hero_stance_depth.png", "strength": 1.0}]}
```

- SDXL takes depth and OpenPose underlays through ControlNet. The defaults are strength 0.7 and end_at 0.8.
- Anima takes only depth underlays, through ControlNet-LLLite (kohya-ss/Anima-LLLite). The defaults are strength 1.0 and end_at 1.0. The effect is moderate: use it to set the composition rather than to match a pose exactly. The weights were trained on an earlier Anima, and the author notes that they work on base v1.0 at somewhat lower quality.
- On Anima, the underlay applies to the first and second passes, not to the face and hand passes, because those passes draw a crop of the picture.
- Krea 2 takes one depth underlay, through a control LoRA (Patil/Krea-2-depth-controlnet, loaded by facok/comfyui-krea2-controlnet). Only `strength` can be set (default 1.0); `start_at` and `end_at` are errors. The underlay also applies to the second pass of `krea2_hires`. The custom node has no license file; artgen only clones it into the Modal image.
- SDXL and Anima take up to three underlays at once.

## Mixing artists

On Anima, `artists` mixes artist tags with Anima-Artist-Mixer:

```json
{"workflow": "anima_t2i", "prompt": "1girl, solo, upper body, classroom", "artists": "1::@a, 2::@b"}
```

List the artists as `"@a, @b"`, or put a weight in front of each as `"1::@a, 2::@b"`. It can be used together with `ref`.

## Changing how a picture is sampled

A job can change the settings of the workflow without editing it:

| Key | What it changes |
| --- | --- |
| `model` | The checkpoint or UNET, by a `[[model]]` key. It must be in the same folder and model family as the workflow's model |
| `steps`, `cfg`, `sampler`, `scheduler` | Sampling. `steps` is for the first pass; the others apply to every pass |
| `hires` | `{steps, denoise, cfg}` of the second pass |
| `detailer` | `{steps, denoise, cfg}` of the face, hand and eye passes |
| `stages` | Also saves the picture after the first and second passes, to see what each pass did |

For example, to make the second pass change less and the face pass change more:

```json
{"workflow": "anima_hires_detailer", "prompt": "...", "hires": {"denoise": 0.3}, "detailer": {"denoise": 0.5}, "stages": true}
```

## Background and character

`artgen compose <compose.json>` paints the background and the character with different models and finishes them as one picture. It is for works that want a detailed background: for example, the background is painted with Krea 2 and the character with Anima.

| 1. Background (`krea2_hires`) | 2. Character, cut out | 3. Composite | 4. Redrawn with Anima |
| --- | --- | --- | --- |
| ![background](docs/gallery/krea2_hires.jpg) | ![character](docs/features/compose_character.png) | ![composite](docs/gallery/compose_composite.jpg) | ![blend](docs/gallery/compose_blend.jpg) |

1. The background and the character are painted. The character is cut out to a transparent picture.
2. The character is put on the background. `place` decides where and how large: `x` and `y` are the position of the character's bottom centre as a fraction of the background, and `scale` is the character's height as a fraction of the background's.
3. The whole picture is redrawn lightly (`blend`, denoise 0.3 by default). The redraw uses the character's workflow, model, prompt and references, so the finished picture is painted like the character.

The pictures above were made from two pictures generated earlier. A stage can be an existing picture, `{"file": "..."}`; a character that is not transparent is cut out first. When the character is a file, `blend` needs a prompt:

```json
{
  "background": {"file": "out/20261130-160735_c_hires/3_0.png"},
  "character": {"file": "out/20261130-154616_a_anima/1_0.png"},
  "place": {"x": 0.5, "y": 0.97, "scale": 0.75},
  "blend": {"workflow": "anima_t2i", "prompt": "1girl, solo, standing, full body, mountain shrine, autumn, stone steps, red maple trees", "denoise": 0.3},
  "tag": "shrine"
}
```

Stages that are jobs, like `{"workflow": "krea2_hires", "prompt": "..."}`, all run in one Modal session. With `n` on both stages, the i-th background goes with the i-th character. A file stage goes with every picture of the other stage, so you can keep a background you liked and redraw only the character. `"blend": false` stops after the composite.

The output folder keeps the background, the character, the composite, the redrawn picture and `compose.json`. Sample: [examples/compose.json](examples/compose.json).

## TUI

`artgen tui` is a screen for the author. It has three tabs; `1`, `2` and `3` switch between them.

### Outputs

![Outputs tab](docs/features/tui_outputs.png)

The output folders, newest first. The right side shows the first picture of the selected folder as a thumbnail and the names of its pictures. `y` and `n` mark the folder yes or no, and `u` clears the mark. The marks are kept in `<out>/.marks.json`, so an agent can read the author's verdicts. The line at the top counts yes, no and unmarked folders. `o` opens the folder's pictures in the system viewer.

### Workflows

![Workflows tab](docs/features/tui_workflows.png)

The bundled workflows and the work's own, shown as a tree from the saved picture back to the loaders. Each line shows the node class, its id and its values; a node reached a second time is shown as `↑` and its id. In the Outputs tab, `w` shows the filled `workflow.json` that made the selected folder, with the seed and model that were actually used. Long text, such as prompts, is left out of the tree.

### Runs

![Runs tab](docs/features/tui_runs.png)

Runs in progress, with a bar of their finished jobs, and the artgen apps up on Modal. Pressing `S` twice stops every artgen app on Modal. The picture above shows sample data.

| Key | What it does |
| --- | --- |
| `1` / `2` / `3` | Switch tabs |
| `y` / `n` / `u` | Mark the selected folder yes / no / clear the mark |
| `o` | Open the pictures of the selected folder |
| `w` | Show the `workflow.json` of the selected folder in the Workflows tab |
| `r` | Reload |
| `S` twice | Stop every artgen app on Modal |
| `q` | Quit |

`y`, `n`, `u`, `o` and `w` work only in the Outputs tab.

## Checks before a GPU is rented

artgen fills every workflow of a run before it starts a Modal app. A job that would not work stops there, with a message naming the key:

- a key that does not exist, in a job or in a preset
- a key the workflow cannot use: an OpenPose `control` on Anima or Krea 2, more than one `control`, `start_at` or `end_at` on Krea 2, `stages` on a workflow without a second pass, `denoise` or `mask` without `image`, more than three `control` underlays, `ref_weight` together with `refs`
- a `model` from another folder or model family than the workflow's model
- `loras` that are not in the `loras` folder of the model list, or more than 10 of them
- for `compose`, a picture that cannot be read

So a mistake in a jobs file costs nothing.

## Models, families and licenses

Workflows refer to models by key (`$anima`, `$checkpoint`). The bundled list is [src/artgen/models.toml](src/artgen/models.toml); a work replaces or adds a model with `[[model]]` in `artgen.toml`.

- `arch`: the model family of a checkpoint or UNET (`sdxl`, `anima`, `krea2`). It decides what `ref` does and which keys a job can use. A model that replaces a bundled key keeps the bundled `arch`; give `arch` to a new checkpoint or UNET.
- `license`: the license of the weights. When it says non-commercial, every run that uses the model prints a note. Anima and SnapRef are marked this way.
- Weights are downloaded once to the `artgen-models` volume. Each file keeps a record of where it came from, so a weight whose `repo`, `rev`, `url` or `sha256` changed is downloaded again.

## Templates

[examples/templates/](examples/templates/) has a starting point per model family (`anima`, `krea2`, `sdxl`): the `[gen]` defaults, `[[model]]` entries and a jobs file. Copy the parts you need into the work. The `sdxl` template also has a background LoRA as a commented example of adding a model.

## Keeping the cost down

- Search with few, small pictures, then generate the chosen ones at full size. On Anima, search with `anima_turbo_t2i` (14 s a picture on a T4) and finish on base.
- Put many jobs in one jobs file. One run starts one Modal session for all its jobs instead of a container per job.
- Start with a T4. Every workflow pictured here ran on a T4; use an L4 only when a T4 runs out of memory.
- Runs started in the background can be checked with `artgen wait`, or in the Runs tab of the TUI. Apps left up are stopped with `artgen stop`.

## Settings reference

Every file artgen reads, and every key it takes. An unknown key is an error, so a misspelt key stops the run instead of being ignored.

### artgen.toml

artgen looks for `artgen.toml` in the current directory and its parents. Paths in it are relative to the file. Every key is optional.

| Key | Default | What it sets |
| --- | --- | --- |
| `out` | `"out"` | Folder of generated pictures |
| `prompts` | `"prompts"` | Folder of presets (`_style.toml`, `<who>.toml`) and painting styles (`styles/<name>.toml`) |
| `poses` | none | Extra pose shelf, searched before the bundled one |
| `workflows` | none | Extra workflows (ComfyUI API format), searched before the bundled ones |

`[comfy]`: where ComfyUI runs.

| Key | Default | What it sets |
| --- | --- | --- |
| `backend` | `"modal"` | `"modal"` (a Modal GPU) or `"local"` (a ComfyUI already running) |
| `url` | `"http://127.0.0.1:8188"` | The local ComfyUI |

`[modal]`: the GPU and how long it stays up.

| Key | Default | What it sets |
| --- | --- | --- |
| `gpu` | `"T4"` | The GPU used when `--gpu` is not given |
| `gpus` | `["T4", "L4"]` | GPUs allowed with `--gpu` or a preset's `gpu`. Modal offers T4, L4, A10G, L40S, A100 and H100 |
| `max_apps` | `1` | artgen apps allowed up at once on the Modal account. Apps started from other machines or works count too |
| `timeout` | `900` | Seconds a ComfyUI container may run |
| `scaledown` | `30` | Seconds an idle container stays up |

`[gen]`: defaults for every job. Options on the command line and keys in a job win over them.

| Key | Default |
| --- | --- |
| `workflow` | `"sdxl_txt2img"` |
| `width`, `height` | `832`, `1216` |
| `n` | `2` (pictures per job) |
| `seed` | `0` |
| `prompt`, `negative` | `""` |
| `style` | `""` (no painting style) |
| `tag` | `""` (added to the output folder's name) |

`[[model]]`: replaces a model of the bundled list ([src/artgen/models.toml](src/artgen/models.toml)) by its key, or adds one. Repeat it for each model.

| Key | Required | What it sets |
| --- | --- | --- |
| `key` | yes | The name workflows (`"$<key>"`) and jobs (`model`, `loras`) use |
| `folder` | yes | The ComfyUI model folder: `checkpoints`, `diffusion_models`, `loras`, `controlnet`, `model_patches`, … |
| `file` | yes | The path in the repository. It is also the name ComfyUI sees, unless `name` is given |
| `repo` or `url` | one of them | A Hugging Face repository, or a direct https link |
| `rev` | no | The commit of `repo` to download. Give it, so that the weights do not change under you |
| `sha256` | with `url` | The hash the download must match |
| `name` | no | The name ComfyUI sees, when it differs from `file` |
| `arch` | for a main model | The family of a checkpoint or UNET: `sdxl`, `anima` or `krea2` |
| `license` | no | The license of the weights. When it says non-commercial, runs that use the model print a note |
| `trigger` | no | Words a LoRA needs; added to the prompt of a job that uses it |
| `scale` | no | The factor of an upscale model (the bundled one is 4) |
| `strip` | no | A prefix to remove from the weight names of a training checkpoint; the file is saved as `.safetensors` |

### Jobs

A job is one entry of a jobs file (`--jobs`, a JSON list), a preset, or the options of `artgen gen`. A job in a jobs file may also give `preset = "<who>/<name>"`; its own keys then win over the preset's.

| Key | Default | What it does |
| --- | --- | --- |
| `workflow`, `prompt`, `negative`, `width`, `height`, `n`, `seed`, `tag`, `style` | from `[gen]` | As in `[gen]` |
| `gpu` | `[modal] gpu` | The GPU this job needs. Every job of a run must use the same GPU |
| `model` | the workflow's | Another checkpoint or UNET, by `[[model]]` key, from the same folder and family |
| `steps` | the workflow's | Steps of the first pass |
| `cfg`, `sampler`, `scheduler` | the workflow's | For every pass |
| `hires` | the workflow's | `{steps, denoise, cfg}` of the second pass |
| `detailer` | the workflow's | `{steps, denoise, cfg}` of the face, hand and eye passes |
| `stages` | `false` | Also save the pictures after the first and second passes |
| `image` | none | img2img: redraw this picture, at its own size |
| `denoise` | `0.55` (`0.9` with `mask`) | How much of `image` is redrawn |
| `mask` | none | Inpaint: white is redrawn |
| `ref` | none | A reference picture (IP-Adapter on SDXL, SnapRef on Anima) |
| `ref_weight` | `0.6` on SDXL, `1.0` on Anima | How strongly `ref` applies |
| `ref_end_at` | `0.6` on SDXL, `1.0` on Anima | Where in the sampling `ref` stops |
| `ref_model`, `ref_weight_type`, `ref_embeds_scaling`, `ref_mask`, `ref_hires` | `plus`, `linear`, `V only`, none, `false` | SDXL only: IP-Adapter model (`plus` or `noob`), its settings, where it applies (white), and whether the second pass takes it too |
| `refs` | none | Anima only: up to three references, `[{image, weight}]` (weight 1.0) |
| `ref_mode` | `cs` | Anima only: `cs` (character and style), `char` or `style` |
| `ref_fidelity` | `1.0` | Anima only: how closely the result follows the references |
| `artists` | none | Anima only: `"@a, @b"` or `"1::@a, 2::@b"` |
| `control` | none | Underlays, `[{image, type, strength, start_at, end_at}]`; see [Underlays](#underlays) for what each family takes and the defaults |
| `loras` | none | `[{model, strength, strength_clip}]`; `strength` defaults to 0.8, `strength_clip` to `strength`. Up to 10, counting those of the painting style |
| `upscale` | none | Enlarge the finished picture by this factor with the upscale model |
| `rembg` | `false` | Remove the background (a transparent PNG) |
| `images`, `megapixels` | none, `4` | `ph3_edit` only: more pictures for the instruction, and the size of the edit |

### Presets and painting styles

`<prompts>/_style.toml` holds the text every character shares: a table `style = {positive, negative}` and any other tables, such as `[uniform] female = {positive = "…"}`.

`<prompts>/<who>.toml` holds one `[[preset]]` per adopted picture. `artgen gen --preset <who>/<name>` runs it. Besides the job keys, a preset takes:

| Key | What it does |
| --- | --- |
| `name` | The name after `<who>/` |
| `positive` | The character's own part of the prompt. The prompt is `style`, then the tables of `uses`, then `positive` |
| `uses` | Tables of `_style.toml` to join, by dotted path (`"uniform.female"`) |
| `replace` | `[[old, new], …]`: text to replace in the joined prompt |
| `seeds` | One job per seed (default `[0]`) |
| `note`, `adopted` | Notes for people; artgen does not read them |

Paths in a preset (`ref`, `refs`, `image`, `mask`, `images`, `control`) are relative to `artgen.toml`. The output folder is tagged `<who>_<name>`.

`<prompts>/styles/<name>.toml` is a painting style, chosen with `style` in `[gen]`, a preset or a job, or `--style`. It takes `positive` and `negative`, which go in front of the job's own text, and `loras`, which are added to the job's.

### compose.json

| Key | Default | What it sets |
| --- | --- | --- |
| `background` | required | A job, or `{"file": "<picture>"}` |
| `character` | required | A job (cut out with `rembg`), or `{"file": "<picture>"}` (cut out when it is not transparent) |
| `place` | `{x: 0.5, y: 1.0, scale: 0.8}` | Where the character's bottom centre goes, as fractions of the background, and its height as a fraction of the background's |
| `blend` | `{denoise: 0.3}` | Job keys for the redraw over the composite; `false` skips it. It needs `prompt` when the character is a file |
| `seed` | none | A seed for every stage |
| `tag` | none | Added to the output folder's name |

### Other files

- Shots, for `artgen underlay`: [docs/shots.md](docs/shots.md)
- Poses: [docs/poses.md](docs/poses.md)
- Character sheets, for `artgen sheet`: [docs/sheets.md](docs/sheets.md)
- Workflows of your own: [docs/workflows.md](docs/workflows.md)
