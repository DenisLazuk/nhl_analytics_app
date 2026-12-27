# Инструкции для ИИ-агентов

Канон для Cursor, Codex, Copilot и других агентов в этом репозитории.
Публичный текст для ИИ-поиска на сайте — отдельно: [`web/llms.txt`](web/llms.txt). Не смешивать.

Человек читает [`README.md`](README.md). Детали продукта не копировать сюда — ссылаться на канон ниже.

## Продукт

**НХЛ в цифрах** — русскоязычная аналитика НХЛ в Telegram, не капперский канал.

- Канал: https://t.me/hockey_v_cifrah · сайт: https://hockeynumbers.app
- Job: болельщик в Москве утром за 1–2 минуты понимает, заслужен ли счёт (xG, вратарь, форма).
- В ленте только **топ-7:** WSH, MIN, TBL, TOR, CHI, PIT, MTL. С **21.11.2026**; до этого было шесть без Монреаля. Канон: [`content/channel/Топ-6 команд.md`](content/channel/Топ-6%20команд.md).
- Утро = разбор ночи **без % в лиде**. Вечер = короткий анонс, % ок. Канон: [`docs/product/PRD.md`](docs/product/PRD.md).
- Не писать «ставь сюда», не обещать прибыль, не аффилироваться с NHL. 18+.
- Бот `@hockey_v_cifrah_bot` — лист ожидания, **не** платный продукт. Оплату не подключать без явной задачи.
- Одна и та же фраза о продукте: сайт, канал, vc/Habr/Sports.ru.

Цифры модели не выдумывать. Брать из [`docs/product/METRICS.md`](docs/product/METRICS.md) и [`web/llms.txt`](web/llms.txt) (бэктест 6 559 матчей, средняя точность 59,4%).

## Карта репозитория

| Путь | Зачем |
|---|---|
| `docs/product/` | PRD, архитектура, метрики |
| `docs/planning/PLAN.md` | формулировки задач |
| `docs/planning/ГРАФИК.md` | статусы и дедлайны (доска) |
| `scripts/` | модель, ETL, лендинг, графики |
| `web/` | статический сайт (не Tilda) |
| `content/channel/` | посты, стиль, топ-7 |
| `content/articles/` | статьи Sports.ru (налоги, Таварес, Техас, потолок) |
| `content/acquisition/` | площадки, TGStat |
| `data/` | кэши и ручные CSV; многое в `.gitignore` |
| `tests/` | pytest |
| `deploy/` | nginx / VPS · ETL timer INF-1 |

## Стек (не расширять без задачи)

Канон: [`docs/product/ARCHITECTURE.md`](docs/product/ARCHITECTURE.md) §0 (DIS-4).

- Python 3.12, pandas, `scripts/`. Модель — эвристики, не sklearn.
- Источники: NHL API + MoneyPuck CSV (кредит MoneyPuck.com). **Не** Evolving-Hockey, **не** SportsDataIO.
- Лог: CSV / SQLite. Публичный трек — Google Sheet.
- Модель считает **один раз** за прогон → пишет лог. Publisher и бот только читают.
- На MVP нет FastAPI, Postgres, Redis, Celery, k8s.
- Язык бота (Python vs Java) — DIS-8, не решать втихую.
- Лендинг: HTML в `web/` + `scripts/waitlist_server.py`. ИИ-краулеров в `robots.txt` не блокировать.

## Команды

Из корня, Python 3.12, venv:

```bash
pip install -r requirements-dev.txt
python scripts/nhl_predict.py
python scripts/backtest.py
python scripts/nhl_api_cli.py --date 2026-03-31
python scripts/nhl_etl_cli.py init
python scripts/pipeline_daily.py   # INF-1: ETL heartbeat (без модели и канала)
python scripts/pipeline_channel.py morning --skip-etl   # BOT-3 dry-run
python scripts/pipeline_channel.py evening --post       # BOT-3 вечер в канал
python scripts/sync_public_tracking.py                # TRK-1: preds → data/tracking/Публичный трекинг.csv
python scripts/sync_public_tracking.py --push         # + Google Sheet (webhook или service account)
python scripts/publish_channel.py evening --date 2026-03-31 --from-json slate.json  # BOT-1 dry-run
python scripts/log_predictions.py --date 2026-03-31  # BOT-2: лог data/preds/
python scripts/waitlist_server.py   # http://127.0.0.1:8080/
python scripts/ship.py "сообщение"  # ruff + pytest, затем commit/push
```

CI (`.github/workflows/ci.yml`): ruff, компиляция, smoke. Полный бэктест и живой NHL API в CI не гонять.

## Git и секреты

- Коммитить и пушить **только если попросили**.
- Не коммитить `.env`, токены, `.pem`/`.key`, `data/waitlist/signups.csv`, `data/nhl.db`, `data/backups/`, `data/preds/*.json`, `data/preds/predictions.csv`, ручные `data/manual/*.csv` (кроме `.example.csv`), MoneyPuck-дампы `data/shots_*.zip` / `data/all_teams.csv`, видео `*.mp4` и каталоги `work/`.
- На GitHub **не** пушить целиком: `content/`, `docs/planning/`, `docs/operations/`, `docs/archive/`, `hockey-study-2026-2027/`, `docs/**/*.docx`, `docs/**/*.xlsx` (канон планирования и контент — только локально / бэкап вне git). Репозиторий публичный: секреты только в `.env`, не в истории.
- Токен бота — только `.env` (шаблон: `.env.example`).
- `--force` по main, `--no-verify`, amend чужого/уже запушенного коммита — нельзя, если явно не попросили.
- Репозиторий приватный. Не публиковать внутренние планы на hockeynumbers.app.

## Код

- Правки узкие, в стиле файла. Не рефакторить вокруг задачи.
- Пользовательский текст — **русский**. Идентификаторы в коде — английские.
- Новые зависимости не добавлять без причины. Dev-инструменты — в `requirements-dev.txt`.
- Тесты: `tests/`. Меняешь поведение — обнови или добавь тест, если рядом уже есть покрытие.

## Контент и графика

- Русское написание имён: **Джейк Генцель** (Jake Guentzel), не «Гюнцель».
- Русское написание имён: **Алекс Власик** (Alex Vlasic), защитник «Чикаго» **№72**; не «Влашич». Склонение: Власика, Власику, Власиком.
- Русское написание имён: **Пиус Сутер** (Pius Suter). Склонение: Сутера, Сутеру, Сутером.
- Русское написание имён: **Алекс Так** (Alex Tuch). Склонение: Така, Таку, Таком, о Таке.

- Сообщения в канале не удалять и не переотправлять, пока человек явно не попросил удалить или отправить. «Убрать из расписания» не значит стереть уже вышедшие посты.
- **Фильтр канала:** не каждый хороший материал про НХЛ идёт в Telegram. В ленту — только то, что усиливает основной продукт (утренний разбор / вечерний анонс / язык модели для топ-7) или интерес этой аудитории. Статьи, экономика, Sports.ru могут жить на площадке и не дублироваться постом. Пример: ACQ-3d (Таварес) остаётся на Sports.ru; CH-12 в канал снят.
- Посты канала и графики Sports.ru: [`content/channel/Визуальный стиль.md`](content/channel/Визуальный%20стиль.md) + `scripts/wp_style.py` (Washington Post: кремовая бумага, serif-заголовок, один синий). Референс — статья про Техас.
- `scripts/econ_style.py` и `scripts/wsj_style.py` — старые модули; новые картинки не собирать в Economist (красная полоса).
- Нет клипарта NHL, нет кислотного «ставка зашла».
- Планирование: статусы править в `ГРАФИК.md` / `доска.html`, формулировки — в `PLAN.md`. Не переписывать план целиком. Визуал в Cursor — canvas `planning-board` (не открывать HTML через Ctrl+P).

## Сайт (`web/`)

- Канон домена: `https://hockeynumbers.app/`. Title/description/OG держать согласованными с оффером.
- Статика должна читаться без JS: HTML, `robots.txt`, `sitemap.xml`, JSON-LD, `llms.txt`.
- Страницы: `index.html` (продукт + waitlist), `model.html` (модель). Не плодить лендинги.
- В `keywords` и копирайте не тащить капперский язык.
- Локально форму не ломать: POST `/api/waitlist` → `thanks.html`.

## Когда неясно

Спросить человека. Не выдумывать метрики, дедлайны, стек и топ-7.

## Работа в отдельных чатах

Карта направлений, сохранённые договорённости и правила экономного переноса контекста: [`docs/operations/CHAT_WORKFLOW.md`](docs/operations/CHAT_WORKFLOW.md). При начале задачи читать только нужный раздел и канонические файлы. Большой исторический чат используется для точечного поиска по конкретному эпизоду; результат работы фиксировать в документации проекта.
