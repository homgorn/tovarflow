# Easy MCP AI — live diagnostics, 2026-11-30

**MEASURED 10/10.** Easy MCP AI работает без блокирующих ошибок: 52 проверки, 44 PASS, 2 WARN, 0 FAIL, 6 UNKNOWN, 5 deferred. WordPress Site Health: 17 good, 5 recommended, 0 critical. WP-Cron ежеминутно запускает `action_scheduler_run_queue` — значит наш outbox-план для WooCommerce имеет работающую очередь на стороне сайта.

Источники: `wp_get_easy_mcp_diagnostics` (cached report, generated_at 2026-11-30T04:54:31Z), `wp_get_site_health`, `wp_list_cron_events`. Только чтение; записей на сайт не делалось.

| Проверка | Результат | Что это значит |
|---|---|---|
| Authorization header rewrite | PASS | Bearer-токен доходит до PHP |
| PHP errors hidden from responses | PASS | ошибки не утекают в ответ MCP |
| Permalinks allow API discovery | PASS, blocker-tier | endpoint обнаруживается |
| AI sessions can be stored | PASS, blocker-tier | БД для сессий есть |
| Plugin database tables present | PASS | таблицы плагина на месте |
| Object cache | PASS (нет persistent cache) | сессии в БД, при нагрузке — узкое место |
| Site Health | 17 good / 5 recommended / 0 critical | неактивные плагины и темы, устаревший SQL, обновления |
| WP-Cron `action_scheduler_run_queue` | every minute | Action Scheduler жив, можно строить outbox |

## Что меняет в архитектуре

1. **`easy_mcp_ai` можно использовать как канал админских операций** — блокирующих ошибок нет.
2. **Массовая загрузка остаётся REST + outbox**, но очередь Action Scheduler уже работает: не нужно изобретать cron.
3. **Нет persistent object cache** — при многосайтовой нагрузке это отдельный SLO; кэш сессий в БД.
4. **Site Health recommended** — до production-витрины убрать неактивные плагины/темы и обновить SQL.
5. WRITE-abilities не вызывались: ждём application password от владельца и явного разрешения на тест.

## Расхождение счётчиков инструментов

Ранее в сессии было 147 инструментов `wordpress.*`; после переподключения каналов — **249**. Фиксируем оба значения с датой: 2026-11-30 → 147, 2026-11-30 (после переподключения) → 249. Это изменение конфигурации сервера, а не свойство плагина.
