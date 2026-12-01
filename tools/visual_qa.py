"""Visual and runtime QA for the storefront prototype with Playwright.

Usage:
    python tools/storefront.py --port 8898
    python tools/visual_qa.py --port 8898

Screenshots go to data/qa/. The tool checks console errors, above-the-fold lead, horizontal
overflow and primary AEO elements on desktop and mobile.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / "data" / "qa"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8896)
    args = parser.parse_args()
    QA.mkdir(parents=True, exist_ok=True)
    base = f"http://127.0.0.1:{args.port}"
    report: dict = {"base": base, "checks": [], "screenshots": []}

    def check(name: str, ok: bool, detail: str) -> None:
        report["checks"].append({"name": name, "passed": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + " — " + detail)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        errors: list[str] = []
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        page.goto(base + "/", wait_until="domcontentloaded")
        h1 = page.locator("h1").first
        lead = page.locator(".lead").first
        check("h1 visible", h1.is_visible(), h1.inner_text()[:80])
        box = lead.bounding_box()
        check("lead above fold", bool(box and box["y"] < 900), f"y={box['y'] if box else 'none'}")
        page.screenshot(path=str(QA / "storefront-home-desktop.png"), full_page=False)
        report["screenshots"].append("storefront-home-desktop.png")

        link = page.locator("a[href^='/product/']").first
        href = link.get_attribute("href") or ""
        check("product link", href.startswith("/product/"), href)

        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(base + "/", wait_until="domcontentloaded")
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        check("mobile no overflow", overflow <= 2, f"overflow={overflow}px")
        page.screenshot(path=str(QA / "storefront-home-mobile.png"), full_page=False)
        report["screenshots"].append("storefront-home-mobile.png")

        page.set_viewport_size({"width": 1280, "height": 900})
        page.goto(base + href, wait_until="domcontentloaded")
        check("product lead", page.locator(".lead").first.is_visible(),
              page.locator(".lead").first.inner_text()[:100])
        check("spec table", page.locator("table").count() >= 2, f"tables={page.locator('table').count()}")
        check("dl facts", page.locator("dl").count() == 1, f"dl={page.locator('dl').count()}")
        ld = page.locator("script[type='application/ld+json']").inner_text()
        check("json-ld Product", re.search(r'"@type"\s*:\s*"Product"', ld) is not None, ld[:80])
        page.screenshot(path=str(QA / "storefront-product-desktop.png"), full_page=False)
        report["screenshots"].append("storefront-product-desktop.png")

        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(base + href, wait_until="domcontentloaded")
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        check("product mobile no overflow", overflow <= 2, f"overflow={overflow}px")
        page.screenshot(path=str(QA / "storefront-product-mobile.png"), full_page=False)
        report["screenshots"].append("storefront-product-mobile.png")

        check("no console errors", not errors, "; ".join(errors[:3]) if errors else "none")
        browser.close()

    report["passed"] = sum(1 for c in report["checks"] if c["passed"])
    report["total"] = len(report["checks"])
    out = QA / "visual-report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nvisual QA: {report['passed']}/{report['total']}; report: {out.relative_to(ROOT)}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
