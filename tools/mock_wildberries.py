"""Local emulator of the Wildberries endpoints used by the L2 adapter.

Usage:
    python tools/mock_wildberries.py --port 8893
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PRICES: dict[int, float] = {}
STOCKS: dict[tuple[int, int], int] = {}
IDEMPOTENCY: dict[str, dict] = {}
REQUESTS = 0


class Handler(BaseHTTPRequestHandler):
    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _auth(self) -> bool:
        return self.headers.get("Authorization") == "Bearer token-marketplace"

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

    def _handle(self, method: str) -> None:
        global REQUESTS
        REQUESTS += 1
        if not self._auth():
            return self._json(401, {"error": {"code": "unauthorized", "message": "bad token"}})
        path = self.path.split("?")[0]

        if method == "GET" and path == "/api/v3/warehouses":
            return self._json(200, [{"warehouseId": 1, "name": "Москва"}])

        if method == "POST" and path == "/api/v2/upload/task":
            idem = self.headers.get("X-Idempotency-Key", "")
            if idem and idem in IDEMPOTENCY:
                return self._json(200, IDEMPOTENCY[idem])
            item = ((self._body().get("data") or [{}])[0])
            nm = int(item.get("nmID", 0))
            PRICES[nm] = float(item.get("price", 0))
            result = {"taskId": f"task-{nm}", "accepted": 1}
            if idem:
                IDEMPOTENCY[idem] = result
            return self._json(200, result)

        if method == "GET" and path.startswith("/api/v2/prices/"):
            nm = int(path.rsplit("/", 1)[-1])
            return self._json(200, {"nmID": nm, "price": f"{PRICES.get(nm, 0):.2f}"})

        if method == "POST" and path.startswith("/api/v3/stocks/"):
            warehouse = int(path.rsplit("/", 1)[-1])
            for item in self._body().get("stocks") or []:
                STOCKS[(int(item.get("nmID", 0)), warehouse)] = int(item.get("amount", 0))
            return self._json(200, {"updated": True})

        return self._json(404, {"error": {"code": "not_found", "message": path}})

    def do_GET(self) -> None:  # noqa: N802
        self._handle("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._handle("POST")

    def log_message(self, fmt, *args) -> None:
        pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8893)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Mock Wildberries on http://127.0.0.1:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
