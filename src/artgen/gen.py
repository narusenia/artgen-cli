"""Generation: expands jobs and presets, runs them on Modal in one app session, saves the images."""

import json
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from artgen import models, presets, runs, workflow
from artgen.project import Project


def expand(project: Project, base: dict, job: dict) -> list[dict]:
    """A job may name a preset; the job's own keys win over it, and a given seed replaces the preset's seeds."""
    if not job.get("preset"):
        return [base | job]
    found = presets.load(project, job["preset"])
    if "seed" in job:
        found = found[:1]
    return [base | p | {k: v for k, v in job.items() if k != "preset"} for p in found]


def plan(project: Project, base: dict, job: dict, jobs_file: Path | None = None) -> list[dict]:
    """Jobs from a JSON list file, or the single job given on the command line."""
    jobs = json.loads(jobs_file.read_text(encoding="utf-8")) if jobs_file else [job]
    todo = [presets.style(project, x) for j in jobs for x in expand(project, base, j)]
    if not all(j["prompt"] or j["workflow"] == "post" for j in todo):
        raise SystemExit("prompt is required (give --prompt, --preset or --jobs)")
    return todo


def folder(out: Path, name: str) -> Path:
    """Creates a new output folder; jobs finishing in the same second get -2, -3, ... instead of overwriting."""
    out.mkdir(parents=True, exist_ok=True)
    for i in range(1, 1000):
        dest = out / (name if i == 1 else f"{name}-{i}")
        try:
            dest.mkdir()  # check and create in one step, so two runs cannot take the same folder
            return dest
        except FileExistsError:
            continue
    raise SystemExit(f"too many folders named {name} in {out}")


def save(dest: Path, seed: int, images: list[tuple[str, bytes]], wf: dict) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    finals = 0
    for name, data in images:
        if name.startswith("artgen"):  # the final SaveImage; stage outputs keep their own prefix
            (dest / f"{seed}_{finals}.png").write_bytes(data)
            finals += 1
        else:
            (dest / f"{seed}_{name}").write_bytes(data)
    (dest / "workflow.json").write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")


def run(project: Project, todo: list[dict], gpu: str, out: Path | None = None, backend: str | None = None) -> None:
    out = out or project.out
    backend = backend or project.comfy["backend"]
    if backend == "modal":
        project.check_gpu(gpu)
        if any(j.get("gpu", gpu) != gpu for j in todo):
            raise SystemExit(f"a preset asks for a different gpu than {gpu}")
    cat = models.catalog(project.models, str(project.root / "artgen.toml"))
    built = [(j, *workflow.build(j, cat, [project.workflows] if project.workflows else [])) for j in todo]  # fail on a bad job before paying for a GPU

    wanted = list({m["key"]: m for _, wf, _ in built for m in models.resolve(wf, cat)}.values())
    if nc := models.noncommercial(wanted):
        print(f"note: non-commercial weights in this run: {', '.join(nc)} (see their license in models.toml / artgen.toml)")
    with runs.marker(out, {"jobs": len(built)}) as record, _session(project, gpu, backend, wanted) as call:
        t0 = time.time()
        for i, (j, wf, inputs) in enumerate(built, start=1):
            t = time.time()
            images = call(wf, inputs)
            dest = folder(out, datetime.now().strftime("%Y%m%d-%H%M%S") + (f"_{j['tag']}" if j["tag"] else ""))
            save(dest, j["seed"], images, wf)
            record(dest)
            print(f"[{i}/{len(built)}] {len(images)} images in {time.time() - t:.0f}s on {gpu if backend == 'modal' else project.comfy['url']} -> {dest}")
        print(f"total {time.time() - t0:.0f}s")


@contextmanager
def _session(project: Project, gpu: str, backend: str, wanted: list[dict]):
    """Yields call(workflow, inputs) -> images. A local ComfyUI must already have the `wanted` models."""
    if backend == "local":
        from artgen import comfy

        yield lambda wf, inputs: comfy.run(project.comfy["url"], wf, inputs, project.modal["timeout"])
        return
    import modal

    from artgen import remote

    runs.guard(project.modal["max_apps"])
    with modal.enable_output(), remote.app.run():
        print("models:", remote.fetch_models.remote(wanted))
        m = project.modal
        c = remote.ComfyUI.with_options(gpu=gpu, timeout=m["timeout"], scaledown_window=m["scaledown"])()
        # stop waiting a minute before Modal kills the container, so ComfyUI's own error comes back
        yield lambda wf, inputs: c.run.remote(wf, inputs, max(60, m["timeout"] - 60))
