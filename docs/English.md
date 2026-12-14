# Codex ↔ Antigravity Bridge

**Two coding harnesses, one project. Put both subscriptions to work from either chat.**

Call **Antigravity from Codex** using your Antigravity allowance, or **Codex from Antigravity** using your Codex allowance. Eligible signed-in subscriptions need no extra API key.

Bridge connects both coding harnesses through local MCP. Compare plans, request a second review or hand off an entire task. Each harness uses its own tools to edit the project and run commands, then returns results to your chat. Third-party APIs are optional.

> Each account covers its own steps, including planning and review. Allowances stay separate. Bridge cannot pool or transfer credits and does not switch accounts automatically when a limit is reached.

[简体中文](../README.md) · **English**　 ![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB) [![MIT](https://img.shields.io/badge/License-MIT-16a085)](../LICENSE)

[Copy an install prompt](#install) · [Try both directions](#verify) · [Manual setup](#manual) · [Subscriptions and APIs](#providers)

![Delegate the CSV interface to Antigravity and the export endpoint to Codex](./codex-bridge-demo.gif)

*Illustration · Two ways to delegate parts of one CSV export feature. Either harness can take either role.*

## One feature across two harnesses

Suppose an orders page needs CSV export. Agree on `GET /api/orders/export` and reuse the order list filters. Try either handoff or use both.

**From Codex to Antigravity** · `agy` works in the project using your Antigravity account.

```text
Use antigravity_execute to delegate the CSV export UI to Antigravity. Reuse the existing button and request components. Pass the current filters to GET /api/orders/export, prevent double clicks during download and show a permission message on 403. Limit edits to the frontend and its tests. Run them and report the changes and results.
```

**From Antigravity to Codex** · `codex app-server` works in the same project using your Codex account.

```text
Use codex_execute to have Codex implement GET /api/orders/export. Reuse order filters and access controls. Handle commas, quotes and newlines. Limit changes to the backend. Add tests for unauthorized access, empty results and CSV escaping. Report changed files, test commands and exit codes.
```

Prefer one chat? Have your current assistant handle its part and delegate the rest. The agents share project files and keep separate conversations. Include the interface contract and edit scope in each handoff.

| Workflow | Codex leads | Antigravity leads |
| --- | --- | --- |
| Discuss | Two models discuss, model B reviews the patch | Same |
| Lead plans | Codex plans → Antigravity edits | Antigravity plans → Codex edits |
| Delegate planning | Antigravity plans → Codex edits | Codex plans → Antigravity edits |
| Skip planning | Antigravity executes | Codex executes |

<a id="install"></a>

## Copy one prompt to install

**Paste one prompt into the client you already use.** Both configure the two directions. Run just once. macOS or Linux is recommended. Complete any sign-in steps yourself.

<details>
<summary><strong>Paste into Codex (expand)</strong></summary>

```text
Install and verify Codex-Antigravity-Bridge on this machine. Start with Codex → Antigravity and configure both directions. Perform the work, not just a walkthrough.
Repository https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge
1. Check the OS, Git, Python 3.11+, codex and agy, including login status. Use official sources for missing dependencies. Pause for interactive login or elevated permissions when required. Never ask for keys. On Windows check shell compatibility and keep host and WSL paths separate.
2. Clone into a stable user-owned directory. For an existing checkout verify the origin and local edits, then fast-forward only if safe. Inspect the scripts and follow the README manual setup. Back up existing config. Preserve other servers, models, permissions and customized plugins.
3. Register antigravity_bridge via codex mcp add with absolute Python and run_server.py paths and a separate CODEX_SETTINGS_FILE. Then build the plugin with scripts/build_plugin.py, validate with agy plugin validate --strict, install and enable codex-orchestrator. Avoid duplicate registrations.
4. Reload MCP without interrupting active jobs. Check codex mcp list and agy plugin list. From Codex call codex_ask with target="antigravity" and the repository as cwd. Ask for a read-only trace of a target/model mismatch. Verify the function and regression test against the source. Test the reverse direction if accessible. Report paths, tool visibility, verified results, missing checks and any client that needs a fresh chat.
```

</details>

<details>
<summary><strong>Paste into Antigravity (expand)</strong></summary>

```text
Install and verify Codex-Antigravity-Bridge on this machine. Start with Antigravity → Codex and configure both directions. Perform the work, not just a walkthrough.
Repository https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge
1. Check the OS, Git, Python 3.11+, codex and agy, including login status. Use official sources for missing dependencies. Pause for interactive login or elevated permissions when required. Never ask for keys. On Windows check shell compatibility and keep host and WSL paths separate.
2. Clone into a stable user-owned directory. For an existing checkout verify the origin and local edits, then fast-forward only if safe. Inspect the scripts and follow the README manual setup. Back up existing config. Preserve other servers, models, permissions and customized plugins.
3. Build the plugin with scripts/build_plugin.py, validate with agy plugin validate --strict, install and enable codex-orchestrator. Then register antigravity_bridge via codex mcp add with absolute Python and run_server.py paths and a separate CODEX_SETTINGS_FILE. Avoid duplicate registrations.
4. Reload MCP without interrupting active jobs. Check codex mcp list and agy plugin list. From Antigravity call codex_ask with target="codex" and the repository as cwd. Ask for a read-only trace of a target/model mismatch. Verify the function and regression test against the source. Test the reverse direction if accessible. Report paths, tool visibility, verified results, missing checks and any client that needs a fresh chat.
```

</details>

<a id="verify"></a>

## Verify both directions after setup

Open this repository in both clients. Send one prompt in each direction.

**① In Codex, ask Antigravity to trace the request**

```text
Use codex_ask with target="antigravity" and the absolute repository path as cwd. Ask for a read-only review. If codex_run_task receives target="codex" and model="antigravity/test", which CLI starts? Do not submit the conflicting request. Cite the function and the regression test that support your answer.
```

**② In Antigravity, ask Codex to run the regression suite**

```text
Use codex_start_task with target="codex" and the absolute repository path as cwd. Have Codex run python3 -B -m unittest discover -s tests -p test_bidirectional.py -v using Python 3.11+ without editing source files. Poll codex_task_status until done. Return the job_id, actual model, exit code and test summary. Identify the assertion that rules out a misrouted job. Preserve any errors.
```

**Check the evidence.** `_resolve_effective_request` in [client.py](../codex_mcp/client.py) raises `ValueError` before either CLI starts. The [regression test](../tests/test_bidirectional.py) checks `launch.assert_not_called()`. All eight tests passed locally on Python 3.12. Check both clients’ tool calls and the job receipt separately to verify live delegation.

<a id="manual"></a>

## Manual setup

On macOS or Linux, install Python 3.11+, [Codex CLI](https://github.com/openai/codex) and [Antigravity](https://antigravity.google/). Sign in to both CLIs. The Python server uses the standard library and the dashboard comes prebuilt.

```bash
git clone https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge.git
cd Codex-Antigravity-Bridge
python3 --version
codex login status
agy models
```

**1 · Connect Codex to Antigravity**

```bash
codex mcp add antigravity_bridge \
  --env CODEX_SETTINGS_FILE="$HOME/.codex/antigravity-bridge-settings.json" \
  -- "$(command -v python3)" "$PWD/run_server.py"
```

**2 · Connect Antigravity to Codex**

```bash
python3 scripts/build_plugin.py --replace
agy plugin validate --strict ./dist/antigravity/codex-orchestrator
agy plugin install ./dist/antigravity/codex-orchestrator
```

Reload MCP in both clients and open fresh chats. Open **Plugins → 模型调度台** in Antigravity or run `python3 monitor_web.py` and switch hosts in the [local dashboard](http://127.0.0.1:8765/). Check existing registrations before adding a duplicate.

## MCP tools

| MCP tool | Purpose |
| --- | --- |
| `codex_ask` | Inspect files read-only with an explicit `target` |
| `codex_run_task` / `codex_start_task` | Run now or dispatch in the background |
| `codex_orchestrate_task` | Set `paradigm` to either planning direction, `debate`, `codex_execute` or `antigravity_execute` |
| `codex_task_status` / `codex_cancel_task` | Wait or cancel by `job_id` at the source. Both hosts can retrieve finished jobs if they share the local job file. |

<a id="providers"></a>

## Subscriptions and third-party APIs

| Route | Setup | Usage |
| --- | --- | --- |
| Existing subscriptions | Sign in to the official Codex and Antigravity CLIs. Codex-Antigravity-Bridge needs no additional API key for this route. | Eligible calls use the respective account’s available allowance. Check each account for limits and extra charges. |
| Third-party API | Under Model Providers, add DeepSeek, OpenRouter or a custom OpenAI-compatible endpoint. Set the base URL, model ID and key, test the connection and enable it. | The provider bills separately. Use `env:MY_API_KEY` to reference a variable in the server environment. |

Third-party models can answer questions, run standalone tasks and participate in two-model discussions. Supply `model="provider_id/model_id"` and omit `target`. Dedicated Codex and Antigravity modes validate the provider.

**Access and costs**　Planning is read-only. Executors can edit the workspace and run commands. Use a separate branch and review the diff. Model providers receive requests and usage counts toward your accounts. Discussions and retries consume extra calls. Keep secrets out of prompts.

## What we verified

We tested background dispatch, planned execution and direct execution in both directions using six isolated Git directories. Each executor hashed a distinct random input and wrote a receipt. **All six receipts matched an independent SHA-256 calculation byte for byte.** The four orchestrated runs each passed a separate smoke test with exit code 0. Our setup included Antigravity Desktop, a Codex chat and an ephemeral app-server session bundled with Codex Desktop. This checks routing and file writes. It does not measure patch quality on complex projects.

Run the tests locally. Rebuild the dashboard only when changing the UI.

```bash
python3 -m unittest discover -s tests -v
npm ci --prefix ui
npm run build --prefix ui
```

---

Built on [poliucode/antigravity-codex-mcp](https://github.com/poliucode/antigravity-codex-mcp) under the [MIT license](../LICENSE). This edition adds bidirectional dispatch, host-aware direct execution and cross-client receipt lookup.

**Saved a few trips between windows? Star the project ⭐** or [share your workflow](https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge/issues).
