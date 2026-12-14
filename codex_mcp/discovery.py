"""Cross-platform OpenAI Codex binary discovery and local defaults reader."""

from __future__ import annotations

from functools import lru_cache
import glob
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib
from typing import Any


_WINDOWS_APPX_RE = re.compile(
    r"([A-Za-z]:[\\/]+Program Files[\\/]+WindowsApps[\\/]+OpenAI\.Codex_[^\\/\"']+)",
    re.IGNORECASE,
)
_VERSION_RE = re.compile(r"(\d+(?:\.\d+)+)")


def _parse_version_tuple(text: str) -> tuple[int, ...]:
    match = _VERSION_RE.search(text)
    if not match:
        return (0,)
    return tuple(int(part) for part in match.group(1).split("."))


def _query_appx_install_location() -> str | None:
    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "(Get-AppxPackage OpenAI.Codex).InstallLocation",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    location = proc.stdout.strip()
    return location or None


def _extract_windowsapps_root_from_config(config_path: Path) -> str | None:
    if not config_path.is_file():
        return None
    try:
        raw = config_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    match = _WINDOWS_APPX_RE.search(raw)
    if not match:
        return None
    return os.path.normpath(match.group(1))


def find_codex_exe(
    explicit_path: str | None = None,
    *,
    config_path: Path | None = None,
    appx_location_fn: Any = _query_appx_install_location,
) -> str:
    """Resolve the best available local official OpenAI Codex binary."""
    candidates: list[str] = []

    if explicit_path:
        candidates.append(explicit_path)

    env_bin = os.environ.get("CODEX_BIN", "").strip()
    if env_bin:
        candidates.append(env_bin)

    if sys.platform == "win32":
        cfg_file = config_path or (Path.home() / ".codex" / "config.toml")
        cfg_root = _extract_windowsapps_root_from_config(cfg_file)
        if cfg_root:
            candidates.append(str(Path(cfg_root) / "app" / "resources" / "codex.exe"))

        appx_root = appx_location_fn()
        if appx_root:
            candidates.append(str(Path(appx_root) / "app" / "resources" / "codex.exe"))

        glob_hits = glob.glob(r"C:\Program Files\WindowsApps\OpenAI.Codex_*\app\resources\codex.exe")
        candidates.extend(sorted(glob_hits, key=_parse_version_tuple, reverse=True))
        candidates.append(str(Path.home() / ".codex" / ".sandbox-bin" / "codex.exe"))

    which_bin = shutil.which("codex")
    if which_bin:
        candidates.append(which_bin)
    if sys.platform == "darwin":
        candidates.extend((
            "/Applications/Codex.app/Contents/Resources/codex",
            "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex",
            "/opt/homebrew/bin/codex",
            "/usr/local/bin/codex",
        ))
    elif sys.platform.startswith("linux"):
        candidates.extend((str(Path.home() / ".local" / "bin" / "codex"), "/usr/local/bin/codex"))

    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.normpath(candidate)

    raise FileNotFoundError(
        "Unable to locate Codex. Set CODEX_BIN or install OpenAI Codex."
    )


def bridge_disable_args() -> list[str]:
    """Prevent the delegated app-server from calling its own MCP bridge."""
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    try:
        servers = tomllib.loads((home / "config.toml").read_text(encoding="utf-8")).get("mcp_servers", {})
    except (OSError, ValueError):
        return []
    args = []
    for name, server in servers.items():
        if not isinstance(server, dict) or not re.fullmatch(r"[\w-]+", name):
            continue
        if name in {"antigravity_bridge", "codex-orchestrator_bridge"} or any(
            Path(arg).name in {"run_server.py", "start-mcp.sh"} and (Path(arg).parent / "codex_mcp").is_dir()
            for arg in server.get("args", []) if isinstance(arg, str)
        ):
            args.extend(["-c", f"mcp_servers.{name}.enabled=false"])
    return args


def read_codex_defaults(codex_home: Path | None = None) -> dict[str, Any]:
    """Read default model, reasoning effort, and cached model metadata from ~/.codex."""
    base = codex_home or (Path.home() / ".codex")
    config_path = base / "config.toml"
    cache_path = base / "models_cache.json"

    def stamp(path: Path):
        try:
            info = path.stat()
            return info.st_ino, info.st_mtime_ns, info.st_size
        except OSError:
            return None

    data = _read_defaults(config_path, cache_path, stamp(config_path), stamp(cache_path))
    return {**data, "cached_models": {
        name: {**model, "supported_reasoning_levels": model["supported_reasoning_levels"].copy()}
        for name, model in data["cached_models"].items()
    }}


@lru_cache(maxsize=4)
def _read_defaults(config_path: Path, cache_path: Path, config_stamp, cache_stamp) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "default_model": None,
        "default_reasoning_effort": None,
        "service_tier": None,
        "cached_models": {},
    }

    if config_stamp:
        try:
            parsed = tomllib.loads(config_path.read_text(encoding="utf-8"))
            defaults["default_model"] = parsed.get("model")
            defaults["default_reasoning_effort"] = parsed.get("model_reasoning_effort")
            defaults["service_tier"] = parsed.get("service_tier")
        except (OSError, tomllib.TOMLDecodeError):
            pass

    if cache_stamp:
        try:
            cache_data = json.loads(cache_path.read_text(encoding="utf-8"))
            for item in cache_data.get("models", []):
                slug = item.get("slug")
                if not slug:
                    continue
                defaults["cached_models"][slug] = {
                    "slug": slug,
                    "display_name": item.get("display_name") or slug,
                    "description": item.get("description") or "",
                    "default_reasoning_level": item.get("default_reasoning_level"),
                    "supported_reasoning_levels": [
                        lvl.get("effort")
                        for lvl in (item.get("supported_reasoning_levels") or [])
                        if lvl.get("effort")
                    ],
                    "visibility": item.get("visibility", "list"),
                    "priority": item.get("priority", 999),
                }
        except (OSError, ValueError):
            pass

    return defaults
