# НХЛ в цифрах

Русскоязычная аналитика НХЛ: канал [t.me/hockey_v_cifrah](https://t.me/hockey_v_cifrah).

Репозиторий **приватный**. Стек MVP — `ARCHITECTURE.md`. Продукт (утро/вечер, «счёт утром») — `PRD.md`. План и доска — `PLAN.md`, `ГРАФИК.md`.

## Локально

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Токен бота — только в `.env`, не в git.

Модель: `python scripts/nhl_predict.py`. Бэктест: `python scripts/backtest.py`.
