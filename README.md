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
- Бюджет и расходы: [`docs/operations/Расходы.xlsx`](docs/operations/Расходы.xlsx)

## Локально

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Токен бота — только в `.env`, не в git.

Модель: `python scripts/nhl_predict.py`. Бэктест: `python scripts/backtest.py`.
