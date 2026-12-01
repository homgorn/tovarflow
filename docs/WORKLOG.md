# Developer worklog — TovarFlow

Пошаговый журнал разработки для показа клиенту. Каждая запись: что сделано, какая проверка,
источник и уверенность 0–10. Обновляется по чанкам; старые записи не удаляются.

## 2026-11-22 — Фундамент

**MEASURED, 10/10.** Снят полный корпус документации Q-Parser: 128/128 канонических страниц,
442 579 символов, 0 пропусков. Извлечено 16 REST-эндпоинтов, 72 формата, 4 тарифа, 15 фактов с
URL и датой. Построены `data/qparser.sqlite` (826 чанков + FTS5), граф 334/293, вики из 89
страниц. Проверка: `python tools/verify_coverage.py` → 128/128.

Источник: `https://q-parser.ru/howto/api`, `docs/research/qparser/COVERAGE.md`.

## 2026-11-22 — Рисерч

**MEASURED 8/10, INFERRED 7/10.** Шесть параллельных треков: конкуренты (33 вендора), RU (6
платформ), CN (11), global (16), платформы витрин (11), спрос. Позже добавлены WordPress и
админка. Решения: Medusa v2 (81/100), RU-first, CN supply-first, Google Merchant первым из
глобальных, WordPress через отдельные инсталлы + MainWP. Источники: `docs/research/**/REPORT.md`.

## 2026-11-27 — Имя, сайт, публикация

**MEASURED 8/10.** Выбрано имя TovarFlow (`tovarflow.ru`, `tovarflow.com` свободны по WHOIS дважды;
Wayback без снимков; Google точный запрос — без релевантных упоминаний; Яндекс заблокирован
капчей — проверка неполная). Сайт RU/EN на Cloudflare Workers, `llms.txt`, sitemap, `.md`-двойники,
CSP. Репозиторий `https://github.com/homgorn/tovarflow`. Источник: `docs/naming/data.json`, ADR-0007.

## 2026-11-28 — Живой инжест npopt.ru

**MEASURED 10/10.** Ключ из `.env`, эндпоинт `GET /catalog?q=npopt` → `npopt.ru`. Парсинг
`id4048511` завершён: 973 товара, 200 загружено в канонический каталог. Обнаружено 200 товаров без
бренда; в YML подставляется название поставщика с записью `fallback_vendors: 200`. Фид валиден на
300 офферов. Проверка: `python tools/ingest.py --domain npopt.ru --parse-id id4048511`,
`python tools/feed_yml.py`.

## 2026-11-28 — Админка, чанк 1

**MEASURED 10/10.** `tools/admin.py`: дашборд, экран маппинга, очередь ценовых предложений.
Одобрение пишет `approval_event` с `idempotency_key`; повтор не дублирует событие. Проверка:
`python tools/test_admin.py` → PASS.

## 2026-11-29 — Исполнение и сверка

**MEASURED 10/10.** `tools/executor.py`: 2 одобренных предложения исполнены и верифицированы
чтением (2/2 OK), повтор → 2 idempotent-skips. В админке `/executions` и `/reconciliation`.
Находка: 400 сырых записей = 300 уникальных SKU + 100 дублей между запусками; добавлен отдельный
код причины `duplicates`, невязка 0. Коммиты `75f75f8`, `949ec8f`.

## 2026-11-29 — Ozon L2

**MEASURED 10/10.** Создан адаптерный слой `connectors/kernel` (ошибки, capability profile,
HTTP с rate limiter, idempotency и raw capture) и `connectors/ru/ozon` (профиль + адаптер).
Имена эндпоинтов из официальной OpenAPI-спеки Ozon (482 пути) и из `docs/research/marketplaces/ru`.
Контрактный тест `tools/contract_ozon.py` — **8/8**: профиль, health, запись цены и чтение назад,
идемпотентный повтор, локальная валидация, блокировка HTTP при ошибке, 401 → AuthError, rethrow
после 429. `executor --connector ozon` применил 3 новых одобренных предложения через адаптер,
2 уже исполненных пропустил; повторный запуск — 5 skips, 0 дублей.

Источник: `data/ozon_contract_report.json`, `H:/susa ai 500/wb china/ozon-seller-api-openapi.json`.

## 2026-11-30 — Wildberries L2

**MEASURED 10/10 на эмуляторе, INFERRED 6/10 на живом кабинете.** Создан профиль
`ru.wildberries` с 12 scope-токенами и лимитом Stats 1 запрос/мин; адаптер проверяет token scope
до HTTP (`EntitlementError`), предупреждает о карантине при цене ниже 1/3 от референсной, пишет
цену через `/api/v2/upload/task` и читает её назад. Контрактный тест `tools/contract_wildberries.py`
— **8/8**. В executor добавлен `--connector wildberries`: одно одобренное предложение применено и
верифицировано, 5 уже исполненных пропущены. Найдена и честно зафиксирована проблема: канонический
offer id — hex-хэш, а WB ждёт числовой nmID; в эмуляторе используется детерминированное
преобразование, в продакшене нужен явный `external_id` листинга. Инцидент от первой неудачной
попытки оставлен в журнале.

Источник: `data/wildberries_contract_report.json`, `docs/research/marketplaces/ru/data.json`.

## 2026-11-30 — WordPress MCP discovery

**MEASURED 10/10** — через живой MCP обнаружены ability `woocommerce/products-query`,
`product-create`, `product-update`; у create/update в мета `idempotent: false`, у query — `true`.
Сайт `https://mount.refertur.net` (WordPress 7.1.5, ru-RU, валюта WooCommerce USD) прочитан
только read-only запросами; никаких записей в живой сайт не делалось. Подготовлен
`tools/wp_payload.py`: 3 валидных draft-payload из каталога npopt.ru, 0 ошибок. Выявлены проблемы
качества: SKU равен названию товара, описания пустые. Решение уточнено: MCP — для точечных
операций с одобрением, массовая загрузка — REST + outbox.

Источник: `docs/research/wordpress/MCP_ABILITIES.md`, `data/wp_payloads.json`.

## 2026-11-30 — Easy MCP и наследие «Горной Выси»

**MEASURED 10/10** — Easy MCP AI 2.5.2 уже активен на `mount.refertur.net`; ставить не потребовалось. В сессии 147 инструментов `wordpress.*`. Через read-only `rank-math/get-system-status` зафиксированы WP 7.1.5, WooCommerce 11.3.1, валюта USD, WoodMart Child 1.0.0 / parent 8.6.8, Rank Math 1.0.283 без Google Search Console, `blog_public=0`, opcode cache 501/501 МБ. Ни один write-ability не вызывался.

Из `H:\susa ai 500\mount` прочитаны SDD-пакет, LLM wiki, KG (`ontology.md`, `triples.jsonl`), бэкапы B1/B4, CLI `mcp.mjs`/`easy-mcp.mjs` и local WoodMart skill. Исходная папка не изменена; в наш граф добавлены только агрегированные сущности и связи.

Обновлены: research tracks `easy-mcp` и `woodmart`, `data/inherited_assets.json` (+4), `data/extra_graph.json`, вики (107 страниц), граф **455 узлов / 508 рёбер**. Источники: `docs/research/easy-mcp/REPORT.md`, `docs/research/woodmart/REPORT.md`.

## 2026-11-30 — Vitrina prototype

**MEASURED 10/10.** `tools/storefront.py` рендерит главную, карточку товара, поиск, режим витрины без корзины, `llms.txt`, `robots.txt`, sitemap и `.md`-двойники из канонического каталога. Карточка содержит Answer-First lead с артикулом, брендом, ценой и наличием, таблицу характеристик, таблицу объяснения цены, `<dl>` и JSON-LD `Product`. `tools/check_storefront.py` — **10/10**, `aeo_lint --html data/storefront_sample.html` — PASS. Прототип не публикует товары без rights-проверки и не имитирует оформление заказа. Граф дополнен сущностями витрины и spec 003.

## 2026-11-30 — MCP-каналы снова доступны (read-only)

**MEASURED 10/10.** MCP-каналы `wordpress` (249 инструментов) и `woodmart` снова подключены. Читающие вызовы: `wp_get_easy_mcp_diagnostics` — 52 проверки, 44 PASS, 2 WARN, 0 FAIL; `wp_get_site_health` — 17 good / 5 recommended / 0 critical; `wp_list_cron_events` — `action_scheduler_run_queue` каждую минуту. Значит Action Scheduler жив и outbox-план для WooCommerce не требует собственного cron. WRITE-abilities не вызывались: ждём application password и явного разрешения на тест. Число инструментов зафиксировано как 147 → 249 с датой.

Источник: `docs/research/easy-mcp/LIVE_DIAGNOSTICS.md`.

## 2026-12-01 — визуальный QA витрины

**MEASURED 10/10.** Playwright (headless Chromium 151) снял desktop 1280×900 и mobile 390×844
скриншоты главной и карточки товара. Найдены и исправлены две реальные проблемы: горизонтальный
overflow 386 px на мобильной карточке из-за длинного артикула (добавлен `overflow-wrap:anywhere`
и `table-layout:fixed`) и 10 px overflow шапки на мобильном (уменьшены gap/margin/padding). Витрина
получила собственную айдентику: тёмно-синяя шапка, кремовый hero, янтарный акцент, flow-пилюли.
После исправлений `visual_qa` — **10/10**, `check_storefront` — **10/10**, консоль без ошибок.
Скриншоты: `data/qa/*.png`, отчёт: `data/qa/visual-report.json`.

## Что не проверено

- Реальный аккаунт Ozon: нет продавцовского кабинета, все тесты на эмуляторе (INFERRED 6/10).
- WB: профиль и 13 спецификаций есть, адаптера ещё нет.
- WordPress sync, витрина Medusa, приём заказов и возвраты — не построены.
- Юридическая проверка имени и прав на контент поставщика — не проведена.
