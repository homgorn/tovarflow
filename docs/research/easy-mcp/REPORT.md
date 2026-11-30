# Easy MCP AI — live evidence, 2026-11-30

**MEASURED 10/10.** Easy MCP AI **2.5.2** уже установлен и активен на `https://mount.refertur.net`; ставить заново не нужно. Endpoint `https://mount.refertur.net/wp-json/easy-mcp-ai/v1/mcp`, OAuth выключён, авторизация Bearer-токеном из окружения. В нашей сессии доступны **147 инструментов** `wordpress.*`. В описании плагина на WordPress.org заявлено «280+ MCP tools» — расхождение счётчиков, а не обязательно отсутствие инструментов.

Источники: живой `rank-math/get-system-status`, `docs/llm-wiki/easy-mcp-ai/plugin-page.md` из проекта «Горная Высь», GitHub `easymcpai/Easy-MCP-AI-Wordpress-MCP-Server`.

| Факт | Значение | Confidence |
|---|---|---|
| Плагин | Easy MCP AI 2.5.2, author EasyMCPAI | measured |
| Endpoint | `/wp-json/easy-mcp-ai/v1/mcp`, Streamable HTTP | reported (docs проекта) |
| Инструменты в сессии | 147 `wordpress.*` | measured |
| Заявлено в описании | 280+ tools, 14 resources | reported |
| WP версия | 7.1.5, ru-RU | measured |
| WooCommerce | 11.3.1 | measured |
| WoodMart child / parent | 1.0.0 / 8.6.8 | measured |
| Catalog mode | включён (`catalog_mode=1`), `/cart/` → 302 | reported (LOG проекта) |
| Валюта WooCommerce | USD | measured |
| `blog_public` | значение 0 (site discourages search engines) | measured, требует проверки |
| Rank Math | 1.0.283, Google token отсутствует, Search Console не подключена | measured |
| Opcode cache | full: 501 МБ из 501 МБ, interned strings 100% | measured |

## Что это меняет

1. Easy MCP ставить не надо — он уже работает. Нужно использовать его как канал read/operation для админки и SEO, не как массовый транспорт товаров.
2. `wp_cli_run` из Easy MCP может стать безопасным мостом для WP-CLI (mount/AGENTS.md: «отвергает PHP/SQL/wp-config»), но SSH всё ещё заблокирован и нужен для B2/B3.
3. Деманд-слой: без Google Search Console в Rank Math нет данных по запросам; наш niche-radar остаётся основным источником спроса.
4. SEO-риск: `blog_public=0` может означать, что поисковикам сайт закрыт — проверить до публикации витрины.
5. Производственный риск: opcode cache заполнен — на многосайтовой витрине это узкое место.

## Ограничения

- Ни один write-ability не вызывался: проект «Горная Высь» в разработке, валюта USD не совпадает с нашим RUB-ledger.
- Токены и application password не копировались и в чат не попадали.
- Источник \(`H:\susa ai 500\mount`\) не изменён.
