# Деплой на VPS (NL)

Сайт и waitlist уже на `104.238.27.218` в `/opt/hockeynumbers`. Репозиторий приватный — обновлять через **scp**, не `git clone`.

INF-1 (ETL): раз в день NHL API → `data/nhl.db`, при ошибке — личка в Telegram (таймер **07:00** МСК).

BOT-3 (канал): `scripts/pipeline_channel.py` — утро **13:00** МСК (разбор вчерашнего слайта NHL, к этому часу MoneyPuck уже отдаёт xG ночи), вечер **18:00** МСК (лог модели + анонс). С **29.09** сдвинуто с 19:00: почти все матчи стартуют позже, исключение — Чикаго в Дюссельдорфе **20.12** в 16:00 МСК. ETL утром не дублируем (`--skip-etl`), опираемся на INF-1.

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

Подробнее про Bing — `web/README.md`, раздел «Discovered but not crawled».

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
ssh root@104.238.27.218 'for f in /opt/hockeynumbers/deploy/hockeynumbers-channel-*.{service,timer}; do install -m 644 "$f" /etc/systemd/system/; done; systemctl daemon-reload; systemctl enable --now hockeynumbers-channel-morning.timer hockeynumbers-channel-evening.timer'
```

Статус:

```bash
ssh root@104.238.27.218 'systemctl list-timers hockeynumbers-channel-* --no-pager'
journalctl -u hockeynumbers-channel-morning.service -n 30 --no-pager
journalctl -u hockeynumbers-channel-evening.service -n 30 --no-pager
```

Пустой слайт топ-6 — код 0, в журнале «нет матчей топ-6 — пост не отправляем».

## Составы топ-6

Отдельный таймер, не вечерний анонс. Каждые 15 минут с 18:00 до 06:45 МСК: `scripts/lineup_channel.py --post --to channel`. Матчи с разрывом больше двух часов — разные сообщения. Повтор не шлёт уже записанные в `data/lineups/sent-YYYY-MM-DD.json` (эта папка на сервере, с ПК её не копировать). Дата табло — нью-йоркская, чтобы после полуночи МСК поздний матч не пропал.

```bash
scp "/c/Users/denis/Software/NHL Analytics App/scripts/lineup_channel.py" "/c/Users/denis/Software/NHL Analytics App/scripts/publish_channel.py" "/c/Users/denis/Software/NHL Analytics App/scripts/channel_format.py" root@104.238.27.218:/opt/hockeynumbers/scripts/
scp "/c/Users/denis/Software/NHL Analytics App/deploy/hockeynumbers-lineups.service" "/c/Users/denis/Software/NHL Analytics App/deploy/hockeynumbers-lineups.timer" "/c/Users/denis/Software/NHL Analytics App/deploy/fix-data-perms.sh" root@104.238.27.218:/opt/hockeynumbers/deploy/
ssh root@104.238.27.218 'sed -i "s/\r$//" /opt/hockeynumbers/deploy/fix-data-perms.sh /opt/hockeynumbers/deploy/hockeynumbers-lineups.service /opt/hockeynumbers/deploy/hockeynumbers-lineups.timer; install -m 644 /opt/hockeynumbers/deploy/hockeynumbers-lineups.service /opt/hockeynumbers/deploy/hockeynumbers-lineups.timer /etc/systemd/system/; systemctl daemon-reload; systemctl enable --now hockeynumbers-lineups.timer; systemctl list-timers hockeynumbers-lineups.timer --no-pager'
```

Журнал: `journalctl -u hockeynumbers-lineups.service -n 40 --no-pager`. Нет звеньев — код 0 и строка «превью NHL.com ещё без звеньев».

**MoneyPuck на VPS:** с дата-центра часто приходит `403` на прямую загрузку CSV. Один раз скопируй кэш с ПК (не весь `data/`, только MP):

```bash
scp "/c/Users/denis/Software/NHL Analytics App/data/mp_team_games_2025.csv" root@104.238.27.218:/opt/hockeynumbers/data/
scp "/c/Users/denis/Software/NHL Analytics App/data/en_goals_2025.csv" root@104.238.27.218:/opt/hockeynumbers/data/
ssh root@104.238.27.218 'chown www-data:www-data /opt/hockeynumbers/data/mp_team_games_2025.csv /opt/hockeynumbers/data/en_goals_2025.csv'
```

После этого вечерний прогон использует локальный кэш, если сайт снова ответит 403. Если лог дня уже записан вручную: `pipeline_channel.py evening --skip-log --post`.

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
