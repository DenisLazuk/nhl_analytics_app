# Деплой на VPS (NL)

Сайт и waitlist уже на `104.238.27.218` в `/opt/hockeynumbers`. Репозиторий приватный — обновлять через **scp**, не `git clone`.

INF-1 (ETL): раз в день NHL API → `data/nhl.db`, при ошибке — личка в Telegram (таймер **07:00** МСК).

BOT-3 (канал): `scripts/pipeline_channel.py` — вечер **18:00** МСК (лог модели + анонс). Утренний разбор ночи снят **02.10** (таймер 15:00 выключен, `--post` утром не шлёт). С **29.09** вечер сдвинут с 19:00: почти все матчи стартуют позже, исключение — Чикаго в Дюссельдорфе **20.12** в 16:00 МСК.

## Что лежит на сервере

| Путь | Зачем |
|---|---|
| `/opt/hockeynumbers/web/` | статика nginx |
| `/opt/hockeynumbers/scripts/` | waitlist + ETL |
| `/opt/hockeynumbers/deploy/` | systemd + nginx |
| `/opt/hockeynumbers/.venv/` | Python 3.12, `requests` + `pandas` |
| `/opt/hockeynumbers/.env` | токен бота и chat id алерта (не в git) |
| `/opt/hockeynumbers/data/` | `nhl.db`, waitlist CSV, `backups/` (7 tar) |

Подкачка: один файл `/swap.img`. **Не** создавать снова `/swapfile`.

## Обновить код (Git Bash)

```bash
scp -r "/c/Users/denis/Software/NHL Analytics App/web" root@104.238.27.218:/opt/hockeynumbers/
scp -r "/c/Users/denis/Software/NHL Analytics App/scripts" root@104.238.27.218:/opt/hockeynumbers/
scp -r "/c/Users/denis/Software/NHL Analytics App/deploy" root@104.238.27.218:/opt/hockeynumbers/
scp "/c/Users/denis/Software/NHL Analytics App/.env.example" root@104.238.27.218:/opt/hockeynumbers/
```

После **`scp scripts/`** обязательно права для `www-data` (иначе вечерний timer: `Permission denied` на `pipeline_channel.py`, см. журнал **07.12**):

```bash
bash "/c/Users/denis/Software/NHL Analytics App/deploy/push-scripts.sh"
```

Или вручную: `scp deploy/fix-data-perms.sh` → `ssh … 'bash /opt/hockeynumbers/deploy/fix-data-perms.sh'`.

Не копировать `data/` с ПК — затрёте waitlist и локальную БД сервера.

## Обновить только сайт (web + IndexNow)

После правок в `web/` (sitemap, ключ IndexNow, статика). **Git Bash — полные пути в кавычках**, можно из `~`:

```bash
scp -r "/c/Users/denis/Software/NHL Analytics App/web" root@104.238.27.218:/opt/hockeynumbers/
scp "/c/Users/denis/Software/NHL Analytics App/scripts/indexnow_ping.py" root@104.238.27.218:/opt/hockeynumbers/scripts/
curl -fsS https://hockeynumbers.app/a7f3e9c2b84d6015.txt
python "/c/Users/denis/Software/NHL Analytics App/scripts/indexnow_ping.py"
```

Или одной командой (тот же абсолютный путь к скрипту):

```bash
bash "/c/Users/denis/Software/NHL Analytics App/deploy/publish-web.sh"
```

Не `python scripts/indexnow_ping.py` и не `bash deploy/publish-web.sh` из домашней папки — Python ищет `C:\Users\denis\scripts\...`, а не репозиторий.

Ожидание: ключ отдаёт `a7f3e9c2b84d6015`, sitemap содержит `lastmod` 2026-09-11, `/favicon.png` и `/favicon.ico` — HTTP 200, `indexnow_ping.py` — **HTTP 202**. Пинг имеет смысл **после** того как ключ доступен на проде (иначе поисковики не подтвердят владение).

После выкладки фавиконки: Яндекс Вебмастер → **Переобход страниц** для `https://hockeynumbers.app/`. Ошибка «робот не смог загрузить фавиконку» снимется после обхода, не сразу.

Подробнее про Bing — `web/README.md`, раздел «Bing». DIS-6c закрыт **12.10**: Index зелёный.

Права: таймер и waitlist пишут как `www-data`. Если `nhl.db` или `data/api_cache/` создали от **root**, утром будет `attempt to write a readonly database` или `Permission denied` на `.json`. Починить и дальше не запускать ETL от root:

```bash
scp "/c/Users/denis/Software/NHL Analytics App/deploy/fix-data-perms.sh" root@104.238.27.218:/opt/hockeynumbers/deploy/
scp "/c/Users/denis/Software/NHL Analytics App/deploy/hockeynumbers-pipeline.service" root@104.238.27.218:/opt/hockeynumbers/deploy/
scp "/c/Users/denis/Software/NHL Analytics App/scripts/pipeline_daily.py" root@104.238.27.218:/opt/hockeynumbers/scripts/
ssh root@104.238.27.218 'sed -i "s/\r$//" /opt/hockeynumbers/deploy/*.sh; bash /opt/hockeynumbers/deploy/fix-data-perms.sh; install -m 644 /opt/hockeynumbers/deploy/hockeynumbers-pipeline.service /etc/systemd/system/hockeynumbers-pipeline.service; systemctl daemon-reload; cd /opt/hockeynumbers && sudo -u www-data /opt/hockeynumbers/.venv/bin/python scripts/pipeline_daily.py'
```

После первой выкладки ETL:

```bash
ssh root@104.238.27.218 'bash /opt/hockeynumbers/deploy/setup-vps.sh'
```

`deploy/*.sh` в git с LF. Если после `scp` с Windows снова `set: pipefail: invalid option name` — на сервере: `sed -i 's/\r$//' /opt/hockeynumbers/deploy/*.sh` и повторный запуск.

Скрипт не перезапишет существующий `.env`. Допишите токен и chat id:

```bash
ssh root@104.238.27.218 'nano /opt/hockeynumbers/.env'
```

Chat id: напишите боту `@hockey_v_cifrah_bot` `/start`, затем (подставьте токен):

```bash
ssh root@104.238.27.218 'curl -s "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/getUpdates"'
```

Или с ПК, если токен уже в `.env` локально — не светить его в чате. В JSON: `message.chat.id`.

Права на `.env`: `root:www-data`, режим `640`.

## Первый прогон и алерт

Только от `www-data` (не от root — иначе файлы в `data/` станут read-only для таймера):

```bash
ssh root@104.238.27.218 'cd /opt/hockeynumbers && sudo -u www-data /opt/hockeynumbers/.venv/bin/python scripts/pipeline_daily.py'
```

Межсезонье: пустой slate — нормально, код выхода 0, появится `data/nhl.db`.

Проверка алерта (сломанная дата, потом ничего чинить не нужно — это одноразовый env):

```bash
ssh root@104.238.27.218 'cd /opt/hockeynumbers && PIPELINE_DATE=not-a-date sudo -u www-data -E /opt/hockeynumbers/.venv/bin/python scripts/pipeline_daily.py; echo exit:$?'
```

`not-a-date` даст ошибку парсинга и должен прислать «Пайплайн упал». Если секретов нет — в stderr будет `skip`.

Таймер 07:00 Europe/Moscow:

```bash
ssh root@104.238.27.218 'systemctl status hockeynumbers-pipeline.timer --no-pager; systemctl list-timers hockeynumbers-pipeline.timer --no-pager'
```

Лог последнего прогона: `journalctl -u hockeynumbers-pipeline.service -n 50 --no-pager`.

## INF-1 закрыт, когда

1. Ручной `pipeline_daily.py` на VPS выходит 0.
2. Алерт в личку приходит (хотя бы один тестовый).
3. `hockeynumbers-pipeline.timer` enabled и next elapse завтра утром.

## BOT-3: автопост в канал

Скопировать на VPS вместе с `scripts/` (в т.ч. `pipeline_channel.py`, `publish_channel.py`, `log_predictions.py`).

Проверка без отправки (dry-run):

```bash
ssh root@104.238.27.218 'cd /opt/hockeynumbers && sudo -u www-data /opt/hockeynumbers/.venv/bin/python scripts/pipeline_channel.py morning --skip-etl --date 2026-03-31'
ssh root@104.238.27.218 'cd /opt/hockeynumbers && sudo -u www-data /opt/hockeynumbers/.venv/bin/python scripts/pipeline_channel.py evening --date 2026-03-31'
```

В `.env` нужны `TELEGRAM_BOT_TOKEN` и `TELEGRAM_CHANNEL` (бот — админ канала, Post messages). Алерт при падении — тот же `TELEGRAM_ALERT_CHAT_ID`, что у ETL.

Установить unit-файлы и включить таймеры:

```bash
scp "/c/Users/denis/Software/NHL Analytics App/deploy/hockeynumbers-channel-morning.service" "/c/Users/denis/Software/NHL Analytics App/deploy/hockeynumbers-channel-morning.timer" "/c/Users/denis/Software/NHL Analytics App/deploy/hockeynumbers-channel-evening.service" "/c/Users/denis/Software/NHL Analytics App/deploy/hockeynumbers-channel-evening.timer" root@104.238.27.218:/opt/hockeynumbers/deploy/
ssh root@104.238.27.218 'for f in /opt/hockeynumbers/deploy/hockeynumbers-channel-*.{service,timer}; do install -m 644 "$f" /etc/systemd/system/; done; systemctl daemon-reload; systemctl disable --now hockeynumbers-channel-morning.timer; systemctl enable --now hockeynumbers-channel-evening.timer'
```

Статус:

```bash
ssh root@104.238.27.218 'systemctl list-timers hockeynumbers-channel-* --no-pager'
journalctl -u hockeynumbers-channel-morning.service -n 30 --no-pager
journalctl -u hockeynumbers-channel-evening.service -n 30 --no-pager
```

Пустой слайт топ-6 — код 0, в журнале «нет матчей топ-6 — пост не отправляем».

## Составы топ-6

С **11.10.2026** в канал не постим. Уже вышедшие сообщения не удалять. Таймер на сервере выключить, иначе ночью он снова отправит составы старым скриптом:

```bash
ssh root@104.238.27.218 'systemctl disable --now hockeynumbers-lineups.timer; systemctl list-timers hockeynumbers-lineups.timer --no-pager'
```

`scripts/lineup_channel.py --post` тоже ничего не шлёт. Без `--post` скрипт по-прежнему печатает текст локально.

**MoneyPuck на VPS:** с дата-центра приходит `403`. Файл качает домашний компьютер в **14:00** по Москве (задача «HockeyNumbers MoneyPuck») и кладёт на сервер два кэша текущего сезона: `mp_team_games_YYYY.csv` и `en_goals_YYYY.csv`. Вечерний таймер в 18:00 только читает их. Если копия не дошла, пост всё равно выходит по старому кэшу и приходит прежний алерт.

Ключ `~/.ssh/hockeynumbers_moneypuck` без пароля. На сервере ему разрешена только команда `deploy/receive-moneypuck.sh`. Один раз из Git Bash:

```bash
scp "/c/Users/denis/Software/NHL Analytics App/deploy/receive-moneypuck.sh" root@104.238.27.218:/opt/hockeynumbers/deploy/receive-moneypuck.sh
ssh root@104.238.27.218 'chmod 755 /opt/hockeynumbers/deploy/receive-moneypuck.sh'
PUB=$(cat "$HOME/.ssh/hockeynumbers_moneypuck.pub")
ssh root@104.238.27.218 "grep -q hockeynumbers-moneypuck /root/.ssh/authorized_keys || echo 'command=\"/opt/hockeynumbers/deploy/receive-moneypuck.sh\",restrict $PUB' >> /root/.ssh/authorized_keys"
```

Компьютер в 14:00 должен быть включён, сессия пользователя открыта. Лог: `data/moneypuck-refresh.log`. Ручной прогон: `python scripts/refresh_moneypuck_cache.py`.

С конца октября Cloudflare отдаёт `403` и скрипту с домашнего адреса, браузер проходит. Тогда до 18:00 открыть в Edge [moneypuck.com/data.htm](https://moneypuck.com/data.htm), скачать в «Загрузки» [`all_teams.csv`](https://moneypuck.com/moneypuck/playerData/careers/gameByGame/all_teams.csv) и [`shots_2026.zip`](https://moneypuck.com/moneypuck/playerData/shots/shots_2026.zip) и запустить:

```bash
python scripts/refresh_moneypuck_cache.py --from-downloads
```

Скрипт берёт самые свежие копии (в том числе `all_teams (1).csv`), собирает оба кэша, отправляет их на сервер и пишет в тот же лог. Отказывается и оставляет старый кэш, если `all_teams.csv` старше кэша или в архиве бросков нет каких-то матчей. Другая папка: `--from-downloads D:\path`. Без отправки: `--no-push`.

На VPS модель читает **только** `data/mp_team_games_2026.csv` и `data/en_goals_2026.csv` (не сырой `all_teams.csv`). Поле `gameDate` в первом файле должно доходить до **вчерашнего дня слайта** (для **2026-12-08** — минимум **20261207**). Сырой `scp all_teams.csv` в `data/` кэш не обновляет.

Проверка на сервере:

```bash
ssh root@104.238.27.218 '/opt/hockeynumbers/.venv/bin/python -c "import pandas as pd;p=\"/opt/hockeynumbers/data/mp_team_games_2026.csv\";d=pd.read_csv(p,usecols=[\"gameDate\"]);print(int(d.max()))"'
```

Если на ПК в `data/mp_team_games_2026.csv` дата новее, а на VPS всё ещё **20261204** — push не сработал (`data/moneypuck-refresh.log`: `pushed` / `push failed`). Если везде **20261204** — в «Загрузках» старый `all_teams (N).csv`; скачайте пару с MoneyPuck заново.

**BOT-3 закрыт, когда:** dry-run ок, один тест `--post` в личку (`publish_channel.py --to alert`) или в канал, оба таймера enabled, next elapse сегодня/завтра.

## TRK-1: публичный трекинг → CSV и Google Sheet

Локальный файл: `data/tracking/Публичный трекинг.csv` (колонки как в [публичной таблице](https://docs.google.com/spreadsheets/d/1M31sb4BrVShDnP8vDQ5Uu8XVO5QlsAJz_UFvcX7i_oc/edit)). Источник прогнозов — `data/preds/predictions.csv` (BOT-2); факт — `data/nhl.db` после ETL.

```bash
python scripts/sync_public_tracking.py
python scripts/sync_public_tracking.py --push   # в Sheet (нужен webhook или service account)
```

Автосинк CSV: после `log_predictions.py`, после вечернего BOT-2 в `pipeline_channel.py`, утром после разбора. Пуш в Sheet — только если в `.env` **`TRACKING_PUSH=1`** и успешный `--post` в канал, либо отдельный cron с `--push`.

**Вариант A (проще):** Apps Script Web App — код `deploy/tracking-sheet-webhook.gs`, Deploy → URL в `GOOGLE_SHEETS_WEBHOOK_URL`.

**Вариант B:** Google Cloud service account + `pip install google-auth`, файл в `GOOGLE_SERVICE_ACCOUNT_FILE`, таблице выдать доступ редактором email аккаунта.

На VPS: `data/preds/` появляется с вечернего cron; ETL должен обновлять `nhl.db` для колонок «факт» / hit-miss.
