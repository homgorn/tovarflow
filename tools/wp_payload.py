"""Prepare WooCommerce MCP ability payloads from the canonical catalogue.

The live WordPress abilities `woocommerce/product-create` and `product-update` are NOT idempotent
(meta.idempotent=false), so this tool always emits a draft payload and a pre-flight SKU lookup
request. Nothing is published here: live execution requires an explicit operator confirmation.

Usage:
    python tools/wp_payload.py --domain npopt.ru --limit 5
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "catalog.sqlite"
OUT = ROOT / "data" / "wp_payloads.json"
PRICE_RE = re.compile(r"^-?(?:\d+(?:\.\d+)?|\.\d+)?$")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", default="npopt.ru")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT p.title,p.url,p.description,p.short_description,p.external_article,"
        "o.quantity,o.publish,pd.price_minor "
        "FROM product p JOIN variant v ON v.product_id=p.id "
        "JOIN offer o ON o.variant_id=v.id "
        "JOIN price_decision pd ON pd.offer_id=o.id "
        "WHERE p.domain=? AND pd.can_publish=1 LIMIT ?",
        (args.domain, args.limit),
    ).fetchall()
    conn.close()

    payloads, errors = [], []
    for title, url, description, short, sku, quantity, publish, price in rows:
        price_text = f"{price / 100:.2f}"
        if not PRICE_RE.match(price_text):
            errors.append({"sku": sku, "error": "price does not match ability pattern"})
            continue
        stock_status = "instock" if publish is True and (quantity or 0) > 0 else "outofstock"
        payload = {
            "product_type_alias": "physical",
            "name": title or "",
            "sku": sku or "",
            "regular_price": price_text,
            "description": description or "",
            "short_description": short or "",
            "status": "draft",
            "manage_stock": True,
            "stock_quantity": quantity or 0,
            "stock_status": stock_status,
        }
        if not payload["name"] or not payload["sku"]:
            errors.append({"sku": sku, "error": "missing name or sku"})
            continue
        payloads.append({
            "sku": payload["sku"],
            "preflight_ability": "woocommerce/products-query",
            "preflight_parameters": {"sku": payload["sku"], "per_page": 5},
            "ability": "woocommerce/product-create",
            "parameters": payload,
            "source_url": url,
            "evidence": {
                "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "price_source": "price_decision / margin.v1",
                "confidence": "measured",
            },
        })

    result = {
        "domain": args.domain,
        "count": len(payloads),
        "errors": errors,
        "live_write_performed": False,
        "note": "Ability meta says create/update are not idempotent. Always run the SKU preflight first and require operator approval before publish.",
        "payloads": payloads,
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"count": len(payloads), "errors": errors,
                      "first": payloads[0]["parameters"] if payloads else None},
                     ensure_ascii=False, indent=2))
    return 0 if payloads else 1


if __name__ == "__main__":
    raise SystemExit(main())
