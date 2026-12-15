# Публикация репозитория

История переписана `git filter-repo`: из всех коммитов вырезаны `content/`, внутренние `docs/planning|operations|archive`, `hockey-study-2026-2027/`, видео, zip, локальные data-дампы и прочие пути из `.gitignore`.

## Перед `public` на GitHub

1. **Force-push** (история на remote устарела):
   ```bash
   git push --force origin main
   ```
2. Убедиться, что **`.env` нет** в репо и никогда не коммитился (только `.env.example`).
3. Включить **Secret scanning** и **Dependabot** в настройках репозитория.
4. Локально не теряются: `content/`, планирование, журнал — они в `.gitignore`, хранить отдельный бэкап (диск / приватное хранилище).

## Проверка после filter-repo

```bash
py -3.12 -m pytest -q
git ls-files content/          # пусто
git log --all --name-only -- content/ | head   # пусто
```

Крупные объекты в истории — в основном `data/schedule_fatigue/*.csv` и аватары в `assets/` (норма для публичного кода).

## Что остаётся в открытом репо

`scripts/`, `web/`, `tests/`, `deploy/` (без секретов), `docs/product/` (PRD, ARCHITECTURE, METRICS), примеры data и публичный трекинг CSV.