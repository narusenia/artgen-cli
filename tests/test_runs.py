import tempfile
import unittest
from pathlib import Path

from artgen import runs


class RunsTest(unittest.TestCase):
    def test_wait_collects_folders_of_finished_runs(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            with runs.marker(out, {}) as record:
                record(out / "a")
                self.assertEqual(len(runs.running(out)), 1)
            self.assertEqual(runs.running(out), [])
            self.assertEqual(runs.wait(out, timeout=1, poll=0), ([str(out / "a")], []))
            self.assertEqual(runs.wait(out, timeout=1, poll=0), ([], []))

    def test_wait_reports_a_failed_run_and_a_dead_one(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            with self.assertRaises(RuntimeError), runs.marker(out, {"jobs": 2}) as record:
                record(out / "a")
                raise RuntimeError("boom")
            (out / ".runs/999999.json").write_text('{"pid": 999999, "dests": []}')
            dests, errors = runs.wait(out, timeout=1, poll=0)
            self.assertEqual(dests, [str(out / "a")])
            self.assertEqual(len(errors), 2)
            self.assertIn("boom", "".join(errors))

    def test_marker_of_dead_process_is_not_running(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            (out / ".runs").mkdir()
            (out / ".runs/999999.json").write_text('{"pid": 999999, "dests": []}')
            self.assertEqual(runs.running(out), [])



class WindowsTest(unittest.TestCase):
    def test_alive_never_signals_on_windows(self):
        from unittest import mock

        with mock.patch.object(runs.os, "name", "nt"), mock.patch.object(runs, "_alive_windows", return_value=True) as w, \
                mock.patch.object(runs.os, "kill") as kill:
            self.assertTrue(runs.alive(123))
        w.assert_called_once_with(123)
        kill.assert_not_called()

    def test_show_uses_startfile_on_windows(self):
        from unittest import mock

        from artgen import cli

        a = cli.parser().parse_args(["show", "a.png", "b.png"])
        with mock.patch.object(cli.platform, "system", return_value="Windows"), \
                mock.patch.object(cli.os, "startfile", create=True) as start, mock.patch.object(cli.subprocess, "run") as run:
            a.func(a)
        self.assertEqual(start.call_count, 2)
        run.assert_not_called()

    def test_stop_all_confirms_without_a_prompt_and_keeps_going_after_a_failure(self):
        import subprocess
        from unittest import mock

        apps = [{"app_id": "ap-1"}, {"app_id": "ap-2"}]
        results = [subprocess.CompletedProcess([], 1, "", "boom"), subprocess.CompletedProcess([], 0, "", "")]
        with mock.patch.object(runs, "modal_apps", return_value=apps), \
                mock.patch.object(runs.subprocess, "run", side_effect=results) as run:
            self.assertEqual(runs.stop_all(), (["ap-2"], ["ap-1: boom"]))
        for call in run.call_args_list:
            self.assertIn("--yes", call.args[0])
            self.assertIs(call.kwargs["stdin"], subprocess.DEVNULL)


if __name__ == "__main__":
    unittest.main()
