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
        return json.loads((out / MARKS).read_text())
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
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=2))
    tmp.replace(out / MARKS)
    return m


def run(out: Path, show) -> None:
    from textual.app import App, ComposeResult
    from textual.binding import Binding
    from textual.widgets import DataTable, Footer, Header, Static, TabbedContent, TabPane

    from artgen import runs

    class Artgen(App):
        TITLE = "artgen"
        BINDINGS = [
            Binding("y", "verdict('yes')", "yes"), Binding("n", "verdict('no')", "no"), Binding("u", "verdict(None)", "clear"),
            Binding("o", "open", "open images"), Binding("r", "refresh", "refresh"),
            Binding("S", "stop", "stop Modal apps"), Binding("q", "quit", "quit"),
        ]
        armed = False  # S must be pressed twice: stopping kills runs in progress

        def compose(self) -> ComposeResult:
            yield Header()
            with TabbedContent():
                with TabPane("Outputs", id="outputs"):
                    yield DataTable(id="folders", cursor_type="row")
                    yield Static(id="files")
                with TabPane("Runs", id="runs"):
                    yield DataTable(id="apps", cursor_type="row")
                    yield Static(id="status")
            yield Footer()

        def on_mount(self) -> None:
            self.query_one("#folders", DataTable).add_columns("mark", "folder", "images")
            self.query_one("#apps", DataTable).add_columns("kind", "id", "state")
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
            self._runs()

        def _runs(self) -> None:
            t = self.query_one("#apps", DataTable)
            t.clear()
            for r in runs.running(out):
                t.add_row("local run", str(r["pid"]), f"{len(r['dests'])}/{r.get('jobs', '?')} jobs")
            try:
                apps = runs.modal_apps()
            except Exception as e:  # not logged in, no network: show it instead of crashing the screen
                self.query_one("#status", Static).update(f"modal app list failed: {e}")
                return
            for a in apps:
                t.add_row("Modal app", a["app_id"], a["state"])
            self.query_one("#status", Static).update(f"{len(apps)} artgen app(s) up on Modal. S twice stops them all.")

        def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
            if event.data_table.id == "folders" and (d := self._selected()):
                self.query_one("#files", Static).update("\n".join(p.name for p in images(d)) or "(no images)")

        def action_verdict(self, verdict: str | None) -> None:
            if d := self._selected():
                mark(out, d.name, verdict)
                self.action_refresh()

        def action_open(self) -> None:
            if (d := self._selected()) and (pics := images(d)):
                show(pics)

        def action_stop(self) -> None:
            if not self.armed:
                self.armed = True
                self.notify("Press S again to stop every artgen app on Modal.", severity="warning")
                return
            self.armed = False
            stopped = runs.stop_all()
            self.notify(f"stopped {len(stopped)} app(s)")
            self._runs()

    Artgen().run()
