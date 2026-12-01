"""Local AEO storefront prototype built from the canonical catalogue.

Server-rendered HTML, no JavaScript for primary content. Mirrors the product model of spec 003 and
the Answer-First rules of docs/architecture/04-answer-first-aeo.md. The production storefront is
Medusa v2 + Next.js (ADR-0006); this prototype is the contract test bed.

Usage:
    python tools/storefront.py --port 8896
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "catalog.sqlite"
SITE = "https://tovarflow.ru"

STYLE = """
:root{color-scheme:light;--bg:#f7f5f1;--card:#fffdf9;--ink:#16202b;--muted:#66707d;--line:#e4dfd5;--accent:#b06b2d;--accent2:#123247;--ok:#2d6a4f}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 "Segoe UI",system-ui,sans-serif}
.wrap{max-width:1040px;margin:0 auto;padding:0 18px 64px}
header.site{border-bottom:1px solid var(--line);background:linear-gradient(100deg,#123247,#1c4a63);padding:14px 0;margin-bottom:26px}
header.site .wrap{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.brand{font-weight:800;letter-spacing:-.03em;font-size:19px;color:#fff}.brand small{display:block;font-weight:500;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#a9c4d4}
header.site nav a{color:#d7e7f0;text-decoration:none;margin-left:16px;font-size:14px}
h1{font-size:32px;line-height:1.18;margin:0 0 14px;letter-spacing:-.035em;color:var(--accent2)}
h2{font-size:21px;margin:32px 0 12px;letter-spacing:-.02em}
.lead{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:12px;padding:18px 20px;font-size:17px;box-shadow:0 3px 14px rgba(18,50,71,.05)}
.hero{background:linear-gradient(120deg,#fffdf9,#fdf5e9);border:1px solid var(--line);border-radius:16px;padding:26px;margin-bottom:26px}
.flow{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}.flow span{background:#eef3f6;color:var(--accent2);border-radius:999px;padding:5px 12px;font-size:13px;font-weight:600}
table{width:100%;border-collapse:collapse;background:var(--card);font-size:14px}th,td{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}th{background:#eef2f8}
dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 16px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
dt{font-weight:650}dd{margin:0;color:var(--muted)}a{color:var(--accent)}nav a{margin-right:14px}
p,dd,dt,td,th,li{overflow-wrap:anywhere}table{table-layout:fixed}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}.price{font-weight:700;color:var(--ok)}
.muted{color:var(--muted)}code{background:#eef2f8;padding:1px 5px;border-radius:4px}
@media(max-width:600px){h1{font-size:23px}dl{grid-template-columns:1fr}
.wrap{padding:0 12px}header.site .wrap{gap:8px}header.site nav a{margin-left:8px;font-size:13px}
.brand small{font-size:10px}.hero{padding:18px}}
"""


def conn() -> sqlite3.Connection:
    return sqlite3.connect(DB)


def money(minor: int | None) -> str:
    return f"{minor / 100:.2f} ₽" if minor is not None else "цена уточняется"


def page(title: str, body: str, jsonld: str | None = None) -> str:
    ld = f'<script type="application/ld+json">{jsonld}</script>' if jsonld else ""
    return (f"<!doctype html><html lang=\"ru\"><head><meta charset=\"utf-8\">"
            f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{escape(title)}</title><meta name=\"description\" content=\"{escape(title)}\">"
            f"<link rel=\"canonical\" href=\"{SITE}/\"><style>{STYLE}</style>{ld}</head><body>"
            "<header class=\"site\"><div class=\"wrap\">"
            "<div class=\"brand\">TovarFlow<small>каталог → витрина → каналы</small></div>"
            "<nav><a href=\"/\">Главная</a><a href=\"/search\">Поиск</a>"
            "<a href=\"/cart\">Витрина</a><a href=\"/llms.txt\">llms.txt</a>"
            "<a href=\"https://github.com/homgorn/tovarflow\">GitHub</a></nav></div></header>"
            f"<div class=\"wrap\">{body}"
            f"<footer class=\"muted\" style=\"margin-top:36px\">Прототип витрины TovarFlow · "
            "данные из канонического каталога · публикация требует rights-проверки</footer>"
            "</div></body></html>")


def product_rows(limit: int = 60) -> list[dict]:
    c = conn()
    rows = c.execute(
        "SELECT p.id,p.title,p.brand,p.short_description,p.category_title,p.external_article,"
        "pd.price_minor,o.quantity,o.publish,"
        "(SELECT m.url FROM media m WHERE m.product_id=p.id ORDER BY m.position LIMIT 1) "
        "FROM product p JOIN variant v ON v.product_id=p.id "
        "JOIN offer o ON o.variant_id=v.id "
        "JOIN price_decision pd ON pd.offer_id=o.id "
        "WHERE pd.can_publish=1 ORDER BY p.title LIMIT ?", (limit,)
    ).fetchall()
    c.close()
    return [{"id": r[0], "title": r[1], "brand": r[2], "short": r[3], "category": r[4],
             "article": r[5], "price": r[6], "quantity": r[7], "publish": r[8],
             "image": r[9]} for r in rows]


def categories() -> dict[str, int]:
    c = conn()
    rows = c.execute(
        "SELECT p.category_title,count(*) FROM product p JOIN variant v ON v.product_id=p.id "
        "JOIN offer o ON o.variant_id=v.id JOIN price_decision pd ON pd.offer_id=o.id "
        "WHERE pd.can_publish=1 GROUP BY p.category_title ORDER BY count(*) DESC"
    ).fetchall()
    c.close()
    return {r[0] or "Разное": r[1] for r in rows}


def home() -> str:
    cats = categories()
    items = product_rows(24)
    cat_rows = "".join(f"<tr><td>{escape(name)}</td><td>{n}</td></tr>" for name, n in cats.items())
    cards = "".join(
        f"<div class=\"card\"><a href=\"/product/{p['id']}\">{escape(p['title'] or '')}</a>"
        f"<div class=\"muted\">{escape(p['brand'] or 'бренд не указан')} · {escape(p['category'] or '')}</div>"
        f"<div class=\"price\">{money(p['price'])}</div></div>" for p in items
    )
    body = (
        "<section class=\"hero\"><h1>TovarFlow — витрина канонического каталога</h1>"
        f"<p class=\"lead\">Витрина показывает {len(items)} товаров из {len(cats)} категорий. "
        "Каждая цена объясняется маржинальным ledger, а карточка содержит артикул, бренд, "
        "наличие и структурированные данные в исходном HTML. Данные получены из живого парсинга "
        "npopt.ru.</p>"
        "<div class=\"flow\"><span>Инжест Q-Parser</span><span>Канонический каталог</span>"
        "<span>Маржинальный ledger</span><span>Ozon / WB / WordPress</span></div></section>"
        "<h2>Категории</h2><table><thead><tr><th>Категория</th><th>Товаров</th></tr></thead><tbody>"
        + cat_rows + "</tbody></table><h2>Товары</h2><div class=\"grid\">" + cards + "</div>"
    )
    return page("TovarFlow — витрина", body)


def product_page(pid: str) -> str | None:
    c = conn()
    r = c.execute(
        "SELECT p.id,p.title,p.description,p.short_description,p.brand,p.category_title,"
        "p.external_article,p.url,p.attributes_raw,pd.price_minor,pd.is_complete,"
        "pd.can_publish,pd.explanation,o.quantity,o.publish "
        "FROM product p JOIN variant v ON v.product_id=p.id "
        "JOIN offer o ON o.variant_id=v.id JOIN price_decision pd ON pd.offer_id=o.id "
        "WHERE p.id=?", (pid,)
    ).fetchone()
    if not r:
        c.close()
        return None
    media = [x[0] for x in c.execute(
        "SELECT url FROM media WHERE product_id=? ORDER BY position", (pid,))]
    c.close()
    (_, title, desc, short, brand, category, article, url, attrs_raw, price,
     complete, can_publish, explanation, quantity, publish) = r
    attrs = json.loads(attrs_raw or "{}")
    available = "в наличии" if publish is True and (quantity or 0) > 0 else "наличие уточняется"
    lead = (f"{title or 'Товар'} (артикул {article or pid}, бренд {brand or 'не указан'}) — "
            f"{money(price)}, {available}, остаток {quantity or 0} шт, категория "
            f"{category or 'Разное'}. Цена рассчитана из закупки, доставки, комиссии и маржи.")
    spec_rows = "".join(f"<tr><td>{escape(str(k))}</td><td>{escape(str(v))}</td></tr>"
                        for k, v in attrs.items()) or "<tr><td colspan='2'>Характеристики не указаны</td></tr>"
    expl = json.loads(explanation or "{}")
    price_rows = "".join(
        f"<tr><td>{escape(str(k))}</td><td>{escape(str(v))}</td></tr>"
        for k, v in expl.items() if k not in ("explanation", "missing", "version")
    )
    dl = (f"<dt>Артикул</dt><dd>{escape(str(article or pid))}</dd>"
          f"<dt>GTIN</dt><dd>{escape(str(attrs.get('gtin', 'нет данных')))}</dd>"
          f"<dt>Бренд</dt><dd>{escape(str(brand or 'не указан'))}</dd>"
          f"<dt>Цена</dt><dd>{money(price)}</dd>"
          f"<dt>Остаток</dt><dd>{quantity or 0} шт</dd>")
    pictures = "".join(f"<li><a href=\"{escape(m, quote=True)}\">источник изображения</a></li>"
                       for m in media[:5])
    body = (
        f"<h1>{escape(title or 'Товар')}</h1><p class=\"lead\">{escape(lead)}</p>"
        f"<dl>{dl}</dl>"
        "<h2>Характеристики</h2><table><thead><tr><th>Атрибут</th><th>Значение</th></tr></thead><tbody>"
        + spec_rows + "</tbody></table>"
        "<h2>Из чего сложилась цена</h2><table><thead><tr><th>Компонент</th><th>Значение</th></tr></thead><tbody>"
        + price_rows + "</tbody></table>"
        "<h2>Описание</h2><p>" + escape(desc or short or title or "") + "</p>"
        "<h2>Первичный источник</h2><p><a href=\"" + escape(url or "", quote=True)
        + "\">карточка поставщика</a></p><ul>" + pictures + "</ul>"
    )
    ld = json.dumps({
        "@context": "https://schema.org", "@type": "Product",
        "name": title, "sku": article or pid, "brand": {"@type": "Brand", "name": brand or ""},
        "description": desc or short or "", "image": media[:3],
        "offers": {"@type": "Offer", "price": f"{price / 100:.2f}" if price else "",
                   "priceCurrency": "RUB", "availability": "https://schema.org/InStock"
                   if publish is True and (quantity or 0) > 0 else "https://schema.org/OutOfStock"},
    }, ensure_ascii=False)
    return page(title or "Товар", body, ld)


def product_md(pid: str) -> str | None:
    page_html = product_page(pid)
    if not page_html:
        return None
    import re
    lead = re.search(r'<p class="lead">(.*?)</p>', page_html, re.S)
    title = re.search(r"<h1>(.*?)</h1>", page_html, re.S)
    return (f"# {title.group(1) if title else pid}\n\n"
            f"{lead.group(1) if lead else ''}\n\n"
            "Источник: карточка поставщика в каноническом каталоге TovarFlow.\n")


def search_page(query: str) -> str:
    safe = f"%{query}%"
    c = conn()
    rows = c.execute(
        "SELECT id,title,brand FROM product WHERE title LIKE ? OR brand LIKE ? OR short_description LIKE ? LIMIT 30",
        (safe, safe, safe)).fetchall()
    c.close()
    items = "".join(f"<li><a href=\"/product/{r[0]}\">{escape(r[1] or '')}</a> "
                    f"<span class=\"muted\">{escape(r[2] or '')}</span></li>" for r in rows)
    return page("Поиск", f"<h1>Поиск по каталогу</h1>"
                f"<p class=\"lead\">Запрос «{escape(query)}» дал {len(rows)} результатов. "
                "Поиск работает на каноническом каталоге, а не по файлам выгрузки.</p><ul>" + items + "</ul>")


def llms() -> str:
    items = product_rows(30)
    lines = ["# TovarFlow storefront", "",
             "Answer-First catalogue: each product page states SKU, brand, price, availability and source in the first paragraph.",
             "", "- [Home](" + SITE + "/)", "- [Search](" + SITE + "/search)"]
    lines += [f"- [{p['title']}]({SITE}/product/{p['id']})" for p in items]
    return "\n".join(lines) + "\n"


def sitemap() -> str:
    items = product_rows(60)
    urls = [f"{SITE}/", f"{SITE}/search", f"{SITE}/llms.txt"]
    urls += [f"{SITE}/product/{p['id']}" for p in items]
    body = "".join(f"<url><loc>{u}</loc><lastmod>2026-11-30</lastmod></url>" for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: str, ctype: str = "text/html; charset=utf-8", code: int = 200) -> None:
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        path = unquote(self.path.split("?")[0])
        query = parse_qs(self.path.split("?")[1]) if "?" in self.path else {}
        if path == "/":
            return self._send(home())
        if path == "/search":
            return self._send(search_page((query.get("q") or [""])[0]))
        if path == "/cart":
            return self._send(page("Витрина", "<h1>Каталог без корзины</h1><p class=\"lead\">"
                                   "Режим витрины: 12 товаров, цены и наличие видны на карточках, "
                                   "заказ оформляется через менеджера. Проверка прав на контент "
                                   "требуется до публикации.</p>"))
        if path == "/llms.txt":
            return self._send(llms(), "text/plain; charset=utf-8")
        if path == "/robots.txt":
            return self._send("User-agent: *\nAllow: /\nSitemap: " + SITE + "/sitemap.xml\n",
                              "text/plain; charset=utf-8")
        if path == "/sitemap.xml":
            return self._send(sitemap(), "application/xml; charset=utf-8")
        if path.startswith("/product/"):
            pid = path.rsplit("/", 1)[-1]
            if pid.endswith(".md"):
                md = product_md(pid[:-3])
                return self._send(md, "text/markdown; charset=utf-8") if md else self.send_error(404)
            html = product_page(pid)
            return self._send(html) if html else self.send_error(404)
        self.send_error(404)

    def log_message(self, fmt, *args) -> None:
        pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8896)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Storefront prototype on http://127.0.0.1:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
