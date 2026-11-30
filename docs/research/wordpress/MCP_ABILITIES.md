# WordPress MCP abilities — live discovery, 2026-11-30

**MEASURED 10/10** — abilities and schemas discovered through the live WoodMart MCP; site data read
through read-only abilities. Suitability judgement **INFERRED 7/10** (no live write performed).

Прямой ответ: MCP действительно предоставляет `woocommerce/product-create`, `product-update` и `products-query`, но
создание и обновление помечены `idempotent: false`. После переподключения число инструментов `wordpress.*` выросло со 147 до 249 (оба значения зафиксированы 2026-11-30). MCP пригоден для AI-assisted,
operator-approved, low-volume writes; it is **not** a bulk sync bus. Bulk still needs REST `wc/v3`
with an outbox. Our layer must do SKU preflight and keep its own idempotency key.

## Live site (read-only)

| Поле | Значение |
|---|---|
| Site | https://mount.refertur.net — «Горная Высь — натуральная косметика из Кыргызстана» |
| WordPress | 7.1.5, ru-RU |
| WooCommerce currency | USD (`$`) |
| Пример товаров | id 1216 «Henectus tincidunt», id 1204 «Ornare auctor», оба publish |
| Поиск по нашему SKU `9046788` | 0 результатов |

Источник: `core/get-site-info`, `woocommerce/products-query`. Важно: валюта сайта USD, а наш
маржинальный ledger считает RUB — прямая публикация без конверсии была бы ошибкой.

## abilities, важные для синхронизации

| Ability |_meta.idempotent_ | Назначение | Вердикт |
|---|---|---|---|
| `woocommerce/products-query` | `true` | поиск по `sku`, `id`, `search`, пагинация | использовать для preflight |
| `woocommerce/product-create` | `false` | создать простой/виртуальный/digital/affiliate/grouped товар | только под контролем оператора |
| `woocommerce/product-update` | `false`, `destructive: true` | обновить товар по `id` | только после preflight |
| `woocommerce/orders-query`, `order-notes-query` | read | заказы и заметки | можно читать в сверке |
| `woocommerce/order-update-status`, `order-add-note` | write | статус и заметки | по образцу write path |
| `rank-math/*` | mix | SEO-аудит, llms.txt, robots.txt, AI Visibility | улучшение витрины, не транспорт |
| `woodmart/gutenberg-*` | mix | блоки и шаблоны | только для контент-страниц |

## Input schema create (physical)

Поддерживаемые поля: `product_type_alias`, `name`, `sku`, `regular_price`, `sale_price`,
`description`, `short_description`, `status`, `manage_stock`, `stock_quantity`, `stock_status`.
`regular_price` — строка без символа валюты и разделителей тысяч. **Нет** полей для категорий,
атрибутов, изображений и meta — значит MCP не закрывает полный маппинг каталога.

## Решение (уточнение spec 006)

1. MCP — канал для AI-помощи и точечных операций одного товара с одобрением человека.
2. Массовая загрузка — REST `wc/v3` + outbox + Action Scheduler (как и было решено в рисерче).
3. Перед каждым MCP-write: `products-query` by SKU, если найден — `product-update`, иначе
   `product-create`. Свой `idempotency_key` хранится у нас, потому что ability его не гарантирует.
4. Публикация только `status: draft` до явного одобрения; `publish` требует отдельного решения.
5. Не публиковать товары с `description = ""` или валютой, не совпадающей с настройками сайта.

Проверка `tools/wp_payload.py --domain npopt.ru --limit 3`: 3 валидных draft-payload, 0 ошибок.
Первый товар показал две реальные проблемы: SKU равен названию («Шар из фольги Санта с подарком»)
и описание пустое — оба случая должны попадать в очередь качества, а не молча публиковаться.
