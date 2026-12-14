"""Once-per-local-day updates for the installed Codex and Antigravity CLIs."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, Callable

from codex_mcp.discovery import find_codex_exe
from codex_mcp.settings import _lock_config_file, _write_json_atomically


_MAX_OUTPUT_CHARS = 1200
_CLI_COMMANDS = {"codex": ["update"], "agy": ["update"]}


class CLIUpdater:
    """Update each CLI at most once per local calendar day and retain its result."""

    def __init__(
        self,
        state_path: Path | None = None,
        *,
        run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
        which: Callable[[str], str | None] = shutil.which,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        env_path = os.environ.get("CODEX_CLI_UPDATE_STATE_FILE", "").strip()
        self.state_path = (state_path or (
            Path(env_path) if env_path else Path.home() / ".gemini" / "config" / "codex-mcp-cli-updates.json"
        )).expanduser()
        self._run = run
        self._which = which
        self._now = now or (lambda: datetime.now().astimezone())

    def _read_state(self) -> dict[str, Any]:
        try:
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def _save_state(self, state: dict[str, Any]) -> None:
        _write_json_atomically(self.state_path, state)

    def _find(self, name: str) -> str | None:
        if name == "codex":
            try:
                return find_codex_exe()
            except FileNotFoundError:
                pass
        found = self._which(name)
        if found:
            return found
        if name == "agy":
            candidate = Path.home() / ".local" / "bin" / "agy"
            return str(candidate) if candidate.is_file() else None
        return None

    def _run_command(self, executable: str, args: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
        return self._run(
            [executable, *args], stdin=subprocess.DEVNULL, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False,
        )

    @staticmethod
    def _output(proc: subprocess.CompletedProcess[str]) -> str:
        return "\n".join(part.strip() for part in (proc.stdout or "", proc.stderr or "") if part.strip())[:_MAX_OUTPUT_CHARS]

    def _version(self, executable: str) -> str:
        try:
            proc = self._run_command(executable, ["--version"], 15)
        except (OSError, subprocess.SubprocessError):
            return ""
        output = self._output(proc)
        return output.splitlines()[0][:160] if proc.returncode == 0 and output else ""

    def _update_one(self, name: str, today: str) -> dict[str, Any]:
        with _lock_config_file(self.state_path):
            state = self._read_state()
            previous = state.get(name) if isinstance(state.get(name), dict) else {}
            if previous.get("date") == today:
                return {
                    "name": name,
                    "status": "skipped_today",
                    "version": previous.get("version") or "",
                    "detail": previous.get("detail") or "An update attempt already ran today.",
                }
            state[name] = {"date": today, "status": "running", "detail": ""}
            self._save_state(state)

        executable = self._find(name)
        if not executable:
            result = {"name": name, "status": "failed", "version": "", "detail": f"{name} executable was not found."}
        else:
            before = self._version(executable)
            try:
                proc = self._run_command(executable, _CLI_COMMANDS[name], 120)
                output = self._output(proc)
                after = self._version(executable)
                if proc.returncode != 0:
                    result = {"name": name, "status": "failed", "version": after or before,
                              "detail": output or f"{name} update exited with code {proc.returncode}."}
                else:
                    result = {"name": name, "status": "updated" if after and before and after != before else "up_to_date",
                              "version": after or before, "detail": output or "Update command completed."}
            except (OSError, subprocess.SubprocessError) as exc:
                result = {"name": name, "status": "failed", "version": before, "detail": str(exc)[:_MAX_OUTPUT_CHARS]}

        with _lock_config_file(self.state_path):
            state = self._read_state()
            state[name] = {"date": today, **result}
            self._save_state(state)
        return result

    def update(self) -> dict[str, Any]:
        today = self._now().astimezone().date().isoformat()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda name: self._update_one(name, today), _CLI_COMMANDS))
        return {
            "local_date": today,
            "clis": {result["name"]: result for result in results},
        }


def update_clis() -> dict[str, Any]:
    """Entry point used by the MCP server refresh action."""
    return CLIUpdater().update()
