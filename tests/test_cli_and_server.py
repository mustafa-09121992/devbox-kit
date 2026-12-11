"""Unit tests for devbox_kit CLI and HTTP server."""

from __future__ import annotations

import io
import json
import threading
import unittest
import urllib.request
from contextlib import redirect_stdout

from devbox_kit import cli
from devbox_kit.server import create_server


class TestCLIAndServer(unittest.TestCase):
    def test_cli_json_and_hash(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli.main(["json", '{"b":1,"a":2}', "--sort-keys", "--minify"])
        self.assertEqual(rc, 0)
        self.assertEqual(buf.getvalue().strip(), '{"a":2,"b":1}')

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = cli.main(["hash", "sha256", "hello"])
        self.assertEqual(rc2, 0)
        self.assertEqual(
            buf2.getvalue().strip(),
            "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
        )

    def test_server_endpoints(self):
        server = create_server(host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
                html = resp.read().decode("utf-8")
                self.assertEqual(resp.status, 200)
                self.assertIn("devbox-kit", html)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health") as resp:
                health = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(health["status"], "ok")

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/tool",
                data=json.dumps({"tool": "cron", "expression": "0 9 * * 1-5", "count": 2}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data["valid"])
                self.assertEqual(len(data["next_runs"]), 2)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
