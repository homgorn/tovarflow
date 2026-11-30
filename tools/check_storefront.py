"""Smoke test for the local AEO storefront prototype.

Usage:
    python tools/storefront.py --port 8897
    python tools/check_storefront.py --port 8897
"""

from __future__ import annotations

import argparse
import re
import urllib.request

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8896)
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    results = []

    def check(name: str, ok: bool, detail: str) -> None:
        results.append((name, bool(ok)))
        print(("PASS " if ok else "FAIL ") + name + " — " + detail)

    home = urllib.request.urlopen(base + "/", timeout=10).read().decode("utf-8")
    check("home lead", "Витрина показывает" in home and "<table>" in home, "categories table present")

    pid_match = re.search(r'/product/([0-9a-f]{24})', home)
    check("product link", bool(pid_match), pid_match.group(1) if pid_match else "none")
    if not pid_match:
        return 1
    pid = pid_match.group(1)

    product = urllib.request.urlopen(f"{base}/product/{pid}", timeout=10).read().decode("utf-8")
    (ROOT / "data" / "storefront_sample.html").write_text(product, encoding="utf-8")
    check("answer-first", 'class="lead"' in product and 'артикул' in product.lower(), "SKU in lead")
    check("spec table", "<table>" in product and "Характеристики" in product, "spec table")
    check("definition list", "<dl>" in product, "dl facts")
    check("json-ld", 'application/ld+json' in product and re.search(r'"@type"\s*:\s*"Product"', product) is not None,
          "Product schema")
    check("primary source", "карточка поставщика" in product, "source link")

    md = urllib.request.urlopen(f"{base}/product/{pid}.md", timeout=10).read().decode("utf-8")
    check("md twin", md.startswith("# ") and "артикул" in md.lower(), "markdown twin")

    llms = urllib.request.urlopen(base + "/llms.txt", timeout=10).read().decode("utf-8")
    check("llms.txt", "Answer-First" in llms and "/product/" in llms, "product links")

    sitemap = urllib.request.urlopen(base + "/sitemap.xml", timeout=10).read().decode("utf-8")
    check("sitemap", "<urlset" in sitemap and f"/product/{pid}" in sitemap, "xml with products")

    ok = sum(1 for _, v in results if v)
    print(f"\nstorefront: {ok}/{len(results)} checks passed")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
