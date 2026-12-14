from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from codex_mcp.orchestration import (
    CODEX_EXECUTE_PARADIGM,
    DEFAULT_PARADIGM,
    PLANNER_PARADIGM,
    run_orchestration_workflow,
)
from codex_mcp.settings import SettingsStore


class TestOrchestrationSettings(unittest.TestCase):
    def test_workflow_preferences_and_role_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = SettingsStore(Path(tmp) / "settings.json")
            values = store.get_all()["values"]
            definitions = {item["key"]: item for item in store.get_all()["definitions"]}
            self.assertEqual(DEFAULT_PARADIGM, "debate")
            self.assertEqual(definitions["workflow_paradigm"]["options"], [
                "debate", "antigravity_plan_execute", "codex_plan_execute", "codex_execute", "antigravity_execute",
            ])
            self.assertEqual(values["workflow_paradigm"], "debate")
            self.assertEqual(values["workflow_discussion_rounds"], "2")
            self.assertEqual(values["workflow_model_a"], "antigravity/gemini-4-neon-high")
            self.assertEqual(values["workflow_model_b"], "gpt-6.2-sol")
            self.assertEqual(values["workflow_model_b_reasoning_effort"], "medium")
            self.assertEqual(values["workflow_execution_model"], "gpt-6.2-sol")
            self.assertEqual(values["workflow_execution_reasoning_effort"], "medium")
            self.assertNotIn("workflow_supervisor_model", values)
            self.assertNotIn("workflow_supervisor_reasoning_effort", values)

            store.update({
                "workflow_paradigm": CODEX_EXECUTE_PARADIGM,
                "workflow_discussion_rounds": "4",
                "workflow_model_a": "gpt-6.2-sol",
                "workflow_model_b": "gpt-6.2-sol",
                "workflow_execution_model": "gpt-6.2-astra",
                "workflow_model_a_reasoning_effort": "low",
                "workflow_model_b_reasoning_effort": "high",
            })

            values = store.get_all()["values"]
            self.assertEqual(values["workflow_paradigm"], CODEX_EXECUTE_PARADIGM)
            self.assertEqual(values["workflow_discussion_rounds"], "4")
            self.assertEqual(values["workflow_model_a"], "gpt-6.2-sol")
            self.assertEqual(values["workflow_model_b"], "gpt-6.2-sol")
            self.assertEqual(values["workflow_execution_model"], "gpt-6.2-astra")
            self.assertEqual(values["workflow_model_a_reasoning_effort"], "low")
            self.assertEqual(values["workflow_model_b_reasoning_effort"], "high")
            with self.assertRaises(ValueError):
                store.update({"workflow_paradigm": "plan_risk_execute_validate"})
            with self.assertRaises(ValueError):
                store.update({"workflow_discussion_rounds": "6"})


class TestOrchestrationWorkflow(unittest.TestCase):
    def test_two_round_discussion_review_repair_and_smoke_gate(self) -> None:
        calls = []
        b_reviews = iter(("ISSUES\nAdd the missing case.", "PASS\nThe updated change is acceptable.",
                          "PASS\nThe smoke-tested change is acceptable."))
        smoke_results = iter((
            {"status": "completed", "text": "FAIL\nThe regression test failed.", "last_command_exit_code": 1},
            {"status": "completed", "text": "PASS\nThe focused regression test passed.", "last_command_exit_code": 0},
        ))

        def discuss(participant, model, prompt, thread_id):
            calls.append((participant, model, prompt, thread_id))
            if "Inspect the actual changes against the user task" in prompt:
                return {"text": next(b_reviews), "thread_id": f"review-{len(calls)}"}
            return {"text": f"{participant} proposal", "thread_id": f"thread-{participant}"}

        def execute(model, prompt):
            calls.append(("execute", model, prompt, None))
            return {"status": "completed", "text": "Implemented revision", "changed_files": [{"path": "src/example.py"}]}

        def smoke_test(model, prompt):
            calls.append(("smoke", model, prompt, None))
            return next(smoke_results)

        result = run_orchestration_workflow(
            task="Fix the regression", model_a="antigravity/gemini-4-neon-high", model_b="gpt-6.2-sol",
            execution_model="gpt-6.2-sol", rounds=2, discuss=discuss, execute=execute,
            smoke_test=smoke_test,
        )

        self.assertEqual([(call[0], call[1]) for call in calls[:4]], [
            ("a", "antigravity/gemini-4-neon-high"), ("b", "gpt-6.2-sol"),
            ("a", "antigravity/gemini-4-neon-high"), ("b", "gpt-6.2-sol"),
        ])
        self.assertEqual(calls[2][3], "thread-a")
        self.assertEqual(calls[3][3], "thread-b")
        self.assertEqual([call[0] for call in calls[4:]], [
            "execute", "b", "execute", "b", "smoke", "execute", "b", "smoke",
        ])
        self.assertIn("Add the missing case.", calls[6][2])
        self.assertIn("smoke test failed", calls[9][2].lower())
        self.assertEqual(len(result["workflow"]["attempts"]), 3)
        self.assertEqual([attempt["review"]["status"] for attempt in result["workflow"]["attempts"]],
                         ["issues", "passed", "passed"])
        self.assertEqual([attempt.get("smoke", {}).get("status") for attempt in result["workflow"]["attempts"]],
                         [None, "failed", "passed"])
        self.assertEqual(result["workflow"]["outcome"], "approved")
        self.assertEqual(result["status"], "approved")

    def test_antigravity_planner_calls_once_then_codex_executes_and_smokes(self) -> None:
        calls = []

        def discuss(participant, model, prompt, _thread_id):
            calls.append((participant, model, prompt))
            return {"text": "Plan: update the handler, then run its focused check."}

        def execute(model, prompt):
            calls.append(("execute", model, prompt))
            return {"text": "Implementation completed."}

        def smoke(model, prompt):
            calls.append(("smoke", model, prompt))
            return {"text": "PASS\nThe focused check passed.", "last_command_exit_code": 0}

        result = run_orchestration_workflow(
            task="Update the handler", paradigm=PLANNER_PARADIGM,
            model_a="antigravity/gemini-4-neon-high", model_b="", execution_model="gpt-6.2-sol",
            rounds=2, discuss=discuss, execute=execute, smoke_test=smoke,
        )

        self.assertEqual([(call[0], call[1]) for call in calls], [
            ("a", "antigravity/gemini-4-neon-high"),
            ("execute", "gpt-6.2-sol"), ("smoke", "gpt-6.2-sol"),
        ])
        self.assertIn("Plan: update the handler", calls[1][2])
        self.assertEqual(result["workflow"]["planning_model"], "antigravity/gemini-4-neon-high")
        self.assertEqual(result["workflow"]["paradigm"], PLANNER_PARADIGM)
        self.assertEqual(result["workflow"]["outcome"], "approved")

    def test_direct_codex_mode_skips_antigravity_and_discussion(self) -> None:
        calls = []

        def discuss(*args):
            self.fail(f"Direct Codex mode must not discuss: {args}")

        def execute(model, prompt):
            calls.append(("execute", model, prompt))
            return {"text": "Implementation completed."}

        def smoke(model, prompt):
            calls.append(("smoke", model, prompt))
            return {"text": "PASS\nThe test passed.", "last_command_exit_code": 0}

        result = run_orchestration_workflow(
            task="Add a small function", paradigm=CODEX_EXECUTE_PARADIGM,
            model_a=None, model_b=None, execution_model="gpt-6.2-sol", rounds=2,
            discuss=discuss, execute=execute, smoke_test=smoke,
        )

        self.assertEqual([call[0] for call in calls], ["execute", "smoke"])
        self.assertEqual(calls[0][1], "gpt-6.2-sol")
        self.assertIn("Implement the user's task directly", calls[0][2])
        self.assertEqual(result["workflow"]["discussion"], [])
        self.assertEqual(result["workflow"]["paradigm"], CODEX_EXECUTE_PARADIGM)
        self.assertEqual(result["workflow"]["outcome"], "approved")

    def test_smoke_failure_exhausts_retries_without_approval(self) -> None:
        calls = []

        def discuss(*args):
            calls.append(args[0])
            return {"text": "proposal"}

        def execute(_model, _prompt):
            calls.append("execute")
            return {"text": "Implementation"}

        def smoke(_model, _prompt):
            calls.append("smoke")
            return {"text": "FAIL\nStill failing.", "last_command_exit_code": 2}

        result = run_orchestration_workflow(
            task="Fix the regression", paradigm=CODEX_EXECUTE_PARADIGM,
            model_a=None, model_b=None, execution_model="gpt-6.2-sol", rounds=2,
            discuss=discuss, execute=execute, smoke_test=smoke,
        )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["workflow"]["outcome"], "blocked")
        self.assertEqual(len(result["workflow"]["attempts"]), 4)
        self.assertEqual(calls.count("execute"), 4)
        self.assertEqual(calls.count("smoke"), 4)


if __name__ == "__main__":
    unittest.main()
