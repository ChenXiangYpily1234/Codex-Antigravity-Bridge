from __future__ import annotations

from datetime import datetime, timezone
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from codex_mcp.cli_updater import CLIUpdater


class TestCLIUpdater(unittest.TestCase):
    def test_codex_update_uses_the_bridge_codex_binary_resolver(self) -> None:
        updater = CLIUpdater(
            Path(tempfile.gettempdir()) / "unused-codex-updater-state.json",
            which=lambda name: f"/usr/local/bin/{name}",
        )
        with mock.patch("codex_mcp.cli_updater.find_codex_exe", return_value="/Applications/ChatGPT.app/Contents/Resources/codex"):
            self.assertEqual(updater._find("codex"), "/Applications/ChatGPT.app/Contents/Resources/codex")
        self.assertEqual(updater._find("agy"), "/usr/local/bin/agy")

    def test_updates_each_cli_once_per_local_day(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            calls: list[list[str]] = []

            def run(command, **_kwargs):
                calls.append(command)
                name = Path(command[0]).name
                if command[1] == "--version":
                    return subprocess.CompletedProcess(command, 0, f"{name} 1.0.0", "")
                return subprocess.CompletedProcess(command, 0, "Already on latest version", "")

            now = [datetime(2026, 12, 11, 12, tzinfo=timezone.utc)]
            updater = CLIUpdater(
                Path(tmp) / "update-state.json", run=run,
                which=lambda name: f"/usr/bin/{name}", now=lambda: now[0],
            )

            first = updater.update()
            self.assertEqual(first["clis"]["codex"]["status"], "up_to_date")
            self.assertEqual(first["clis"]["agy"]["status"], "up_to_date")
            self.assertEqual(sum(command[1] == "update" for command in calls), 2)

            calls.clear()
            second = updater.update()
            self.assertEqual(second["clis"]["codex"]["status"], "skipped_today")
            self.assertEqual(second["clis"]["agy"]["status"], "skipped_today")
            self.assertEqual(calls, [])

            now[0] = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)
            third = updater.update()
            self.assertEqual(third["clis"]["codex"]["status"], "up_to_date")
            self.assertEqual(third["clis"]["agy"]["status"], "up_to_date")
            self.assertEqual(sum(command[1] == "update" for command in calls), 2)

    def test_failed_update_is_not_retried_the_same_day(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            calls: list[list[str]] = []

            def run(command, **_kwargs):
                calls.append(command)
                return subprocess.CompletedProcess(command, 1, "", "network unavailable")

            updater = CLIUpdater(
                Path(tmp) / "update-state.json", run=run,
                which=lambda name: f"/usr/bin/{name}",
                now=lambda: datetime(2026, 12, 11, 12, tzinfo=timezone.utc),
            )
            first = updater.update()
            self.assertEqual(first["clis"]["codex"]["status"], "failed")
            self.assertEqual(first["clis"]["agy"]["status"], "failed")
            calls.clear()
            second = updater.update()
            self.assertEqual(second["clis"]["codex"]["status"], "skipped_today")
            self.assertEqual(second["clis"]["agy"]["status"], "skipped_today")
            self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
