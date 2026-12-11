"""Zero-dependency HTTP server for the devbox-kit offline web workbench."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import tools

STATIC_HTML = Path(__file__).resolve().parent / "static" / "index.html"


def create_server(host: str = "127.0.0.1", port: int = 8090) -> ThreadingHTTPServer:
    class DevBoxHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                html = STATIC_HTML.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return
            if self.path == "/api/health":
                self._send_json({"status": "ok", "service": "devbox-kit"})
                return
            self._send_json({"error": "Not found"}, status=404)

        def do_POST(self) -> None:
            if self.path != "/api/tool":
                self._send_json({"error": "Not found"}, status=404)
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return

            tool_name = body.get("tool", "")
            if tool_name == "json":
                res = tools.format_json(
                    body.get("input", ""),
                    sort_keys=bool(body.get("sort_keys")),
                    minify=bool(body.get("minify")),
                )
            elif tool_name == "regex":
                res = tools.test_regex(
                    body.get("pattern", ""),
                    body.get("text", ""),
                    body.get("flags", ""),
                )
            elif tool_name == "jwt":
                res = tools.decode_jwt(body.get("token", ""))
            elif tool_name == "cron":
                res = tools.cron_next_runs(body.get("expression", ""), count=int(body.get("count", 5)))
            elif tool_name == "encode":
                res = tools.encode_decode(body.get("mode", "b64-encode"), body.get("input", ""))
            elif tool_name == "hash":
                res = tools.compute_hashes(body.get("input", ""))
            elif tool_name == "uuid":
                res = tools.generate_ids(count=int(body.get("count", 3)))
            elif tool_name == "diff":
                res = tools.unified_diff(body.get("left", ""), body.get("right", ""))
            else:
                self._send_json({"error": f"Unknown tool: {tool_name}"}, status=400)
                return
            self._send_json(res)

    return ThreadingHTTPServer((host, port), DevBoxHandler)
