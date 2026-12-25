"""Local HTTP development server wrapping KadalTrade Lambda handler."""

from __future__ import annotations

import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Ensure backend/src is importable
SRC_DIR = str(Path(__file__).resolve().parent / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

os.environ.setdefault("DB_BACKEND", "memory")
os.environ.setdefault("AUTH_MODE", "local")

from db import get_store  # noqa: E402
from lambda_function import lambda_handler  # noqa: E402
from seed import seed_initial_data  # noqa: E402


class LocalLambdaHTTPHandler(BaseHTTPRequestHandler):
    def _dispatch(self, method: str) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8") if length > 0 else None
        qs = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}
        headers = {k: v for k, v in self.headers.items()}

        event = {
            "httpMethod": method,
            "path": parsed.path,
            "queryStringParameters": qs,
            "headers": headers,
            "body": body,
        }
        res = lambda_handler(event, None)
        status = int(res.get("statusCode", 200))
        res_headers = res.get("headers") or {}
        res_body = (res.get("body") or "").encode("utf-8")

        self.send_response(status)
        for hk, hv in res_headers.items():
            self.send_header(hk, hv)
        self.send_header("Content-Length", str(len(res_body)))
        self.end_headers()
        self.wfile.write(res_body)

    def do_OPTIONS(self) -> None:
        self._dispatch("OPTIONS")

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    seed_info = seed_initial_data(get_store())
    port = int(os.environ.get("PORT", "8000"))
    print(f"KadalTrade local API listening on http://127.0.0.1:{port} (seeded {len(seed_info['seeded_lots'])} lots)")
    ThreadingHTTPServer(("127.0.0.1", port), LocalLambdaHTTPHandler).serve_forever()


if __name__ == "__main__":
    main()
