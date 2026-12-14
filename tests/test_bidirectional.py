"""Check delegation across the two MCP hosts without calling live models."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run_server
from codex_mcp.client import CodexAppServerClient


class BidirectionalTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Path, "home", return_value=self.root))
        self.enterContext(patch.dict(os.environ, {
            "CODEX_HOME": str(self.root / ".codex"),
            "CODEX_SETTINGS_FILE": str(self.root / "settings.json"),
            "CODEX_PROVIDERS_FILE": str(self.root / "providers.json"),
            "CODEX_TELEMETRY_FILE": str(self.root / "telemetry.jsonl"),
            "CODEX_PROJECT_MEMORY_FILE": str(self.root / "notes.sqlite3"),
        }))
        self.enterContext(patch("codex_mcp.providers._find_agy", return_value="agy"))
        self.client = CodexAppServerClient()
        self.addCleanup(self.client.shutdown)

    def call(self, tool, **args):
        return run_server._call_tool(self.client, tool, {
            "prompt": "Check the sample", "cwd": str(self.root), **args,
        })

    def test_direct_and_background_targets_override_opposite_defaults(self):
        self.client.settings.update({"default_task_model": "codex-test", "default_ask_model": "antigravity/default"})
        with patch.object(self.client, "_execute_turn", return_value={"text": "review"}) as codex, \
             patch.object(self.client.providers, "execute_ask", return_value={"text": "edited"}) as agy:
            self.assertEqual(self.call("codex_ask", target="codex")["text"], "review")
            self.assertEqual(codex.call_args.kwargs["sandbox"], "read-only")
            self.assertIsNone(codex.call_args.kwargs["model"])
            self.assertEqual(self.call("codex_run_task", target="antigravity")["text"], "edited")
            self.assertEqual(agy.call_args.kwargs["model_id"], "default")
            self.assertEqual(agy.call_args.kwargs["sandbox"], "workspace-write")
            job = self.call("codex_start_task", target="antigravity", model="antigravity/test")
            status = self.client.task_status(job["job_id"], wait_sec=2)
            self.assertEqual(status["result"]["text"], "edited")
            self.assertEqual(agy.call_args.kwargs["model_id"], "test")
            self.assertEqual(codex.call_count, 1)

    def test_conflicts_and_missing_cli_never_dispatch_to_another_provider(self):
        with patch.object(self.client, "_launch_job") as launch:
            for args in ({"target": "unknown"}, {"target": "codex", "model": "antigravity/test"},
                         {"target": "antigravity", "model": "gpt-test"}, {"target": "codex", "thread_id": "ext-test"}):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    self.call("codex_run_task", **args)
            with patch("codex_mcp.providers._find_agy", return_value=None), self.assertRaisesRegex(ValueError, "agy"):
                self.call("codex_run_task", target="antigravity")
            self.client.settings.update({"allow_external_workspace_write": False})
            with self.assertRaisesRegex(ValueError, "allow_external_workspace_write"):
                self.call("codex_start_task", target="antigravity")
            self.client.settings.update({"model_override_mode": "force", "default_task_model": "test"})
            with self.assertRaisesRegex(ValueError, "target"):
                self.call("codex_run_task", target="antigravity")
            launch.assert_not_called()

    def test_direct_antigravity_uses_saved_executor_without_codex_or_planning(self):
        self.client.settings.update({
            "workflow_paradigm": "antigravity_execute", "workflow_model_a": "antigravity/test",
            "workflow_execution_model": "codex-test",
        })
        with patch.object(self.client.providers, "list_enabled_models", return_value=[{"id": "antigravity/test"}]), \
             patch.object(self.client, "list_models") as codex_catalog, \
             patch.object(self.client, "_execute_turn") as codex, \
             patch.object(self.client.providers, "execute_ask", side_effect=[
                 {"text": "Edited"}, {"text": "PASS", "last_command_exit_code": 0},
             ]) as agy:
            result = self.call("codex_orchestrate_task")
            with self.assertRaisesRegex(ValueError, "Antigravity"):
                self.call("codex_orchestrate_task", execution_model="codex-test")
        codex_catalog.assert_not_called()
        codex.assert_not_called()
        self.assertEqual([c.kwargs["model_id"] for c in agy.call_args_list], ["test", "test"])
        self.assertIn("Antigravity execution", agy.call_args_list[0].kwargs["prompt"])
        self.assertEqual(result["workflow"]["execution_model"], "antigravity/test")
        self.assertEqual(result["workflow"]["discussion"], [])
        self.assertNotIn("planning_model", result["workflow"])
        self.assertEqual(result["status"], "approved")

    def test_reverse_plan_executes_and_retries_with_the_configured_pair(self):
        self.client.settings.update({
            "workflow_paradigm": "codex_plan_execute", "workflow_model_a": "antigravity/test",
            "workflow_execution_model": "codex-test", "workflow_execution_reasoning_effort": "high",
        })
        models = {"models": [{"id": "codex-test"}, {"id": "antigravity/test"}]}
        with patch.object(self.client, "list_models", return_value=models), \
             patch.object(self.client, "_execute_turn", return_value={"text": "Implement just X."}) as planner, \
             patch.object(self.client.providers, "execute_ask", side_effect=[
                 {"text": "Edited"}, {"text": "PASS"}, {"text": "Retried"},
                 {"text": "PASS", "last_command_exit_code": 0},
             ]) as executor:
            result = self.call("codex_orchestrate_task")
        planner.assert_called_once()
        self.assertEqual(planner.call_args.kwargs["model"], "codex-test")
        self.assertEqual(planner.call_args.kwargs["reasoning_effort"], "high")
        self.assertEqual(planner.call_args.kwargs["sandbox"], "read-only")
        self.assertIn("Codex planning", planner.call_args.kwargs["prompt"])
        turns = [c.kwargs for c in executor.call_args_list]
        self.assertEqual([(t["model_id"], t["sandbox"]) for t in turns], [("test", "workspace-write")] * 4)
        self.assertIn("Implement just X.", turns[0]["prompt"])
        self.assertIn("Antigravity execution", turns[0]["prompt"])
        self.assertNotIn("Codex execution", turns[1]["prompt"])
        self.assertIn("Smoke test failed", turns[2]["prompt"])
        self.assertEqual(result["workflow"]["planning_model"], "codex-test")
        self.assertEqual(result["workflow"]["execution_model"], "antigravity/test")
        self.assertEqual(result["status"], "approved")

    def test_planner_directions_and_disabled_commands_fail_before_planning(self):
        models = {"models": [{"id": "codex-test"}, {"id": "antigravity/test"}]}
        with patch.object(self.client, "list_models", return_value=models), \
             patch.object(self.client, "_execute_turn") as codex, patch.object(self.client.providers, "execute_ask") as agy:
            for paradigm in ("codex_plan_execute", "antigravity_plan_execute"):
                for wrong in ("codex-test", "antigravity/test"):
                    with self.subTest(paradigm=paradigm, wrong=wrong), self.assertRaises(ValueError):
                        self.call("codex_orchestrate_task", paradigm=paradigm, model_a=wrong, execution_model=wrong)
            self.client.settings.update({"allow_external_run_command": False})
            with self.assertRaisesRegex(ValueError, "allow_external_run_command"):
                self.call("codex_orchestrate_task", paradigm="codex_plan_execute",
                          model_a="codex-test", execution_model="antigravity/test")
            codex.assert_not_called()
            agy.assert_not_called()

    def test_cli_permissions_and_exit_evidence(self):
        provider, slug = self.client.providers.resolve_route("antigravity/test", None)
        for sandbox, commands in (("read-only", True), ("workspace-write", False), ("workspace-write", True)):
            with self.subTest(sandbox=sandbox, commands=commands), patch("subprocess.Popen") as popen:
                proc = popen.return_value.__enter__.return_value
                proc.returncode = proc.poll.return_value = 0
                response = {"status": "SUCCESS", "response": "PASS"}
                events = [
                    {"event": "init", "init": {"model": "test"}},
                    {"event": "step_update", "step_update": {"tool_name": "run_command", "state": "DONE",
                     "tool_info": {"output": "Command exited with code 1.\n\nCommand exited with code 0."}}},
                    {"event": "result", "result": response},
                ]
                output = json.dumps(response) if sandbox == "read-only" else "\n".join(map(json.dumps, events))
                proc.communicate.return_value = (output, "")
                result = self.client.providers.execute_ask(
                    provider=provider, model_id=slug, prompt="test", sandbox=sandbox,
                    cwd=str(self.root), enable_tools=True, allow_run_command=commands,
                )
                argv = popen.call_args.args[0]
                settings = json.loads(argv[argv.index("--settings") + 1])
                denied = settings["permissions"]["deny"]
                self.assertIn("--sandbox", argv)
                self.assertNotIn("--dangerously-skip-permissions", argv)
                self.assertIn("unsandboxed(*)", denied)
                self.assertIn("mcp(*)", denied)
                self.assertEqual("write_file(*)" in denied, sandbox == "read-only")
                self.assertEqual("command(*)" in denied, sandbox == "read-only" or not commands)
                self.assertEqual(result["sandbox"], sandbox)
                if sandbox == "workspace-write":
                    self.assertIn("accept-edits", argv)
                    self.assertIn("stream-json", argv)
                    if commands:
                        self.assertEqual(settings["toolPermission"], "proceed-in-sandbox")
                        self.assertEqual(result["last_command_exit_code"], 1)
                else:
                    self.assertIn("plan", argv)

    def test_child_codex_disables_only_the_bridge(self):
        config = self.root / ".codex" / "config.toml"
        config.parent.mkdir(exist_ok=True)
        config.write_text('[mcp_servers.antigravity_bridge]\ncommand="python"\n[mcp_servers.other]\ncommand="other"\n')
        with patch("subprocess.Popen", side_effect=OSError("stop")) as popen, \
             patch.object(type(self.client), "codex_exe", "codex"), self.assertRaisesRegex(RuntimeError, "stop"):
            self.client.ensure_started()
        argv = popen.call_args.args[0]
        self.assertIn("mcp_servers.antigravity_bridge.enabled=false", argv)
        self.assertNotIn("mcp_servers.other.enabled=false", argv)
        self.assertNotIn("enabled=false", config.read_text())

    def test_cli_denied_command_is_not_success_and_cancel_stops_process(self):
        provider, slug = self.client.providers.resolve_route("antigravity/test", None)
        args = dict(provider=provider, model_id=slug, prompt="edit", sandbox="workspace-write",
                    cwd=str(self.root), enable_tools=True)
        with patch("subprocess.Popen") as popen, patch("codex_mcp.providers._terminate_process_tree") as stop:
            proc = popen.return_value.__enter__.return_value
            proc.returncode = proc.poll.return_value = 0
            denied = {"status": "SUCCESS", "response": "PASS", "denied_actions": [{"action": "command"}]}
            proc.communicate.return_value = (json.dumps({"event": "result", "result": denied}), "")
            with self.assertRaisesRegex(RuntimeError, "command"):
                self.client.providers.execute_ask(**args)
            proc.poll.return_value = None
            with self.assertRaises(InterruptedError):
                self.client.providers.execute_ask(**args, cancel_check=lambda: True)
            stop.assert_called_once_with(proc)
