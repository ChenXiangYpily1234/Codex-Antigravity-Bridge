# Codex ↔ Antigravity Bridge

**一个项目，两套 Harness。无论从哪边开始，都能用上 Codex 和反重力的订阅额度。**

在 **Codex** 里调用 **反重力**，用反重力的额度。在 **反重力** 里调用 **Codex**，用 Codex 的额度。两边都已登录且套餐支持时，无需额外配置 API Key。

Bridge 通过本机 MCP 连接两套编程智能体运行环境（Harness）。你可以让它们分别拿出方案、互相审查，也可以把整个任务交给其中一方，让它用自己的工具读写项目、运行命令，再把结果带回当前对话。另支持第三方 API。

> 共享的是调用入口。每一步使用执行该步骤的账号额度，双方独立计量。额度不能互转或合并，Bridge 也不会在用尽时自动切换账号。

**简体中文** · [English](./docs/English.md)　 ![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB) [![MIT](https://img.shields.io/badge/License-MIT-16a085)](LICENSE)

[复制安装提示词](#install) · [试一次双向派单](#verify) · [手动安装](#manual) · [订阅与 API](#providers)

![从 Codex 调用反重力开发导出界面，从反重力调用 Codex 实现接口](docs/codex-bridge-demo.gif)

*分工示意 · 同一个 CSV 导出功能，两个方向的调用。前后端分工可自由互换。*

## 两套 Harness 怎么配合？

假设订单页要加一个「导出 CSV」按钮。前后端先约定接口为 `GET /api/orders/export`，沿用订单列表的筛选参数。以下两段可以分别发给对应客户端，也可以只用其中一段。

**在 Codex 里调用反重力**　由 `agy` 在项目目录中执行，使用反重力账号的可用额度。

```text
用 antigravity_execute 把订单导出界面交给反重力。复用现有按钮和请求组件，把当前筛选条件传给 GET /api/orders/export。下载期间防止重复点击，遇到 403 显示权限提示。只改前端和相关测试，跑完测试把改动和结果发回来。
```

**在反重力里调用 Codex**　由 `codex app-server` 在同一项目中执行，使用 Codex 账号的可用额度。

```text
用 codex_execute 让 Codex 实现 GET /api/orders/export。复用订单列表的筛选和数据权限，正确处理含逗号、引号和换行的字段。只改后端，补上越权、空结果和 CSV 转义测试，返回修改文件、测试命令和退出码。
```

想一直留在同一个窗口？让当前助手完成自己负责的部分，只把另一部分派出去。两端通过项目文件协作，各自保留独立对话。请在任务中写清接口约定和修改范围。

| 想怎么配合 | Codex 指挥 | 反重力指挥 |
| --- | --- | --- |
| 先商量 | 双模型讨论，执行后由模型 B 审查 | 同左 |
| 我来规划 | Codex 规划 → 反重力执行 | 反重力规划 → Codex 执行 |
| 对方规划 | 反重力规划 → Codex 执行 | Codex 规划 → 反重力执行 |
| 直接动手 | 反重力直接执行 | Codex 直接执行 |

<a id="install"></a>

## 复制一段提示词，让 AI 帮你装好

**任选一段，粘贴到你正在用的客户端。** 两段都会配置双向调用，只需执行一次。建议使用 macOS 或 Linux，首次登录需要你本人完成。点代码框右上角的复制按钮即可。

<details>
<summary><strong>复制给 Codex（点击展开）</strong></summary>

```text
请在这台电脑上直接安装并验证 Codex-Antigravity-Bridge，让我能从 Codex 指挥反重力，同时配置反向调用。请动手执行，不要只给我教程。
仓库 https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge
1. 检查操作系统、Git、Python 3.11+、codex 和 agy 的版本与登录状态。缺依赖时优先用官方渠道安装。登录、提权或授权需要我操作时再提示，别索取密钥。Windows 原生环境请先说明插件的 sh 依赖，别混用 WSL 和宿主路径。
2. 克隆到用户目录下的固定位置。已有仓库先核对来源和本地改动，只做安全的快进更新。检查安装脚本，按 README 的手动安装章节完成两端配置。先备份已有配置，只增改本项目条目，保留其他服务、模型与权限。
3. 先用 codex mcp add 注册 antigravity_bridge，使用 Python 和 run_server.py 的绝对路径，设置独立 CODEX_SETTINGS_FILE。再用 scripts/build_plugin.py 打包，执行 agy plugin validate --strict，安装并启用 codex-orchestrator。已有同名服务或插件先检查，避免重复安装和覆盖自定义内容。
4. 安全重载两端 MCP，别打断运行中的任务。核对 codex mcp list 和 agy plugin list，再从 Codex 调用 codex_ask，target="antigravity"，cwd 指向仓库，请对方只读追踪 target 与 model 冲突时的处理路径，返回函数名和对应测试，并与本地源码核对。能访问另一个客户端时再测反向。分别报告安装位置、工具是否可见、实测结果及未验证项。若当前对话仍缓存旧工具，明确告诉我需要在哪一端新开对话。
```

</details>

<details>
<summary><strong>复制给反重力 Antigravity（点击展开）</strong></summary>

```text
请在这台电脑上直接安装并验证 Codex-Antigravity-Bridge，让我能从反重力指挥 Codex，同时配置反向调用。请动手执行，不要只给我教程。
仓库 https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge
1. 检查操作系统、Git、Python 3.11+、codex 和 agy 的版本与登录状态。缺依赖时优先用官方渠道安装。登录、提权或授权需要我操作时再提示，别索取密钥。Windows 原生环境请先说明插件的 sh 依赖，别混用 WSL 和宿主路径。
2. 克隆到用户目录下的固定位置。已有仓库先核对来源和本地改动，只做安全的快进更新。检查安装脚本，按 README 的手动安装章节完成两端配置。先备份已有配置，只增改本项目条目，保留其他服务、模型与权限。
3. 先用 scripts/build_plugin.py 打包，执行 agy plugin validate --strict，安装并启用 codex-orchestrator。再用 codex mcp add 注册 antigravity_bridge，使用 Python 和 run_server.py 的绝对路径及独立 CODEX_SETTINGS_FILE。已有同名服务或插件先检查，避免重复安装和覆盖自定义内容。
4. 安全重载两端 MCP，别打断运行中的任务。核对 codex mcp list 和 agy plugin list，再从反重力调用 codex_ask，target="codex"，cwd 指向仓库，请对方只读追踪 target 与 model 冲突时的处理路径，返回函数名和对应测试，并与本地源码核对。能访问另一个客户端时再测反向。分别报告安装位置、工具是否可见、实测结果及未验证项。若当前对话仍缓存旧工具，明确告诉我需要在哪一端新开对话。
```

</details>

<a id="verify"></a>

## 安装后验证双向调用

用这个仓库就能试。两端都打开仓库根目录，先让一方找证据，再让另一方验证。下面两段分别发送。

**① 在 Codex 里，让反重力审查派单逻辑**

```text
调用 codex_ask，target="antigravity"，cwd 用本仓库绝对路径。请对方只读分析这个假设场景：codex_run_task 收到 target="codex" 和 model="antigravity/test" 时，会启动哪个 CLI？不要真的发出冲突请求。给出判断依据、函数名和对应的回归测试。
```

**② 在反重力里，让 Codex 跑回归测试**

```text
调用 codex_start_task，target="codex"，cwd 用本仓库绝对路径。让 Codex 用 Python 3.11+ 运行 python3 -B -m unittest discover -s tests -p test_bidirectional.py -v，不修改源码。用 codex_task_status 查询到结束，返回 job_id、实际执行模型、退出码和测试摘要。指出哪条断言能证明没有误派任务。若失败，保留原始报错。
```

**核对结果**　[请求校验](codex_mcp/client.py)中的 `_resolve_effective_request` 会抛出 `ValueError`。两个 CLI 都不会启动。[回归测试](tests/test_bidirectional.py)用 `launch.assert_not_called()` 验证这一点。当前版本在 Python 3.12 下本地运行 8 项测试全部通过。要确认双向调用，还要核对两个客户端的工具记录和任务回执。

<a id="manual"></a>

## 手动安装

以下命令适用于 macOS 和 Linux。先安装 Python 3.11+、[Codex CLI](https://github.com/openai/codex) 和 [Antigravity](https://antigravity.google/)，登录两个 CLI。Python 服务只用标准库，仓库已附带构建好的面板。

```bash
git clone https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge.git
cd Codex-Antigravity-Bridge
python3 --version
codex login status
agy models
```

**1 · 让 Codex 可以指挥反重力**

```bash
codex mcp add antigravity_bridge \
  --env CODEX_SETTINGS_FILE="$HOME/.codex/antigravity-bridge-settings.json" \
  -- "$(command -v python3)" "$PWD/run_server.py"
```

**2 · 让反重力可以指挥 Codex**

```bash
python3 scripts/build_plugin.py --replace
agy plugin validate --strict ./dist/antigravity/codex-orchestrator
agy plugin install ./dist/antigravity/codex-orchestrator
```

重新加载两端的 MCP 服务，打开新对话。通过反重力的 **Plugins → 模型调度台** 查看任务，或运行 `python3 monitor_web.py`，打开 [本地面板](http://127.0.0.1:8765/) 切换指挥方。已有同名服务时先检查原配置，避免重复注册。

## MCP 工具速查

| MCP 工具 | 用途 |
| --- | --- |
| `codex_ask` | 只读检查代码，指定 `target` 选择对方 |
| `codex_run_task` / `codex_start_task` | 立即执行或后台派单 |
| `codex_orchestrate_task` | 用 `paradigm` 选择规划方向、`debate`、`codex_execute` 或 `antigravity_execute` |
| `codex_task_status` / `codex_cancel_task` | 按 `job_id` 等待或取消。已结束的任务可在共用本机记录的两端查询 |

<a id="providers"></a>

## 用订阅额度还是第三方 API？

| 方式 | 如何使用 | 额度与费用 |
| --- | --- | --- |
| 已有订阅 | 在本机登录 Codex 和 `agy`，通过官方 CLI 派单，无需给桥接服务另填 API Key | 若账号的套餐包含相应模型，调用使用该账号可用额度。具体限额和额外计费以各自账号设置为准 |
| 第三方 API | 在调度台的「模型来源」添加 DeepSeek、OpenRouter 或自定义 OpenAI 兼容接口，填写 Base URL、模型 ID 和密钥，测试连接后启用 | 由对应服务商独立计费。可用 `env:MY_API_KEY` 引用服务进程的环境变量 |

第三方模型可用于问答、单独任务和双模型讨论。指定 Codex 或反重力的专用模式会校验模型来源。调用第三方模型时请指定 `model="服务商ID/模型ID"`，省略 `target`。

**权限与费用**　规划只读。执行任务可以写工作区并运行命令，建议先用独立分支，合并前检查差异。两端会使用各自已登录账号的模型额度，讨论和重试会增加调用。模型请求会发送给对应服务商。请勿在提示中放密钥。

## 怎么确认真的跑通了？

本机用 6 个独立 Git 目录，分别测试了两个方向的后台派单、先规划再执行、跳过规划直接执行。每个目录放入不同的随机文件，要求执行方计算 SHA-256 并写回一份结果。独立复算后 **6 份结果逐字节一致**，4 个编排任务的单独烟测退出码均为 0。测试使用了反重力桌面端、Codex 对话和桌面版自带的临时 app-server 会话。这验证了调度和文件写入，未评估复杂项目的修复质量。

开发者可以运行以下命令复查本地测试，修改面板时再重新构建。

```bash
python3 -m unittest discover -s tests -v
npm ci --prefix ui
npm run build --prefix ui
```

---

基于 [poliucode/antigravity-codex-mcp](https://github.com/poliucode/antigravity-codex-mcp) 扩展，沿用 [MIT 许可证](LICENSE)。这个版本增加了双向派单、按指挥方切换的直接执行模式和跨端回执查询。

**如果它帮你省下了在两个窗口之间来回复制的时间，欢迎点个 Star ⭐**　也欢迎在 [Issues](https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge/issues) 分享你最常用的分工方式。
