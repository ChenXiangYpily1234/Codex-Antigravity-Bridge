# 模型调度台

在反重力左侧 **Plugins → 模型调度台** 打开概览，可配置四种编排范式。

1. **双模型讨论（默认）**：模型 A、B 提出方案并默认讨论两轮；执行模型修改代码；模型 B 只读审查；审查通过后执行模型单独烟测。审查或烟测失败时最多返工四次。
2. **反重力规划 → Codex 执行**：反重力模型只读查看项目并提出计划；Codex 执行模型修改代码并烟测，失败时最多重试四次。
3. **Codex 规划 → 反重力执行** 由 Codex 只读制定计划，反重力 CLI 修改代码并另开一轮烟测。两种规划流程共用同一对模型，最多执行四次。
4. **Codex 直接执行** 跳过规划和讨论，直接交给官方 Codex 执行模型，随后单独烟测。

切换到「Codex 指挥」时，两种规划模式的顺序对调，第 4 项为「反重力直接执行」(`antigravity_execute`)，由反重力 CLI 完成修改和烟测。切换面板不会改变已保存的执行方。

直接派单时，在 `codex_run_task` 或 `codex_start_task` 指定 `target="codex"` 或 `target="antigravity"`。在发起端用 `codex_task_status` 等待或用 `codex_cancel_task` 取消。共用本机任务记录的两端都能按编号查询已结束任务。只读咨询用 `codex_ask`。反重力执行需要本机已登录的 `agy`，并受系统页的工作区写入和命令开关控制。

默认讨论 A / 反重力规划模型为 `antigravity/gemini-4-neon-high`；讨论 B 与执行模型为 `gpt-6.2-sol`、`medium` 推理等级。讨论和规划阶段只读；执行模型可读写工作区并调用命令工具。没有监督模型阶段。

面板只保留工作流角色配置，已移除监督模型和重复的问答 / 编码默认路由卡。点击范式旁的说明卡片可查看对应步骤。

点击面板顶部「刷新」时会检查并更新 Codex CLI 与 `agy` CLI。每个 CLI 单独按本机日期限频，每天最多尝试一次；自动刷新数据不会触发 CLI 更新。

安装 Python 3.11 或更新版本，并先登录本机 Codex CLI。macOS 和 Linux 使用随插件打包的 `sh` 启动器。执行 `agy plugin install /path/to/codex-orchestrator` 安装插件。

MCP 服务和浏览器监控也可分别通过 `python3 run_server.py` 和 `python3 monitor_web.py` 启动。本机浏览器面板默认监听 `127.0.0.1:8765`。
