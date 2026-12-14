"""Serve the existing Codex Monitor on loopback without an MCP app host."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sys
import threading
import tomllib

from codex_mcp import CodexAppServerClient
from codex_mcp.settings import SettingsStore
from run_server import DASHBOARD_URI, _read_ui_resource, handle_message


MONITOR_TOOLS = {
    "codex_app_models", "codex_app_settings", "codex_app_providers",
    "codex_app_health", "codex_app_quota", "codex_get_telemetry", "codex_clear_telemetry",
}


def _monitor_settings_paths(home: Path) -> dict[str, Path]:
    codex_dir = home / ".codex"
    gemini_dir = home / ".gemini" / "config"
    paths = {
        "/": codex_dir / "antigravity-bridge-settings.json",
        "/antigravity": gemini_dir / "codex-mcp-settings.json",
    }
    sources = (
        ("/", codex_dir / "config.toml", tomllib.loads, "mcp_servers", ("antigravity_bridge", "codex-orchestrator_bridge")),
        ("/antigravity", gemini_dir / "mcp_config.json", json.loads, "mcpServers", ("codex",)),
    )
    for route, file, load, servers_key, server_keys in sources:
        try:
            config = load(file.read_text(encoding="utf-8"))
            servers = config.get(servers_key) if isinstance(config, dict) else None
            if not isinstance(servers, dict):
                continue
            for server_key in server_keys:
                entry = servers.get(server_key)
                env = entry.get("env") if isinstance(entry, dict) else None
                val = env.get("CODEX_SETTINGS_FILE") if isinstance(env, dict) else None
                if isinstance(val, str) and val.strip():
                    paths[route] = Path(val.strip()).expanduser()
                    break
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            print(f"Could not read {file}; using the default settings path for {route}.", file=sys.stderr)
    return paths


def _invoke_monitor_call(client: CodexAppServerClient, call: dict) -> dict:
    try:
        return handle_message(client, {"method": "tools/call", "params": call})
    except (LookupError, ValueError, RuntimeError, OSError) as exc:
        return {"isError": True, "content": [{"type": "text", "text": str(exc)}]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    route_paths = _monitor_settings_paths(Path.home())
    clients: dict[str, CodexAppServerClient] = {}
    clients_lock = threading.Lock()

    def get_client(route: str) -> CodexAppServerClient:
        with clients_lock:
            existing = clients.get(route)
            if existing is not None:
                return existing
            target_path = route_paths[route]
            for other_route, other_client in clients.items():
                if route_paths[other_route] == target_path:
                    clients[route] = other_client
                    return other_client
            client = CodexAppServerClient()
            client.settings = SettingsStore(target_path)
            clients[route] = client
            return client

    token = secrets.token_urlsafe(32)
    html = _read_ui_resource(DASHBOARD_URI)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, data: bytes, content_type: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                             "style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if self.headers.get("Host") != host:
                self.send_error(403)
                return
            if self.path not in route_paths:
                self.send_error(404)
                return
            page = html.replace("<head>", f'<head><meta name="monitor-token" content="{token}">', 1)
            self.reply(page.encode(), "text/html; charset=utf-8")

        def do_POST(self) -> None:
            if (self.headers.get("Host") != host
                    or self.headers.get("Origin") != f"http://{host}"
                    or not secrets.compare_digest(self.headers.get("X-Monitor-Token", ""), token)):
                self.send_error(403)
                return
            if self.path not in route_paths:
                self.send_error(404)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    raise ValueError
                call = json.loads(self.rfile.read(size))
                if not isinstance(call, dict) or not isinstance(call.get("name"), str):
                    raise ValueError
                if "arguments" in call and not isinstance(call["arguments"], dict):
                    raise ValueError
            except (ValueError, UnicodeError):
                self.send_error(400)
                return
            if call["name"] not in MONITOR_TOOLS:
                self.send_error(403)
                return
            result = _invoke_monitor_call(get_client(self.path), call)
            self.reply(json.dumps(result, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        host = f"127.0.0.1:{server.server_port}"
        print(f"Codex Monitor: http://{host}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            seen_ids: set[int] = set()
            for client in clients.values():
                if id(client) not in seen_ids:
                    seen_ids.add(id(client))
                    client.shutdown()


if __name__ == "__main__":
    main()
