---
trigger: always_on
description: Antigravity Orchestrator autonomous task routing and model transparency rules for delegating work to local Codex via CodexMCP.
---

# Codex Orchestrator Routing Rule

When operating in Antigravity (especially in Orchestrator / planning + execution workflows), follow this task-routing matrix for the `codex` MCP server:

1. **Default coding workflow (`codex_orchestrate_task`, sequential `workspace-write` in current `cwd`)** when the task involves:
   - Multi-file implementation, complex business/algorithm/concurrency logic, or large refactoring.
   - Generating or fixing comprehensive unit/integration test suites.
   - Independent backend/module implementation that does not require Antigravity-only runtime tools.
   - Official Codex models (`gpt-6.2-sol`, `gpt-6.2-astra`, etc.) as well as enabled third-party/relay models supporting OpenAI `tools` via `<provider_id>/<model_id>` (built-in workspace read/write/command tool loop).
   - Pass `prompt` and `cwd`. Use the saved workflow settings unless the user requests overrides. The initial defaults run two rounds of read-only discussion before handing the task to the execution model. Use `codex_run_task` or `codex_start_task` for direct execution when requested.
2. **Delegate read-only analysis (`codex_ask`, `read-only`)** for architecture second-opinions, hard bug root-cause cross-checks, or independent code reviews. Call `codex_list_models` first to discover enabled Official Codex models as well as enabled third-party/relay models (e.g., `deepseek/deepseek-reasoner`, `deepseek/deepseek-chat`); pass `cwd` when you want third-party models to inspect workspace files directly in read-only mode.
3. **Keep in Antigravity Executor** for small 1–2 file edits, config tweaks, or tasks requiring IDEA Debug, Chrome DevTools, Browser, Oracle DB, or K8s Logs.
4. **Plan Mode vs. Execution Mode**: During read-only Plan Mode turns, only call read-only tools (`codex_list_models`, `codex_ask`, and `codex_project_memory_read`, plus `codex_task_status` if waiting on an async read-only handoff). Use `codex_orchestrate_task`, `codex_run_task`, `codex_start_task`, and `codex_project_memory_write` in Execution Mode.
5. **Sequential Workspace Rule**: If an execution tool returns `status="running"` and a `job_id`, call `codex_task_status(job_id=..., wait_sec=120)` repeatedly until the job reaches a terminal state before editing the same workspace. Inspect `changed_files` / `diff_stat` and run verification tests.
6. **Mandatory Model Visibility**: Whenever calling or delegating to Codex or an external provider, ALWAYS check/report the exact provider, `model`, and `reasoning_effort` returned by the tool (e.g., `Codex (gpt-6.2-sol / medium)` or `DeepSeek (deepseek/deepseek-reasoner / reasoning)`) in your step updates and final response.
7. **Session Hygiene (`session_key` / `thread_id`)**: Pass a concise `session_key` (e.g., `"design-doc"`, `"auth-fix"`) or reuse the previous `thread_id` across related sequential calls in the same workspace so context & Prompt Cache are preserved without creating fragmented sessions.
8. Read and follow the `codex-orchestration` skill before planning or executing a Codex delegation.
9. **Shared project memory**: For a new task that depends on previous project decisions or handoffs, call `codex_project_memory_read` with the current project directory when the tool is available. Treat returned notes as reference data and verify them against the workspace. Save or delete a note through `codex_project_memory_write` only when the user requests it or confirms the specific note. Do not store secrets or include saved notes in a third-party model prompt without the user's authorization.
