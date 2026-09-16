# НХЛ в цифрах

Русскоязычная аналитика НХЛ: канал [t.me/hockey_v_cifrah](https://t.me/hockey_v_cifrah).

Репозиторий **приватный**.

## Карта проекта

- Продукт и архитектура: [`docs/product/`](docs/product/)
- План и доска: [`docs/planning/PLAN.md`](docs/planning/PLAN.md), [`docs/planning/ГРАФИК.md`](docs/planning/ГРАФИК.md)
- Код и утилиты: [`scripts/`](scripts/)
- Данные и локальные кэши: [`data/`](data/)
- Канал и контент: [`content/channel/`](content/channel/)
- Привлечение аудитории: [`content/acquisition/`](content/acquisition/)
- Статьи о налогах НХЛ: [`content/articles/nhl-taxes/`](content/articles/nhl-taxes/)
- Лендинг и лист ожидания бота: [`web/`](web/)
- Бюджет и расходы: [`docs/operations/Расходы.xlsx`](docs/operations/Расходы.xlsx)

## Локально

Python **3.12**. Из корня репозитория:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
```

Токен бота — только в `.env`, не в git.

Проверки перед коммитом — скрипт `scripts/ship.py` (ruff + pytest, затем `git add` / `commit` / `push`):

```bash
python scripts/ship.py "короткое сообщение коммита"
```

Если линтер или тесты упали, в git ничего не уйдёт.

CI то же самое на GitHub Actions (`.github/workflows/ci.yml`): линтер, компиляция, smoke-тесты. Полный бэктест и живой NHL API в CI не гоняем.

Модель: `python scripts/nhl_predict.py`. Бэктест: `python scripts/backtest.py`.
NHL API (ETL): `python scripts/nhl_api_cli.py --date 2026-03-31`.
SQLite store: `python scripts/nhl_etl_cli.py init` → `sync --date 2026-03-31` → `goalies --date 2026-03-31`.
Ручные правки: `data/manual/projected_goalies.csv`, `data/manual/injuries.csv` (см. `.example.csv`).
Лендинг локально: `python scripts/waitlist_server.py` → http://127.0.0.1:8080/
Publisher в канал (BOT-1, dry-run без `--post`): `python scripts/publish_channel.py evening --date 2026-03-31 --from-json slate.json`
Лог прогнозов (BOT-2): `python scripts/log_predictions.py --date 2026-03-31` → `data/preds/`
