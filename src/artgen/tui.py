"""`artgen tui`: a terminal screen for the author — browse output folders, mark them yes or no, watch runs and stop apps.

Marks live in <out>/.marks.json ({folder name: "yes" | "no"}) so an agent can read the author's verdicts.
The helpers above `run` need no Textual, so they are tested on their own.
"""

import json
from pathlib import Path

MARKS = ".marks.json"


def folders(out: Path) -> list[Path]:
    """Output folders, newest first; .runs and other dot folders are skipped."""
    if not out.is_dir():
        return []
    return sorted((d for d in out.iterdir() if d.is_dir() and not d.name.startswith(".")), key=lambda d: d.name, reverse=True)


def images(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.png"))


def marks(out: Path) -> dict[str, str]:
    try:
        return json.loads((out / MARKS).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def mark(out: Path, name: str, verdict: str | None) -> dict[str, str]:
    """Sets (or with None clears) the verdict on one folder and writes the file through a temp file."""
    m = marks(out)
    if verdict is None:
        m.pop(name, None)
    else:
        m[name] = verdict
    tmp = out / (MARKS + ".tmp")
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(out / MARKS)
    return m


def _colour(cls: str) -> str:
    for part, colour in (("Loader", "cyan"), ("Sampler", "magenta"), ("Detailer", "magenta"), ("Conditioning", "yellow"),
                         ("CLIP", "yellow"), ("SnapRef", "bright_magenta"), ("Anima", "bright_magenta"), ("IPAdapter", "bright_magenta"),
                         ("Save", "bold green"), ("Image", "green"), ("VAE", "green"), ("Latent", "green")):
        if part in cls:
            return colour
    return "white"


def graph(wf: dict, title: str = "workflow"):
    """The workflow as a tree hanging from its SaveImage nodes: each branch is an input (name <- node).

    A node reached again (a loader feeds many) is shown once in full and then as a pointer, so the tree stays short.
    """
    from rich.text import Text
    from rich.tree import Tree

    seen: set[str] = set()

    def label(k: str, via: str = "") -> Text:
        n = wf[k]
        t = Text(f"{via} ← " if via else "", style="dim")
        t.append(f"{n['class_type']}", style=_colour(n["class_type"]))
        t.append(f" #{k}", style="dim")
        values = [f"{a}={v}" for a, v in n["inputs"].items() if not isinstance(v, list) and not (isinstance(v, str) and len(v) > 40)]
        if values:
            t.append("  " + " ".join(values), style="dim")
        return t

    def grow(branch, k: str) -> None:
        seen.add(k)
        for name, v in wf[k]["inputs"].items():
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and v[0] in wf:
                if v[0] in seen:
                    branch.add(Text(f"{name} ← ", style="dim") + Text(f"↑ {wf[v[0]]['class_type']} #{v[0]}", style="dim italic"))
                else:
                    grow(branch.add(label(v[0], name)), v[0])

    root = Tree(Text(title, style="bold"))
    for k in sorted((k for k, n in wf.items() if n["class_type"] == "SaveImage"), key=lambda k: wf[k]["inputs"].get("filename_prefix") != "artgen"):
        grow(root.add(label(k)), k)
    return root


def bar(done: int, total: int, width: int = 20) -> str:
    """A text progress bar, e.g. "██████░░░░ 3/5"."""
    full = round(width * done / total) if total else 0
    return f"{'█' * full}{'░' * (width - full)} {done}/{total}"


def counts(out: Path) -> str:
    m = marks(out)
    names = [d.name for d in folders(out)]
    yes, no = (sum(m.get(n) == v for n in names) for v in ("yes", "no"))
    return f"yes {yes} · no {no} · open {len(names) - yes - no}"


def thumbnail(path: Path, width: int = 48, lines: int = 24):
    """The picture as half-block characters: each cell shows two pixels, the upper one as text, the lower as background."""
    from PIL import Image
    from rich.color import Color
    from rich.style import Style
    from rich.text import Text

    try:
        with Image.open(path) as im:
            im = Image.alpha_composite(Image.new("RGBA", im.size, (40, 40, 40, 255)), im.convert("RGBA")).convert("RGB")  # cut-outs on dark grey
            width = min(width, max(1, round(2 * lines * im.width / im.height)))  # tall pictures get narrower, not taller
            h = max(2, round(width * im.height / im.width) // 2 * 2)
            px = im.resize((width, h)).load()
    except OSError:
        return Text("(cannot read the picture)")
    t = Text()
    for y in range(0, h, 2):
        for x in range(width):
            t.append("▀", Style(color=Color.from_rgb(*px[x, y]), bgcolor=Color.from_rgb(*px[x, y + 1])))
        t.append("\n")
    return t


def run(out: Path, show, workflow_dirs: list[Path] = ()) -> None:
    from textual.app import App, ComposeResult
    from textual.binding import Binding
    from textual.containers import Horizontal, Vertical, VerticalScroll
    from textual.widgets import DataTable, Footer, Header, Static, TabbedContent, TabPane

    from artgen import runs, workflow

    class Artgen(App):
        TITLE = "artgen"
        CSS = "#folders { width: 1fr; } #preview { width: 52; padding: 0 1; } #counts { padding: 0 1; }"
        BINDINGS = [
            Binding("y", "verdict('yes')", "yes"), Binding("n", "verdict('no')", "no"), Binding("u", "verdict(None)", "clear"),
            Binding("o", "open", "open images"), Binding("w", "used", "workflow used"), Binding("r", "refresh", "refresh"),
            Binding("1", "tab('outputs')", "outputs"), Binding("2", "tab('workflows')", "workflows"), Binding("3", "tab('runs')", "runs"),
            Binding("S", "stop", "stop Modal apps"), Binding("q", "quit", "quit"),
        ]
        armed = False  # S must be pressed twice: stopping kills runs in progress

        def compose(self) -> ComposeResult:
            yield Header()
            with TabbedContent():
                with TabPane("Outputs", id="outputs"):
                    yield Static(id="counts")
                    with Horizontal():
                        yield DataTable(id="folders", cursor_type="row")
                        with Vertical(id="preview"):
                            yield Static(id="thumb")
                            yield Static(id="files")
                with TabPane("Workflows", id="workflows"):
                    yield DataTable(id="wflist", cursor_type="row")
                    with VerticalScroll():
                        yield Static(id="wfview")
                with TabPane("Runs", id="runs"):
                    yield DataTable(id="apps", cursor_type="row")
                    yield Static(id="status")
            yield Footer()

        def on_mount(self) -> None:
            self.query_one("#folders", DataTable).add_columns("mark", "folder", "images")
            self.query_one("#apps", DataTable).add_columns("kind", "id", "state")
            w = self.query_one("#wflist", DataTable)
            w.add_columns("workflow", "from")
            for name, path in sorted(workflow._sources(workflow_dirs).items()):
                w.add_row(name, "work" if any(path.parent == Path(d) for d in workflow_dirs) else "bundled")
            self.action_refresh()
            self.query_one("#folders", DataTable).focus()
            self.set_interval(10, self._runs)

        def _selected(self) -> Path | None:
            t = self.query_one("#folders", DataTable)
            if not t.row_count:
                return None
            return out / str(t.get_row_at(t.cursor_row)[1])

        def action_refresh(self) -> None:
            t = self.query_one("#folders", DataTable)
            row = t.cursor_row
            t.clear()
            m = marks(out)
            for d in folders(out):
                t.add_row(m.get(d.name, ""), d.name, len(images(d)))
            if t.row_count:
                t.move_cursor(row=min(row, t.row_count - 1))
            self.query_one("#counts", Static).update(counts(out))
            self._runs()

        apps: list = []

        def _runs(self) -> None:
            """Local runs now; the Modal list (a slow subprocess) in a thread, so the screen never waits on it."""
            self._draw_runs()
            self.run_worker(self._fetch_apps, thread=True, exclusive=True, group="modal")

        def _fetch_apps(self) -> None:
            try:
                apps, status = runs.modal_apps(), None
            except Exception as e:  # not logged in, no network, timed out: show it instead of crashing the screen
                apps, status = [], f"modal app list failed: {e}"
            self.call_from_thread(self._got_apps, apps, status)

        def _got_apps(self, apps: list, status: str | None) -> None:
            self.apps = apps
            self._draw_runs()
            self.query_one("#status", Static).update(status or f"{len(apps)} artgen app(s) up on Modal. S twice stops them all.")

        def _draw_runs(self) -> None:
            t = self.query_one("#apps", DataTable)
            t.clear()
            for r in runs.running(out):
                t.add_row("local run", str(r["pid"]), bar(r.get("done", len(r["dests"])), r.get("jobs", 0)) + " jobs")
            for a in self.apps:
                t.add_row("Modal app", a["app_id"], a["state"])

        def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
            if event.data_table.id == "wflist":
                name = str(event.data_table.get_row_at(event.cursor_row)[0])
                text = workflow._sources(workflow_dirs)[name].read_text(encoding="utf-8")
                self.query_one("#wfview", Static).update(graph(json.loads(text), name))
            if event.data_table.id == "folders" and (d := self._selected()):
                pics = images(d)
                self.query_one("#thumb", Static).update(thumbnail(pics[0]) if pics else "")
                self.query_one("#files", Static).update("\n".join(p.name for p in pics) or "(no images)")

        def check_action(self, action: str, parameters: tuple) -> bool:
            # y / n / u / o / w act on the selected output folder, which is only on screen in the Outputs tab
            return action not in ("verdict", "open", "used") or self.query_one(TabbedContent).active == "outputs"

        def action_verdict(self, verdict: str | None) -> None:
            if d := self._selected():
                mark(out, d.name, verdict)
                self.action_refresh()

        def action_open(self) -> None:
            if (d := self._selected()) and (pics := images(d)):
                show(pics)

        def action_used(self) -> None:
            """The filled workflow.json that made the selected output folder, in the Workflows tab."""
            if (d := self._selected()) and (f := d / "workflow.json").is_file():
                self.query_one("#wfview", Static).update(graph(json.loads(f.read_text(encoding="utf-8")), f"{d.name}/workflow.json"))
                self.query_one(TabbedContent).active = "workflows"

        def action_tab(self, tab: str) -> None:
            self.query_one(TabbedContent).active = tab

        def on_tabbed_content_tab_activated(self, event: TabbedContent.TabActivated) -> None:
            # keys go to the list of the tab just opened, by key or by click
            self.query_one({"outputs": "#folders", "workflows": "#wflist", "runs": "#apps"}[event.pane.id], DataTable).focus()

        def action_stop(self) -> None:
            if not self.armed:
                self.armed = True
                self.notify("Press S again to stop every artgen app on Modal.", severity="warning")
                return
            self.armed = False
            self.notify("stopping…")
            self.run_worker(self._stop, thread=True, group="modal-stop")

        def _stop(self) -> None:
            try:
                stopped, errors = runs.stop_all()
            except Exception as e:  # modal app list failed: say so instead of crashing the screen
                stopped, errors = [], [str(e)]
            self.call_from_thread(self.notify, f"stopped {len(stopped)} app(s)" + "".join(f"\n{e}" for e in errors),
                                  severity="error" if errors else "information")
            self.call_from_thread(self._runs)

    Artgen().run()
