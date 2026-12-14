"""Declarative, extensible local settings & feature toggle store for CodexMCP."""

from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
import threading
from typing import Any

from codex_mcp.orchestration import WORKFLOW_PARADIGMS

WORKFLOW_EFFORT_ROLES = {
    "model_a": ("讨论 A", "Discussion A"),
    "model_b": ("讨论 B / 改动审查", "Discussion B / Change Review"),
    "execution": ("执行", "Execution"),
}


SETTING_DEFINITIONS: list[dict[str, Any]] = [
    {
        "key": "show_codex_quota",
        "type": "bool",
        "default": True,
        "group": "quota",
        "label_zh": "显示 Codex 官方额度（5h / 周额度）",
        "label_en": "Show Official Codex Quota (5h / Weekly)",
        "desc_zh": "在概览页顶部展示 OpenAI 官方订阅窗口剩余额度与重置倒计时。",
        "desc_en": "Show official 5-hour and weekly rate-limit gauges on the Overview tab.",
    },
    {
        "key": "show_deepseek_balance",
        "type": "bool",
        "default": True,
        "group": "quota",
        "label_zh": "显示 DeepSeek 官方账户余额",
        "label_en": "Show DeepSeek Official Balance",
        "desc_zh": "通过公开 GET /user/balance 接口在额度区并排展示已启用 DeepSeek 账号余额。",
        "desc_en": "Fetch and display account balance via GET /user/balance alongside Codex quota.",
    },
    {
        "key": "fresh_quota_on_open",
        "type": "bool",
        "default": True,
        "group": "quota",
        "label_zh": "打开面板时实时刷新额度（跳过旧缓存）",
        "label_en": "Always Fetch Live Quota on Open",
        "desc_zh": "每次打开监控大盘时强制请求最新额度，避免先显示历史缓存数字。",
        "desc_en": "Force a live quota refresh whenever opening the dashboard instead of showing cached values.",
    },
    {
        "key": "ephemeral_threads",
        "type": "bool",
        "default": True,
        "group": "session",
        "label_zh": "MCP 默认使用临时会话（Ephemeral）",
        "label_en": "Use Ephemeral MCP Threads by Default",
        "desc_zh": "避免自动任务写入 Codex 桌面端「最近」会话历史，保持侧栏干净（环境变量 CODEX_PERSIST_THREADS 可覆盖）。",
        "desc_en": "Keep MCP calls out of Codex Desktop's Recent history list (CODEX_PERSIST_THREADS overrides).",
    },
    {
        "key": "allow_external_workspace_write",
        "type": "bool",
        "default": True,
        "group": "providers",
        "label_zh": "允许反重力和第三方 API 模型修改工作区代码",
        "label_en": "Allow Antigravity and third-party models to edit the workspace",
        "desc_zh": "关闭后反重力和第三方模型只能接收只读任务。",
        "desc_en": "When disabled, Antigravity and third-party models can only take read-only tasks.",
    },
    {
        "key": "allow_external_run_command",
        "type": "bool",
        "default": True,
        "group": "providers",
        "label_zh": "允许反重力和第三方 API 模型执行终端命令",
        "label_en": "Allow Antigravity and third-party models to run commands",
        "desc_zh": "关闭后仍可单独授权文件编辑。由反重力执行的编排需要开启此项才能烟测。",
        "desc_en": "File editing has a separate switch. Antigravity needs commands for workflow smoke tests.",
    },
    {
        "key": "default_ask_model",
        "type": "string",
        "default": "",
        "group": "model",
        "label_zh": "问答默认模型（codex_ask）",
        "label_en": "Default Ask Model (codex_ask)",
        "desc_zh": "只读问答、架构评审与代码检索默认模型；留空跟随 ~/.codex/config.toml 或 CLI 默认。",
        "desc_en": "Default model for codex_ask calls; empty follows ~/.codex/config.toml or CLI default.",
    },
    {
        "key": "default_ask_reasoning_effort",
        "type": "enum",
        "default": "",
        "options": ["", "low", "medium", "high", "xhigh", "max", "ultra"],
        "group": "model",
        "label_zh": "问答默认推理等级",
        "label_en": "Default Ask Reasoning Effort",
        "desc_zh": "官方 Codex 问答推理强度；留空跟随模型默认。",
        "desc_en": "Reasoning effort for Official Codex ask calls; empty follows model default.",
    },
    {
        "key": "default_task_model",
        "type": "string",
        "default": "",
        "group": "model",
        "label_zh": "编码任务默认模型（codex_run_task）",
        "label_en": "Default Task Model (codex_run_task)",
        "desc_zh": "修改代码、重构与测试任务默认模型；留空跟随 ~/.codex/config.toml 或 CLI 默认。",
        "desc_en": "Default model for codex_run_task / codex_start_task; empty follows ~/.codex/config.toml or CLI default.",
    },
    {
        "key": "workflow_paradigm",
        "type": "enum",
        "default": "debate",
        "options": list(WORKFLOW_PARADIGMS),
        "group": "model",
        "label_zh": "默认工作范式",
        "label_en": "Default Workflow",
        "desc_zh": "可选双模型讨论、一方规划后交给另一方执行，或直接交给对方执行。",
        "desc_en": "Discuss with two models, plan in either direction, or delegate directly to the other agent.",
    },
    {
        "key": "workflow_discussion_rounds",
        "type": "enum",
        "default": "2",
        "options": ["1", "2", "3", "4", "5"],
        "group": "model",
        "label_zh": "模型讨论轮数",
        "label_en": "Discussion Rounds",
        "desc_zh": "默认两轮，每轮由讨论模型 A、B 各输出一次。",
        "desc_en": "Each round includes one response from discussion models A and B. Defaults to two rounds.",
    },
    {
        "key": "workflow_model_a",
        "type": "string",
        "default": "antigravity/gemini-4-neon-high",
        "group": "model",
        "label_zh": "讨论模型 A",
        "label_en": "Discussion Model A",
        "desc_zh": "留空时优先使用 Codex 默认模型。",
        "desc_en": "Empty prefers the Codex default model.",
    },
    {
        "key": "workflow_model_b",
        "type": "string",
        "default": "gpt-6.2-sol",
        "group": "model",
        "label_zh": "讨论模型 B",
        "label_en": "Discussion Model B",
        "desc_zh": "留空时自动使用可用模型。可以与模型 A 相同。",
        "desc_en": "Empty selects an available model. It may match model A.",
    },
    {
        "key": "workflow_execution_model",
        "type": "string",
        "default": "gpt-6.2-sol",
        "group": "model",
        "label_zh": "执行模型",
        "label_en": "Execution Model",
        "desc_zh": "留空时优先使用 gpt-6.2-sol（若可用）或 Codex 默认模型。",
        "desc_en": "Empty prefers gpt-6.2-sol when available, or the Codex default model.",
    },
    *[
        {
            "key": f"workflow_{role}_reasoning_effort",
            "type": "enum",
            "default": "medium" if role in {"model_b", "execution"} else "",
            "options": ["", "low", "medium", "high", "xhigh", "max", "ultra"],
            "group": "model",
            "label_zh": f"{label_zh}推理等级",
            "label_en": f"{label_en} Reasoning Effort",
            "desc_zh": "留空时使用默认推理等级。",
            "desc_en": "Empty uses the default reasoning effort.",
        }
        for role, (label_zh, label_en) in WORKFLOW_EFFORT_ROLES.items()
    ],
    {
        "key": "default_task_reasoning_effort",
        "type": "enum",
        "default": "",
        "options": ["", "low", "medium", "high", "xhigh", "max", "ultra"],
        "group": "model",
        "label_zh": "编码任务默认推理等级",
        "label_en": "Default Task Reasoning Effort",
        "desc_zh": "官方 Codex 编码推理强度；留空跟随模型默认。",
        "desc_en": "Reasoning effort for Official Codex coding tasks; empty follows model default.",
    },
    {
        "key": "model_override_mode",
        "type": "enum",
        "default": "fallback",
        "options": ["fallback", "force"],
        "group": "model",
        "label_zh": "UI 模型生效策略",
        "label_en": "UI Model Override Policy",
        "desc_zh": "fallback：未传 model 时使用 UI 默认；force：新会话强制锁定使用 UI 选定模型（覆盖主 Agent 传参）。",
        "desc_en": "fallback: apply when caller omits model; force: enforce UI-selected model on new sessions.",
    },
]

_KNOWN_DEFS: dict[str, dict[str, Any]] = {item["key"]: item for item in SETTING_DEFINITIONS}


@contextmanager
def _lock_config_file(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        yield


def _write_json_atomically(path: Path, payload: Any, *, indent: int | None = 2, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as file:
        tmp = Path(file.name)
        try:
            if mode is not None and os.name != "nt":
                os.chmod(tmp, mode)
            json.dump(payload, file, ensure_ascii=False, indent=indent)
            file.write("\n")
            file.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


class SettingsStore:
    """Thread-safe JSON store for local preferences and feature toggles."""

    def __init__(self, path: Path | None = None) -> None:
        env_path = os.environ.get("CODEX_SETTINGS_FILE", "").strip()
        self.path = (path or (
            Path(env_path) if env_path else (Path.home() / ".gemini" / "config" / "codex-mcp-settings.json")
        )).expanduser()
        self._lock = threading.Lock()
        self._stamp: tuple[int, int, int] | None = None
        self._values: dict[str, bool | str] = {d["key"]: d["default"] for d in SETTING_DEFINITIONS}
        self._load_locked()

    @staticmethod
    def _validate(key: str, value: Any, *, allow_clear: bool = False) -> bool | str:
        spec = _KNOWN_DEFS[key]
        if spec["type"] == "bool":
            if isinstance(value, bool):
                return value
            raise ValueError(f"Setting '{key}' must be a boolean.")
        if allow_clear and value is None:
            value = ""
        if spec["type"] == "string":
            if isinstance(value, str) and "\r" not in value and "\n" not in value and len(value.strip()) <= 200:
                return value.strip()
            raise ValueError(f"Setting '{key}' must be a single-line string of at most 200 characters.")
        if isinstance(value, str) and value.strip() in spec["options"]:
            return value.strip()
        raise ValueError(f"Setting '{key}' must be one of {spec['options']!r}.")

    def _load_locked(self) -> None:
        try:
            stat = self.path.stat()
            stamp = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
        except FileNotFoundError:
            stamp = None
        if stamp == self._stamp:
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8")) if stamp else {}
        except (OSError, ValueError):
            return
        vals = raw.get("values") if isinstance(raw, dict) and isinstance(raw.get("values"), dict) else raw
        if not isinstance(vals, dict):
            return
        self._values = {d["key"]: d["default"] for d in SETTING_DEFINITIONS}
        for key in _KNOWN_DEFS.keys() & vals.keys():
            try:
                self._values[key] = self._validate(key, vals[key])
            except ValueError:
                continue
        self._stamp = stamp

    def get_bool(self, key: str, default: bool = False) -> bool:
        with self._lock:
            self._load_locked()
            val = self._values.get(key)
        return bool(val) if isinstance(val, bool) else default

    def get_str(self, key: str, default: str = "") -> str:
        with self._lock:
            self._load_locked()
            val = self._values.get(key)
        return val if isinstance(val, str) else default

    def get_all(self) -> dict[str, Any]:
        with self._lock:
            self._load_locked()
            return {
                "config_path": str(self.path),
                "values": dict(self._values),
                "definitions": [dict(d) for d in SETTING_DEFINITIONS],
            }

    def update(self, updates: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(updates, dict):
            raise ValueError("Parameter 'values' must be an object.")
        with self._lock, _lock_config_file(self.path):
            self._load_locked()
            values = dict(self._values)
            for key, val in updates.items():
                if key not in _KNOWN_DEFS:
                    raise ValueError(f"Unknown setting key: {key}")
                values[key] = self._validate(key, val, allow_clear=True)
            _write_json_atomically(self.path, {"version": 1, "values": values})
            self._values = values
            return {
                "config_path": str(self.path),
                "values": dict(self._values),
                "definitions": [dict(d) for d in SETTING_DEFINITIONS],
            }
