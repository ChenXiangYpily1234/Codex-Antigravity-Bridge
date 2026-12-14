import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from codex_mcp.project_memory import ProjectMemory
import run_server


class TestProjectMemory(unittest.TestCase):
    def test_mcp_notes_persist_and_are_scoped_to_the_worktree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo, other = root / "repo", root / "other"
            nested = repo / "nested"
            nested.mkdir(parents=True)
            other.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            database = root / "notes.sqlite3"
            with mock.patch.dict(os.environ, {"CODEX_PROJECT_MEMORY_FILE": str(database)}):
                def call(tool, **arguments):
                    response = run_server.handle_message(mock.Mock(), {
                        "method": "tools/call", "params": {"name": tool, "arguments": arguments},
                    })
                    self.assertFalse(response.get("isError"), response)
                    return response["structuredContent"]

                read = "codex_project_memory_read"
                write = "codex_project_memory_write"
                self.assertEqual(call(read, cwd=str(repo))["notes"], [])
                self.assertFalse(database.exists())
                call(write, cwd=str(nested), key="test-command", action="save", content="Use node main.mjs.")
                call(write, cwd=str(repo), key="test-command", action="save", content="Use node --test.")
                notes = call(read, cwd=str(nested), key="test-command")["notes"]
                self.assertEqual([note["content"] for note in notes], ["Use node --test."])
                self.assertEqual(call(read, cwd=str(other))["notes"], [])
                self.assertIn("Use node --test.", ProjectMemory().prompt_context(str(repo)))
                if os.name != "nt":
                    self.assertEqual(database.stat().st_mode & 0o777, 0o600)
                self.assertTrue(call(write, cwd=str(repo), key="test-command", action="delete")["deleted"])
                self.assertEqual(call(read, cwd=str(repo))["notes"], [])
