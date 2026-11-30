"""Model weights: the bundled models.toml, overridden by the work's [[model]] entries.

Workflows name a model as "$<key>"; `resolve` swaps in the name ComfyUI sees and reports what a run must download.
Standard library only: the containers import this module.
"""

import hashlib
import tomllib
import urllib.request
from pathlib import Path
from importlib.resources import files

FIELDS = {"key", "folder", "file", "name", "repo", "rev", "url", "sha256", "scale", "trigger", "strip", "arch", "license"}


def _check(m: dict, where: str) -> dict:
    if unknown := set(m) - FIELDS:
        raise SystemExit(f"{where}: unknown keys in [[model]] {m.get('key')!r}: {sorted(unknown)}")
    if missing := {"key", "folder", "file"} - set(m):
        raise SystemExit(f"{where}: [[model]] {m.get('key')!r} needs {sorted(missing)}")
    if bool(m.get("repo")) == bool(m.get("url")):
        raise SystemExit(f"{where}: [[model]] {m['key']!r} needs exactly one of repo and url")
    if not isinstance(m.get("license", ""), str):
        raise SystemExit(f"{where}: [[model]] {m['key']!r}: license must be text")
    if m.get("url") and not m.get("sha256"):
        raise SystemExit(f"{where}: [[model]] {m['key']!r} with a url needs sha256")
    return m


def catalog(overrides: list[dict] | None = None, where: str = "artgen.toml") -> dict[str, dict]:
    """key -> model entry. A work's entry replaces the bundled one with the same key."""
    bundled = tomllib.loads(files("artgen").joinpath("models.toml").read_text())["model"]
    out = {m["key"]: _check(m, "models.toml") for m in bundled}
    for m in overrides or []:
        m = _check(m, where)
        inherit = {"arch": out[m["key"]]["arch"]} if "arch" in out.get(m["key"], {}) and "arch" not in m else {}
        out[m["key"]] = m | inherit  # a replaced checkpoint keeps the family the bundled workflows expect
    return out


def stored(m: dict) -> str:
    """Path under the folder once downloaded: with `strip`, the weights are renamed and kept as .safetensors."""
    return m["file"].rsplit(".", 1)[0] + ".safetensors" if m.get("strip") else m["file"]


def noncommercial(used: list[dict]) -> list[str]:
    """Keys of models whose license forbids commercial use of the weights; the work decides what that means for it."""
    return [m["key"] for m in used if "non-commercial" in m.get("license", "").lower()]


def name(m: dict) -> str:
    return m.get("name", stored(m))


def resolve(workflow: dict, cat: dict[str, dict]) -> list[dict]:
    """Replaces every "$key" input in place with the model's ComfyUI name; returns the models used."""
    used = {}
    for node in workflow.values():
        for k, v in node["inputs"].items():
            if isinstance(v, str) and v.startswith("$"):
                if v[1:] not in cat:
                    raise SystemExit(f"workflow refers to unknown model {v}; declare it with [[model]]")
                used[v[1:]] = cat[v[1:]]
                node["inputs"][k] = name(cat[v[1:]])
    return list(used.values())


def download(url: str, sha256: str, dest: Path, chunk: int = 4 << 20) -> None:
    """Streams url to dest through a .part file, so multi-GB weights never sit in memory; a bad hash leaves nothing behind."""
    part = dest.with_name(dest.name + ".part")
    part.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    with urllib.request.urlopen(url) as r, part.open("wb") as f:
        while block := r.read(chunk):
            h.update(block)
            f.write(block)
    if h.hexdigest() != sha256:
        part.unlink()
        raise RuntimeError(f"sha256 mismatch for {url}")
    part.replace(dest)
