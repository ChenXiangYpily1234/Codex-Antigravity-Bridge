# Codex Antigravity Bridge · MCP

**让 Codex 指挥反重力，也让反重力指挥 Codex。** 一方规划，另一方改代码、跑测试，结果回到发起任务的对话。

**可用自己的订阅额度，也支持第三方 API。**

**简体中文** · [English](./docs/English.md)　 ![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB) [![MIT](https://img.shields.io/badge/License-MIT-16a085)](LICENSE)

![Codex-Antigravity-Bridge · Codex → Antigravity → Codex · 1+11 = 12](docs/codex-bridge-demo.gif)

*真实 MCP 任务回放，时间经过压缩。Codex 和反重力各派出一次 `1+11`，两次都收到 `12`。*

> **试一试**　安装后，在 Codex 里说「让反重力用只读模式算 `1+11`，把对方的原始回答返回给我」。再到反重力里把接收方换成 Codex。

## 复制一段提示词，让 AI 帮你装好

**任选一段，粘贴到你正在用的客户端。** 两段都会配置双向调用，只需执行一次。建议使用 macOS 或 Linux，首次登录需要你本人完成。点代码框右上角的复制按钮即可。

### 复制给 Codex

```text
请在这台电脑上直接安装并验证 Codex-Antigravity-Bridge，让我能从 Codex 指挥反重力，同时配置反向调用。请动手执行，不要只给我教程。
仓库 https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge
1. 检查操作系统、Git、Python 3.11+、codex 和 agy 的版本与登录状态。缺依赖时优先用官方渠道安装。登录、提权或授权需要我操作时再提示，别索取密钥。Windows 原生环境请先说明插件的 sh 依赖，别混用 WSL 和宿主路径。
2. 克隆到用户目录下的固定位置。已有仓库先核对来源和本地改动，只做安全的快进更新。检查安装脚本，按 README 的手动安装章节完成两端配置。先备份已有配置，只增改本项目条目，保留其他服务、模型与权限。
3. 先用 codex mcp add 注册 antigravity_bridge，使用 Python 和 run_server.py 的绝对路径，设置独立 CODEX_SETTINGS_FILE。再用 scripts/build_plugin.py 打包，执行 agy plugin validate --strict，安装并启用 codex-orchestrator。已有同名服务或插件先检查，避免重复安装和覆盖自定义内容。
4. 安全重载两端 MCP，别打断运行中的任务。核对 codex mcp list 和 agy plugin list，再从 Codex 调用 codex_ask，target="antigravity"，cwd 指向仓库，要求只读返回 pyproject.toml 中的项目名和版本，与你本地读取的结果比对。能访问另一个客户端时再测反向。分别报告安装位置、工具是否可见、实测结果及未验证项。若当前对话仍缓存旧工具，明确告诉我需要在哪一端新开对话。
```

<details>
<summary><strong>复制给反重力 Antigravity（点击展开）</strong></summary>

```text
请在这台电脑上直接安装并验证 Codex-Antigravity-Bridge，让我能从反重力指挥 Codex，同时配置反向调用。请动手执行，不要只给我教程。
仓库 https://github.com/ChenXiangYpily1234/Codex-Antigravity-Bridge
1. 检查操作系统、Git、Python 3.11+、codex 和 agy 的版本与登录状态。缺依赖时优先用官方渠道安装。登录、提权或授权需要我操作时再提示，别索取密钥。Windows 原生环境请先说明插件的 sh 依赖，别混用 WSL 和宿主路径。
2. 克隆到用户目录下的固定位置。已有仓库先核对来源和本地改动，只做安全的快进更新。检查安装脚本，按 README 的手动安装章节完成两端配置。先备份已有配置，只增改本项目条目，保留其他服务、模型与权限。
3. 先用 scripts/build_plugin.py 打包，执行 agy plugin validate --strict，安装并启用 codex-orchestrator。再用 codex mcp add 注册 antigravity_bridge，使用 Python 和 run_server.py 的绝对路径及独立 CODEX_SETTINGS_FILE。已有同名服务或插件先检查，避免重复安装和覆盖自定义内容。
4. 安全重载两端 MCP，别打断运行中的任务。核对 codex mcp list 和 agy plugin list，再从反重力调用 codex_ask，target="codex"，cwd 指向仓库，要求只读返回 pyproject.toml 中的项目名和版本，与你本地读取的结果比对。能访问另一个客户端时再测反向。分别报告安装位置、工具是否可见、实测结果及未验证项。若当前对话仍缓存旧工具，明确告诉我需要在哪一端新开对话。
```

</details>

[跳到手动安装](#manual)

## 试试把同一个 bug 交给两个助手

假设你已经在 Codex 里定位到一个分页问题。无需复制整段对话，直接告诉它：

> 用 `codex_plan_execute`。你先只读检查分页逻辑，让反重力修复空列表返回 500 的问题。只改分页模块和相关测试。运行项目现有的分页测试，回报改了哪些文件、执行了什么命令和退出码。

想让反重力负责分析？在反重力里改用 `antigravity_plan_execute`，Codex 就会接手修改和验证。两端通过本机 MCP 服务调用对方的 CLI，任务在你指定的项目目录中运行，不会接管对方已打开的聊天窗口。

| 想怎么配合 | Codex 指挥 | 反重力指挥 |
| --- | --- | --- |
| 先商量 | 双模型讨论，执行后由模型 B 审查 | 同左 |
| 我来规划 | Codex 规划 → 反重力执行 | 反重力规划 → Codex 执行 |
| 对方规划 | 反重力规划 → Codex 执行 | Codex 规划 → 反重力执行 |
| 直接动手 | 反重力直接执行 | Codex 直接执行 |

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

## 第一次派单，先只读

在 Codex 中发送下面这句，把路径换成仓库的绝对路径。再到反重力中把目标改为 `codex`，就能验证另一个方向。

> 调用 `codex_ask`，指定 `target="antigravity"` 和 `cwd="/path/to/Codex-Antigravity-Bridge"`。请对方只读查看 run_server.py，找出负责后台任务的工具名，并列出对应函数。

| MCP 工具 | 用途 |
| --- | --- |
| `codex_ask` | 只读检查代码，指定 `target` 选择对方 |
| `codex_run_task` / `codex_start_task` | 立即执行或后台派单 |
| `codex_orchestrate_task` | 用 `paradigm` 选择规划方向、`debate`、`codex_execute` 或 `antigravity_execute` |
| `codex_task_status` / `codex_cancel_task` | 按 `job_id` 等待或取消。已结束的任务可在共用本机记录的两端查询 |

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

