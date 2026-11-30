# Workflows

A workflow is a ComfyUI workflow in API format (ComfyUI: Export (API)). artgen ships some in `src/artgen/workflows/`; a work adds its own, or replaces a bundled one by name, in the directory named by `workflows` in `artgen.toml`.

artgen fills a workflow by node id and by node class. Follow these ids and the job keys reach the right nodes.

| Node id | Class | What artgen sets |
| --- | --- | --- |
| `3` | `KSampler` | The first pass: `steps`, `denoise`; img2img and inpaint feed their latent here |
| `5` | `EmptyLatentImage` | `width`, `height`, `n` |
| `6`, `7` | `CLIPTextEncode` | Positive and negative prompt |
| `13` | `KSampler` | Second pass (`hires`) |
| `10`, `14` | `VAEDecode` | Pictures after the first and second passes (`stages`) |
| any | `SaveImage` with `filename_prefix = "artgen"` | The finished picture; `upscale` and `rembg` go right before it |

Every node with a `seed` gets the job's seed; `cfg`, `sampler_name` and `scheduler` are set on every node that has them. `FaceDetailer` nodes take `detailer`.

Loaders are found by class, so their ids are free:

- `CheckpointLoaderSimple` (model, CLIP and VAE in one), or
- `UNETLoader` / `UnetLoaderGGUF` with a `CLIPLoader` (or `DualCLIPLoader`, or their GGUF versions) and a `VAELoader`.

`model` replaces the weight of that main loader; LoRAs are chained right after the loaders.

Name every weight as `"$<key>"`, a key from `models.toml` or a `[[model]]` of the work, so that artgen downloads it to the volume and fills in the name ComfyUI sees.

What `ref` does, and which keys a job may use, follows the `arch` of the main model in `models.toml` (or the work's `[[model]]`): `sdxl` takes IP-Adapter and `control` through ControlNet (depth and OpenPose), `anima` takes SnapRef (`refs`, `ref_mode`, `ref_fidelity`), `artists` and depth `control` through ControlNet-LLLite, `krea2` takes one depth `control` through a control LoRA. A model without `arch`, or a weight named literally instead of as `"$<key>"`, takes neither.
