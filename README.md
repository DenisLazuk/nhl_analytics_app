# NHL Analytics App

**[Website](https://hockeynumbers.app/) · [Telegram](https://t.me/hockey_v_cifrah) · [Prediction model](https://github.com/DenisLazuk/nhl-in-numbers-model) · [Architecture](docs/product/ARCHITECTURE.md)**

A Russian-language NHL service for fans who want to understand a game in a minute. It publishes pregame forecasts and compares the score with the quality of chances each team created.

![Hockey Numbers home page with the Telegram channel and coverage summary](docs/images/overview.png)

## From game data to a published forecast

| Stage | What happens |
| --- | --- |
| [Collect](scripts/pipeline_daily.py) | Load schedules and results from the NHL API and combine them with expected goals from MoneyPuck. |
| [Predict](scripts/nhl_predict.py) | Compare team form, rest and special teams using pregame information. |
| [Record](scripts/log_predictions.py) | Save forecasts so readers can compare the original picks with the final scores. |
| [Publish](scripts/pipeline_channel.py) | Prepare Telegram posts from the daily slate. |

**Try it locally.** After installing the dependencies below, run `python scripts/waitlist_server.py` and open [localhost:8080](http://127.0.0.1:8080/). To see the public results without setting up a bot, open the [forecast log](https://docs.google.com/spreadsheets/d/1M31sb4BrVShDnP8vDQ5Uu8XVO5QlsAJz_UFvcX7i_oc/edit).

The [documented backtest](docs/product/METRICS.md) reports **53.8%** winner accuracy for 2025–26 versus **52.2%** for always picking the home team. These are historical results, separate from the live log.

## НХЛ в цифрах

[Документация продукта](docs/product/) · [Скрипты](scripts/) · [Сайт и лист ожидания](web/)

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
