"""Keeps Modal apps from piling up, and lets an agent wait for a generation started in the background."""

import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

APP = "artgen"
LIVE = ("ephemeral", "deployed", "initializing", "running")


def modal_apps() -> list[dict]:
    """artgen apps on the Modal account that are still up, wherever they were started."""
    out = subprocess.run([sys.executable, "-m", "modal", "app", "list", "--json"], capture_output=True, text=True, check=True,
                         timeout=30).stdout
    return [a for a in json.loads(out) if a["description"] == APP and a["state"] in LIVE]


def guard(max_apps: int) -> None:
    live = modal_apps()
    if len(live) >= max_apps:
        ids = ", ".join(a["app_id"] for a in live)
        raise SystemExit(f"{len(live)} artgen app(s) already up ({ids}); wait for them (artgen wait) or stop them (artgen stop)")


def stop_all() -> tuple[list[str], list[str]]:
    """Stops every artgen app; returns the stopped ids and one error line per app that did not stop."""
    stopped, errors = [], []
    for i in [a["app_id"] for a in modal_apps()]:
        # --yes: modal asks for confirmation otherwise; no stdin and captured output, so it never waits or draws over the TUI
        try:
            r = subprocess.run([sys.executable, "-m", "modal", "app", "stop", "--yes", i], stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            errors.append(f"{i}: modal app stop timed out")
            continue
        if r.returncode:
            last = (r.stderr or r.stdout).strip().splitlines()
            errors.append(f"{i}: {last[-1] if last else f'exit {r.returncode}'}")
        else:
            stopped.append(i)
    return stopped, errors


def _alive_windows(pid: int) -> bool:
    import ctypes

    k = ctypes.windll.kernel32  # type: ignore[attr-defined]
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259  # STILL_ACTIVE


def alive(pid: int) -> bool:
    if os.name == "nt":  # on Windows, os.kill(pid, 0) sends CTRL_C_EVENT instead of checking
        return _alive_windows(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _write(f: Path, info: dict) -> None:
    """Replaces the marker in one step, so a reader never sees half of it."""
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(info))
    tmp.replace(f)


@contextmanager
def marker(out: Path, info: dict):
    """<out>/.runs/<pid>.json while generating, renamed to <pid>.done at exit for `wait` to collect; a failure is kept in "error"."""
    d = out / ".runs"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{os.getpid()}.json"
    info = {"pid": os.getpid(), "started": time.time(), "dests": [], "done": 0, **info}
    _write(f, info)

    def record(dest: Path | None = None, step: bool = True) -> None:
        """A finished job (step) and, when given, the folder it wrote."""
        if dest:
            info["dests"].append(str(dest))
        info["done"] += step
        _write(f, info)

    try:
        yield record
    except BaseException as e:
        info["error"] = f"{type(e).__name__}: {e}"[:300]
        raise
    finally:
        info["finished"] = time.time()
        _write(f, info)
        f.replace(d / f"{os.getpid()}.done")


def running(out: Path) -> list[dict]:
    """Runs still in progress; the marker of a process that died without finishing becomes a failed .done."""
    found = []
    for f in sorted((out / ".runs").glob("*.json")):
        try:
            info = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if alive(info["pid"]):
            found.append(info)
        else:
            _write(f, info | {"error": info.get("error", "the process ended without finishing")})
            f.replace(f.with_suffix(".done"))
    return found


def wait(out: Path, timeout: float, poll: float = 5) -> tuple[list[str], list[str]]:
    """Blocks until no run is in progress under `out`, then returns (and clears) the output folders of finished runs
    and one line per run that failed."""
    deadline = time.time() + timeout
    while runs := running(out):
        if time.time() > deadline:
            raise SystemExit(f"still running after {timeout:.0f}s: pids {[r['pid'] for r in runs]}")
        time.sleep(poll)
    dests, errors = [], []
    for f in sorted((out / ".runs").glob("*.done")):
        info = json.loads(f.read_text())
        dests += info["dests"]
        if "error" in info:
            errors.append(f"pid {info['pid']}: {info['error']} ({info.get('done', 0)}/{info.get('jobs', '?')} jobs done)")
        f.unlink()
    return dests, errors
