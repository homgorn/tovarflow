"""Contract tests for the Wildberries L2 adapter against the local emulator.

Usage:
    python tools/contract_wildberries.py
"""

from __future__ import annotations

import json
import sys
import threading
import uuid
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mock_wildberries import Handler, PRICES, REQUESTS  # noqa: E402
from connectors.ru.wildberries.adapter import WildberriesAdapter  # noqa: E402
from connectors.kernel import AuthError, EntitlementError  # noqa: E402


def main() -> int:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    adapter = WildberriesAdapter(base_url=base,
                                 tokens={"marketplace": "token-marketplace",
                                         "content": "token-content",
                                         "statistics": "token-statistics"})
    results: list[dict] = []

    def check(name: str, condition: bool, detail: str) -> None:
        results.append({"check": name, "passed": bool(condition), "detail": detail})
        print(("PASS " if condition else "FAIL ") + name + " — " + detail)

    p = adapter.profile_summary()
    check("profile", p["id"] == "ru.wildberries" and p["capabilities"]["price_write"], json.dumps(p))
    check("health", "warehouseId" in str(adapter.health()), "GET /api/v3/warehouses")

    nm = int(uuid.uuid4().int % 900000) + 100000
    key = f"wb-contract-{nm}"
    first = adapter.update_price(str(nm), 789000, key)
    observed = adapter.verify_price(str(nm))
    check("price write + read-back", observed == 789000,
          f"wrote 789000 minor, read {observed}, task={first.get('taskId')}")

    before = PRICES.get(nm)
    requests_before = REQUESTS
    adapter.update_price(str(nm), 999999, key)
    check("idempotent replay", PRICES.get(nm) == before and REQUESTS == requests_before,
          f"price unchanged {PRICES.get(nm)}, requests {requests_before} -> {REQUESTS}")

    warning = adapter.quarantine_warning(100000, 900000)
    check("quarantine warning", bool(warning and "quarantine" in warning), warning or "none")

    no_scope = WildberriesAdapter(base_url=base, tokens={"content": "token-content"})
    before = REQUESTS
    try:
        no_scope.update_price(str(nm), 100000, f"no-scope-{nm}")
        check("missing token blocks HTTP", False, "no EntitlementError")
    except EntitlementError:
        check("missing token blocks HTTP", REQUESTS == before,
              f"EntitlementError before HTTP, requests {before} -> {REQUESTS}")

    stock = adapter.update_stock(str(nm), 25, 1, f"stock-{nm}")
    check("stock write", bool(stock.get("updated")), json.dumps(stock))

    bad = WildberriesAdapter(base_url=base, tokens={"marketplace": "bad-token"})
    try:
        bad.health()
        check("auth error", False, "401 did not map to AuthError")
    except AuthError:
        check("auth error", True, "401 mapped to AuthError")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "endpoint_evidence": "docs/research/marketplaces/ru/data.json (measured 2026-11-02)",
        "spec_dir": "H:/susa ai 500/wb china/wb-api-specs/ (13 official YAML files)",
        "results": results,
        "passed": sum(1 for r in results if r["passed"]),
        "total": len(results),
        "confidence": "measured on emulator, not on live seller account",
    }
    out = ROOT / "data" / "wildberries_contract_report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    server.shutdown()
    server.server_close()
    print(f"\n{report['passed']}/{report['total']} contract checks passed; report: {out.relative_to(ROOT)}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
