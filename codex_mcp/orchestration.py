"""Multi-model discussion workflows used by the Antigravity orchestrator."""

from __future__ import annotations

from collections.abc import Callable
import re
import time
from typing import Any


DEFAULT_PARADIGM = "debate"
PLANNER_PARADIGM = "antigravity_plan_execute"
CODEX_PLANNER_PARADIGM = "codex_plan_execute"
CODEX_EXECUTE_PARADIGM = "codex_execute"
ANTIGRAVITY_EXECUTE_PARADIGM = "antigravity_execute"
PLANNING_ROLES = {
    PLANNER_PARADIGM: ("Antigravity", "Codex"),
    CODEX_PLANNER_PARADIGM: ("Codex", "Antigravity"),
}
DIRECT_ROLES = {CODEX_EXECUTE_PARADIGM: "Codex", ANTIGRAVITY_EXECUTE_PARADIGM: "Antigravity"}
ANTIGRAVITY_EXECUTION = (CODEX_PLANNER_PARADIGM, ANTIGRAVITY_EXECUTE_PARADIGM)
WORKFLOW_PARADIGMS = (DEFAULT_PARADIGM, *PLANNING_ROLES, *DIRECT_ROLES)
MAX_DISCUSSION_ROUNDS = 5
MAX_DISCUSSION_CHARS = 4000
MAX_IMPLEMENTATION_ATTEMPTS = 4

_VERDICT_PREFIX_RE = re.compile(r"^(?:verdict|status|decision|result)\s*[:：-]\s*", re.IGNORECASE)
_VERDICT_TOKEN_RE = re.compile(r"([A-Za-z_]+)")


def _parse_verdict(text: str, allowed: tuple[str, ...]) -> str:
    """Extract a structured verdict from the first non-empty line, tolerating Markdown wrappers."""
    allowed_set = {item.upper() for item in allowed}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        cleaned = line.lstrip("#>*`-_ ").rstrip("*`_ ")
        cleaned = _VERDICT_PREFIX_RE.sub("", cleaned).strip().lstrip("*`_ ").rstrip("*`_ ")
        match = _VERDICT_TOKEN_RE.match(cleaned)
        if match:
            token = match.group(1).upper()
            if token in allowed_set:
                return token
        return cleaned[:80]
    return ""


def _accumulate_usage(total: dict[str, int] | None, addition: Any) -> dict[str, int] | None:
    if not isinstance(addition, dict):
        return total
    keys = (
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
        "reasoning_output_tokens",
        "total_tokens",
    )
    acc = dict(total) if total is not None else {k: 0 for k in keys}
    any_val = False
    for k in keys:
        val = addition.get(k)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            acc[k] = acc.get(k, 0) + int(val)
            any_val = True
    return acc if (any_val or total is not None) else None


def _model_text(result: dict[str, Any]) -> str:
    text = str(result.get("text") or "").strip()
    if not text:
        raise RuntimeError("A discussion model completed without returning text.")
    return text[:MAX_DISCUSSION_CHARS]


def _discussion_prompt(task: str, *, role: str, instruction: str, context: str = "") -> str:
    parts = [
        "You are one of two models discussing a code task before a separate execution model implements it.",
        f"Your role: {role}.",
        "Use the available read-only workspace tools and agents to inspect relevant files, search the project, and gather evidence. "
        "Do not edit files or use tools that change workspace state.",
        f"Original task:\n{task}",
    ]
    if context:
        parts.append(context)
    parts.append(instruction)
    parts.append("Be concrete and concise. State assumptions, proposed steps, risks, and unresolved points.")
    return "\n\n".join(parts)


def _planning_prompt(task: str, planner: str, executor: str) -> str:
    return (
        f"You are the {planner} planning model. Inspect the workspace with read-only tools, "
        f"then propose a concrete implementation plan for the separate {executor} execution model. "
        "Do not edit files or use tools that change workspace state.\n\n"
        f"Original task:\n{task}\n\n"
        "State the files and behavior involved, validation steps, risks, and unresolved assumptions."
    )


def _planner_execution_prompt(task: str, plan: str, planner: str, executor: str) -> str:
    return (
        f"You are the {executor} execution model. Inspect the current workspace, implement the original task, "
        f"and use the {planner} plan as guidance while resolving any errors from the actual code. "
        "Keep the change within scope and report the resulting diff and validation needed.\n\n"
        f"Original task:\n{task}\n\n{planner} plan:\n{plan}"
    )


def _direct_execution_prompt(task: str, executor: str) -> str:
    return (
        f"You are the {executor} execution model. Implement the user's task directly in the current workspace. "
        "Inspect the code and evidence, keep changes within scope, and report the resulting diff and validation needed.\n\n"
        f"Original task:\n{task}"
    )


def _execution_prompt(task: str, discussion: list[dict[str, Any]], rounds: int) -> str:
    transcript = "\n\n".join(
        f"Round {entry['round']} — Model {entry['participant'].upper()} ({entry['model']}):\n{entry['text']}"
        for entry in discussion
    )
    return (
        "You are the only model that writes code for this task. Implement the original task in the current workspace. "
        f"Two models discussed it over {rounds} round(s); use their analysis as guidance, "
        "then inspect the workspace and decide what is correct. Resolve disagreements from code and evidence. "
        "Keep the change within the requested scope and report what changed and any remaining uncertainty.\n\n"
        f"Original task:\n{task}\n\nDiscussion transcript:\n{transcript}"
    )


def _verify_changes(task, model, result, discuss, progress):
    if progress:
        progress("Reviewing the changes with model B")
    evidence = "\n".join(str(item) for item in result.get("changed_files", [])[:80])
    prompt = (
        "Inspect the actual changes against the user task using available read-only workspace tools or agents. "
        "Do not modify files or use tools that change workspace state. Treat the executor's report "
        "as a claim to check. Start with exactly PASS, ISSUES, or UNVERIFIED on its own line. "
        "Use PASS only when the evidence supports the requested behavior. List concrete discrepancies, "
        "missing validation, and the paths or checks you inspected. Do not repair anything.\n\n"
        f"User task:\n{task}\n\nReported changed files:\n{evidence}\n\n"
        f"Diff summary:\n{str(result.get('diff_stat') or '')[:4000]}\n\n"
        f"Executor report:\n{str(result.get('text') or '')[:MAX_DISCUSSION_CHARS]}"
    )
    response = {}
    try:
        response = discuss("b", model, prompt, None)
        answer = _model_text(response)
        verdict = _parse_verdict(answer, ("PASS", "ISSUES", "UNVERIFIED"))
        status = {"PASS": "passed", "ISSUES": "issues"}.get(verdict, "unverified")
    except (RuntimeError, ValueError) as exc:
        status, answer = "unverified", f"Verification did not finish: {exc}"
    return {"model": model, "status": status, "text": answer}, response.get("token_usage")


def _review_and_smoke(task, model_b, execution_model, prompt, discuss, execute, smoke_test, progress):
    total_usage = None
    attempts = []
    next_prompt = prompt
    for attempt in range(1, MAX_IMPLEMENTATION_ATTEMPTS + 1):
        if progress:
            progress(f"Implementation attempt {attempt}/{MAX_IMPLEMENTATION_ATTEMPTS}")
        result = dict(execute(execution_model, next_prompt))
        total_usage = _accumulate_usage(total_usage, result.get("token_usage"))
        review, usage = _verify_changes(task, model_b, result, discuss, progress)
        total_usage = _accumulate_usage(total_usage, usage)
        record = {"attempt": attempt, "review": review}
        attempts.append(record)
        feedback = review["text"]
        if review["status"] == "passed":
            if progress:
                progress("Running the execution model's smoke test")
            smoke = smoke_test(execution_model, (
                "You are the execution model that implemented this task. Run a separate small smoke test now that exercises the requested behavior. "
                "Do not edit source or test files during this smoke-test turn. "
                "Do not reuse earlier test claims. Run the actual validation command as the last shell command. "
                "Start your final response with exactly PASS or FAIL on its own line and report what was checked. "
                "Use FAIL if the check cannot be run or its output does not establish the requested behavior.\n\n"
                f"User task:\n{task}\n\nModel B's review:\n{review['text']}"
            ))
            total_usage = _accumulate_usage(total_usage, smoke.get("token_usage"))
            smoke_text = str(smoke.get("text") or "")[:MAX_DISCUSSION_CHARS]
            exit_code = smoke.get("last_command_exit_code")
            passed = _parse_verdict(smoke_text, ("PASS", "FAIL")) == "PASS" and exit_code == 0 and not smoke.get("changed_source")
            record["smoke"] = {"status": "passed" if passed else "failed", "exit_code": exit_code, "text": smoke_text}
            if passed:
                result["text"] = f"{result.get('text', '')}\n\nSmoke test:\n{smoke_text}"
                return result, attempts, total_usage
            feedback = f"Smoke test failed or could not be verified (last command exit code: {exit_code}).\n{smoke_text}"
            if smoke.get("changed_source"):
                feedback = f"The smoke test changed workspace files. Review those changes before retesting.\n{feedback}"
        next_prompt = (
            f"{prompt}\n\nA change already exists. Inspect it before editing. "
            f"Fix the issues below and report the updated diff.\n\n{feedback}"
        )
    result["text"] = f"Changes are not approved after {MAX_IMPLEMENTATION_ATTEMPTS} attempts.\n\n{feedback}"
    return result, attempts, total_usage


def _execute_and_smoke(task, execution_model, prompt, execute, smoke_test, progress):
    total_usage = None
    attempts = []
    next_prompt = prompt
    result: dict[str, Any] = {}
    feedback = ""
    for attempt in range(1, MAX_IMPLEMENTATION_ATTEMPTS + 1):
        if progress:
            progress(f"Implementation attempt {attempt}/{MAX_IMPLEMENTATION_ATTEMPTS}")
        result = dict(execute(execution_model, next_prompt))
        total_usage = _accumulate_usage(total_usage, result.get("token_usage"))
        if progress:
            progress("Running the execution model's smoke test")
        smoke = smoke_test(execution_model, (
            "You are the execution model. Run a separate small smoke test of the implementation now. "
            "Do not edit source or test files during this smoke-test turn. Run the actual validation command as "
            "the last shell command. Start your final response with exactly PASS or FAIL on its own line. "
            "Use FAIL if the check cannot be run or its output does not establish the requested behavior.\n\n"
            f"User task:\n{task}"
        ))
        total_usage = _accumulate_usage(total_usage, smoke.get("token_usage"))
        smoke_text = str(smoke.get("text") or "")[:MAX_DISCUSSION_CHARS]
        exit_code = smoke.get("last_command_exit_code")
        passed = _parse_verdict(smoke_text, ("PASS", "FAIL")) == "PASS" and exit_code == 0 and not smoke.get("changed_source")
        attempts.append({
            "attempt": attempt,
            "smoke": {"status": "passed" if passed else "failed", "exit_code": exit_code, "text": smoke_text},
        })
        if passed:
            result["text"] = f"{result.get('text', '')}\n\nSmoke test:\n{smoke_text}"
            return result, attempts, total_usage
        feedback = f"Smoke test failed or could not be verified (last command exit code: {exit_code}).\n{smoke_text}"
        if smoke.get("changed_source"):
            feedback = f"The smoke test changed workspace files. Review those changes before retesting.\n{feedback}"
        next_prompt = (
            f"{prompt}\n\nA change already exists. Inspect it before editing. "
            f"Fix the issue below and report the updated diff.\n\n{feedback}"
        )
    result["text"] = f"Changes did not pass smoke testing after {MAX_IMPLEMENTATION_ATTEMPTS} attempts.\n\n{feedback}"
    return result, attempts, total_usage


def run_orchestration_workflow(
    *,
    task: str,
    paradigm: str = DEFAULT_PARADIGM,
    model_a: str | None = None,
    model_b: str | None = None,
    execution_model: str,
    rounds: int,
    discuss: Callable[[str, str, str, str | None], dict[str, Any]],
    execute: Callable[[str, str], dict[str, Any]],
    progress: Callable[[str], None] | None = None,
    smoke_test: Callable[[str, str], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run one of the supported discussion, planning, or direct execution flows.

    ``discuss`` receives participant (``a`` or ``b``), model id, prompt, and the
    participant's previous thread id. ``execute`` receives the selected executor
    model and the synthesized task prompt. Only the debate and planner modes call
    ``discuss``. Direct execution goes straight to ``execute``.
    """
    task = task.strip()
    if not task:
        raise ValueError("Task prompt cannot be empty.")
    if paradigm not in WORKFLOW_PARADIGMS:
        raise ValueError(f"paradigm must be one of {', '.join(WORKFLOW_PARADIGMS)}.")
    if not execution_model.strip():
        raise ValueError("An execution model is required.")
    if paradigm not in DIRECT_ROLES and not (model_a or "").strip():
        raise ValueError("A planning or discussion model is required for the selected workflow.")
    if paradigm == DEFAULT_PARADIGM and not (model_b or "").strip():
        raise ValueError("Two discussion models and an execution model are required.")
    if paradigm == DEFAULT_PARADIGM and (isinstance(rounds, bool) or not isinstance(rounds, int) or not 1 <= rounds <= MAX_DISCUSSION_ROUNDS):
        raise ValueError(f"discussion rounds must be an integer between 1 and {MAX_DISCUSSION_ROUNDS}.")
    t0 = time.monotonic()
    threads: dict[str, str | None] = {"a": None, "b": None}
    latest = {"a": "", "b": ""}
    transcript: list[dict[str, Any]] = []
    total_usage: dict[str, int] | None = None

    def ask(participant: str, model: str, prompt: str, round_no: int) -> str:
        nonlocal total_usage
        if progress:
            if paradigm in PLANNING_ROLES:
                planner, executor = PLANNING_ROLES[paradigm]
                progress(f"{planner} planning for {executor}")
            else:
                progress(f"Discussion round {round_no}/{rounds}: model {participant.upper()}")
        response = discuss(participant, model, prompt, threads[participant])
        threads[participant] = response.get("thread_id") or threads[participant]
        total_usage = _accumulate_usage(total_usage, response.get("token_usage"))
        text = _model_text(response)
        transcript.append({"round": round_no, "participant": participant, "model": model, "text": text})
        return text

    if smoke_test is None:
        raise ValueError("The execution model requires a separate smoke-test turn.")

    if paradigm == DEFAULT_PARADIGM:
        for round_no in range(1, rounds + 1):
            previous = dict(latest)
            if round_no == 1:
                a_instruction = "Independently analyze the task and propose an approach. Do not assume another model has analyzed it."
                b_instruction = "Independently analyze the task and propose an approach. Do not assume another model has analyzed it."
                a_context = b_context = ""
            else:
                a_instruction = "Challenge the other model's latest analysis and revise your own position where warranted."
                a_context = f"Other model's latest analysis:\n{previous['b']}"
                b_instruction = "Respond to model A's latest analysis. Challenge gaps, resolve disagreements, and state a refined recommendation."
                b_context = f"Model A's latest analysis:\n{latest['a']}"
            latest["a"] = ask(
                "a", model_a or "",
                _discussion_prompt(task, role="debater A", instruction=a_instruction, context=a_context), round_no,
            )
            latest["b"] = ask(
                "b", model_b or "",
                _discussion_prompt(task, role="debater B", instruction=b_instruction, context=b_context), round_no,
            )
        prompt = _execution_prompt(task, transcript, rounds)
        result, attempts, usage = _review_and_smoke(
            task, model_b or "", execution_model, prompt, discuss, execute, smoke_test, progress,
        )
    elif paradigm in PLANNING_ROLES:
        planner, executor = PLANNING_ROLES[paradigm]
        plan = ask("a", model_a or "", _planning_prompt(task, planner, executor), 1)
        prompt = _planner_execution_prompt(task, plan, planner, executor)
        result, attempts, usage = _execute_and_smoke(task, execution_model, prompt, execute, smoke_test, progress)
    else:
        prompt = _direct_execution_prompt(task, DIRECT_ROLES[paradigm])
        result, attempts, usage = _execute_and_smoke(task, execution_model, prompt, execute, smoke_test, progress)

    total_usage = _accumulate_usage(total_usage, usage)
    if total_usage is not None:
        result["token_usage"] = total_usage
    result["duration_ms"] = max(int(result.get("duration_ms") or 0), int((time.monotonic() - t0) * 1000))
    result["workflow"] = {
        "paradigm": paradigm,
        "discussion_rounds": rounds if paradigm == DEFAULT_PARADIGM else 0,
        "execution_model": execution_model,
        "discussion": transcript,
    }
    if paradigm == DEFAULT_PARADIGM:
        result["workflow"]["discussion_models"] = {"a": model_a, "b": model_b}
    elif paradigm in PLANNING_ROLES:
        result["workflow"]["planning_model"] = model_a
    result["workflow"]["attempts"] = attempts
    last_attempt = attempts[-1] if attempts else {}
    review_passed = paradigm != DEFAULT_PARADIGM or last_attempt.get("review", {}).get("status") == "passed"
    smoke_passed = last_attempt.get("smoke", {}).get("status") == "passed"
    result["workflow"]["outcome"] = "approved" if review_passed and smoke_passed else "blocked"
    result["status"] = result["workflow"]["outcome"]
    return result
