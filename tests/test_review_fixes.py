"""Regression tests for security, concurrency, orchestration, and reliability fixes."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest import mock

from codex_mcp.agent_tools import _build_command_env, execute_workspace_tool
from codex_mcp.client import CodexAppServerClient
from codex_mcp.orchestration import (
    _parse_verdict,
    run_orchestration_workflow,
)
from codex_mcp.project_memory import ProjectMemory
from codex_mcp.providers import ProviderManager, ProviderStore, _mask_headers
from codex_mcp.settings import SettingsStore
from codex_mcp.telemetry import TelemetryStore
import monitor_web
import run_server


class TestReviewFixes(unittest.TestCase):
    def test_defaults_reload_and_isolate_mutable_metadata(self):
        from codex_mcp.discovery import read_codex_defaults
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "models_cache.json").write_text('{"models":[{"slug":"m"}]}')
            first = read_codex_defaults(root)
            first["cached_models"]["m"]["supported_reasoning_levels"].append("low")
            (root / "config.toml").write_text('model = "m"')
            second = read_codex_defaults(root)
            self.assertEqual(second["default_model"], "m")
            self.assertEqual(second["cached_models"]["m"]["supported_reasoning_levels"], [])

    def test_dashboard_reload_after_atomic_replace(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(run_server, "UI_DIST_DIR", Path(tmp)):
            path = Path(tmp) / "dashboard.html"
            path.write_text("one")
            self.assertEqual(run_server._read_ui_resource(run_server.DASHBOARD_URI), "one")
            replacement = Path(tmp) / "next"
            replacement.write_text("two")
            replacement.replace(path)
            self.assertEqual(run_server._read_ui_resource(run_server.DASHBOARD_URI), "two")

    def test_model_discovery_reuses_only_recent_successful_lists(self):
        from codex_mcp.providers import _agy_models
        with mock.patch("codex_mcp.providers.subprocess.run") as call, \
             mock.patch("codex_mcp.providers.time.monotonic", return_value=10) as clock:
            call.return_value.stdout = "first\tFirst"
            self.assertIn("first", _agy_models("test-agy"))
            _agy_models("test-agy")
            call.assert_called_once()
            clock.return_value = 100
            call.return_value.stdout = "second\tSecond"
            self.assertIn("second", _agy_models("test-agy"))

    def test_agent_tools_strips_secrets_from_command_env_and_blocks_dangerous_patterns(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "sk-secret-value-123456",
                "MY_CUSTOM_TOKEN": "tok-secret-999",
                "DB_PASSWORD": "pw-secret-999",
                "SAFE_APP_ENV": "development",
            },
            clear=False,
        ):
            env = _build_command_env()
            self.assertNotIn("OPENAI_API_KEY", env)
            self.assertNotIn("MY_CUSTOM_TOKEN", env)
            self.assertNotIn("DB_PASSWORD", env)
            self.assertEqual(env.get("SAFE_APP_ENV"), "development")

        with tempfile.TemporaryDirectory() as tmpdir:
            for cmd in (
                "rm -r -f /",
                "rm --recursive --force /tmp/foo",
                "cat ~/.gemini/config/codex-mcp-providers.json",
                "echo evil > .git/hooks/pre-commit",
                "cat .git/config",
            ):
                out, _, _ = execute_workspace_tool(
                    "run_command",
                    {"command": cmd},
                    cwd=tmpdir,
                    sandbox="workspace-write",
                    allow_run_command=True,
                )
                parsed = json.loads(out)
                self.assertIn("error", parsed, f"Expected command to be blocked: {cmd}")
                self.assertIn("Blocked potentially destructive command", parsed["error"])

    def test_provider_sensitive_headers_masked_and_preserved_on_upsert(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "providers.json"
            store = ProviderStore(path)
            public = store.upsert(
                {
                    "id": "relay",
                    "name": "Relay",
                    "base_url": "https://relay.example/v1",
                    "api_key": "sk-live-1234567890",
                    "models": ["gpt-5.4"],
                    "headers": {
                        "X-API-Key": "hdr-secret-9876543210",
                        "X-Custom-Tenant": "team-alpha",
                    },
                }
            )
            self.assertEqual(public["headers"]["X-Custom-Tenant"], "team-alpha")
            self.assertNotEqual(public["headers"]["X-API-Key"], "hdr-secret-9876543210")
            self.assertIn("****", public["headers"]["X-API-Key"])
            if os.name != "nt":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

            # Re-saving with the masked header value must preserve the original secret header
            store.upsert(
                {
                    "id": "relay",
                    "name": "Relay Updated",
                    "base_url": "https://relay.example/v1",
                    "api_key": public["api_key_masked"],
                    "models": ["gpt-5.4"],
                    "headers": public["headers"],
                }
            )
            raw = store.get_raw("relay")
            assert raw is not None
            self.assertEqual(raw["headers"]["X-API-Key"], "hdr-secret-9876543210")
            self.assertEqual(raw["api_key"], "sk-live-1234567890")
            self.assertEqual(_mask_headers({"Authorization": "Bearer abcdef123456"})["Authorization"], "Bear****3456")

    def test_provider_execute_ask_cancels_during_ttfb(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = ProviderStore(Path(tmpdir) / "providers.json")
            store.upsert(
                {
                    "id": "slow",
                    "name": "Slow Provider",
                    "base_url": "https://slow.example/v1",
                    "api_key": "sk-test-1234567890",
                    "models": ["slow-1"],
                }
            )
            mgr = ProviderManager(store=store, sessions_path=Path(tmpdir) / "ext.json")
            provider = store.get_raw("slow")
            assert provider is not None

            release = threading.Event()
            cancelled = False

            def slow_urlopen(*_args, **_kwargs):
                release.wait(timeout=5.0)
                raise RuntimeError("should not reach")

            def cancel_soon() -> None:
                nonlocal cancelled
                time.sleep(0.15)
                cancelled = True

            t = threading.Thread(target=cancel_soon, daemon=True)
            t.start()
            started = time.monotonic()
            try:
                with mock.patch("urllib.request.urlopen", side_effect=slow_urlopen):
                    with self.assertRaises(InterruptedError):
                        mgr.execute_ask(
                            provider=provider,
                            model_id="slow-1",
                            prompt="hello",
                            timeout_sec=30.0,
                            cancel_check=lambda: cancelled,
                        )
            finally:
                release.set()
            self.assertLess(time.monotonic() - started, 2.0)

    def test_verdict_parser_tolerates_markdown_and_aggregates_workflow_usage(self) -> None:
        self.assertEqual(_parse_verdict("\n\n**PROCEED**\nLooks good", ("PROCEED", "REVISE", "BLOCK")), "PROCEED")
        self.assertEqual(_parse_verdict("Verdict: `PASS`\nAll checks green", ("PASS", "ISSUES")), "PASS")
        self.assertEqual(_parse_verdict("### BLOCK\nToo risky", ("PROCEED", "REVISE", "BLOCK")), "BLOCK")
        self.assertNotIn(_parse_verdict("Looks fine to me", ("PROCEED", "REVISE", "BLOCK")), ("PROCEED", "REVISE", "BLOCK"))

        usage = {"input_tokens": 100, "cached_input_tokens": 20, "output_tokens": 50, "reasoning_output_tokens": 10, "total_tokens": 150}

        def discuss(participant, model, prompt, previous_thread):
            if "Inspect the actual changes against the user task" in prompt:
                text = "Verdict: `PASS`\nChanges verified."
            else:
                text = "Two models discussed the implementation."
            return {"text": text, "thread_id": f"t-{participant}", "token_usage": usage}

        def execute(model, prompt):
            return {
                "status": "completed",
                "text": "Done.",
                "changed_files": ["a.py"],
                "diff_stat": "1 file changed",
                "token_usage": {"input_tokens": 200, "cached_input_tokens": 0, "output_tokens": 100, "reasoning_output_tokens": 0, "total_tokens": 300},
            }

        res = run_orchestration_workflow(
            task="Fix bug",
            model_a="m-a",
            model_b="m-b",
            execution_model="m-exec",
            rounds=1,
            discuss=discuss,
            execute=execute,
            smoke_test=lambda _model, _prompt: {
                "text": "PASS\nTest passed.",
                "last_command_exit_code": 0,
                "token_usage": {"input_tokens": 200, "output_tokens": 100, "total_tokens": 300},
            },
        )
        self.assertEqual(res["workflow"]["outcome"], "approved")
        self.assertEqual(res["token_usage"]["total_tokens"], 1050)
        self.assertEqual(res["token_usage"]["input_tokens"], 700)
        self.assertIn("duration_ms", res)

    def test_deleting_provider_clears_workflow_model_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            client = CodexAppServerClient()
            client.settings = SettingsStore(root / "settings.json")
            client.providers = ProviderManager(
                store=ProviderStore(root / "providers.json"),
                sessions_path=root / "ext.json",
            )
            client.manage_providers(
                "save",
                provider={
                    "id": "ds",
                    "name": "DeepSeek",
                    "base_url": "https://api.deepseek.com",
                    "api_key": "sk-1234567890",
                    "models": ["deepseek-chat"],
                },
            )
            client.settings.update(
                {
                    "default_ask_model": "ds/deepseek-chat",
                    "workflow_model_a": "ds/deepseek-chat",
                    "workflow_model_b": "gpt-6.2-sol",
                    "workflow_execution_model": "ds/deepseek-chat",
                }
            )
            client.manage_providers("delete", provider_id="ds")
            self.assertEqual(client.settings.get_str("default_ask_model"), "")
            self.assertEqual(client.settings.get_str("workflow_model_a"), "")
            self.assertEqual(client.settings.get_str("workflow_model_b"), "gpt-6.2-sol")
            self.assertEqual(client.settings.get_str("workflow_execution_model"), "")

    def test_project_memory_key_trim_and_limit_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            db = root / "mem.sqlite3"
            with mock.patch.dict(os.environ, {"CODEX_PROJECT_MEMORY_FILE": str(db)}):
                mem = ProjectMemory()
                for i in range(10):
                    mem.write(str(root), f"  note-{i}  ", "save", f"value-{i}")
                res = mem.read(str(root), limit=3)
                self.assertEqual(len(res["notes"]), 3)
                self.assertEqual(res["total_count"], 10)
                self.assertEqual(len(res["keys"]), 10)
                self.assertIn("note-0", res["keys"])
                single = mem.read(str(root), "  note-0  ")
                self.assertEqual(single["notes"][0]["content"], "value-0")

                # Via MCP tool dispatch with limit parameter
                resp = run_server.handle_message(
                    mock.Mock(),
                    {
                        "method": "tools/call",
                        "params": {"name": "codex_project_memory_read", "arguments": {"cwd": str(root), "limit": 5}},
                    },
                )
                self.assertFalse(resp.get("isError"))
                self.assertEqual(len(resp["structuredContent"]["notes"]), 5)
                self.assertEqual(resp["structuredContent"]["total_count"], 10)

    def test_telemetry_store_atomic_trim_and_clear(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "telemetry.jsonl"
            store = TelemetryStore(path=path)
            for i in range(5):
                cid = store.start_call(tool="codex_ask", prompt=f"p{i}", model="m", reasoning_effort="high", sandbox="read-only", cwd=tmpdir)
                store.finish_call(cid, status="completed", duration_ms=10)
            snap = store.get_snapshot(limit=10)
            self.assertEqual(snap["stats"]["total_calls"], 5)
            store.clear()
            self.assertEqual(store.get_snapshot(limit=10)["stats"]["total_calls"], 0)

    def test_monitor_web_settings_paths_and_json_error_wrapper(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            home = Path(tmpdir)
            codex_dir = home / ".codex"
            codex_dir.mkdir(parents=True)
            custom = home / "custom-settings.json"
            (codex_dir / "config.toml").write_text(
                f'[mcp_servers."codex-orchestrator_bridge".env]\nCODEX_SETTINGS_FILE = "{custom}"\n',
                encoding="utf-8",
            )
            paths = monitor_web._monitor_settings_paths(home)
            self.assertEqual(paths["/"], custom)

            err_resp = monitor_web._invoke_monitor_call(mock.Mock(), {"name": "unknown_tool", "arguments": {}})
            self.assertTrue(err_resp["isError"])
            self.assertIn("Unknown tool", err_resp["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
