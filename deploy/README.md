# Деплой на VPS (NL)

Сайт и waitlist уже на `104.238.27.218` в `/opt/hockeynumbers`. Репозиторий приватный — обновлять через **scp**, не `git clone`.

INF-1 (ETL): раз в день NHL API → `data/nhl.db`, при ошибке — личка в Telegram. Модель и пост в канал — не здесь (BOT-3).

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

После этого — отметить INF-1 в `docs/planning/ГРАФИК.md`, `доска.html` и галочки в `PLAN.md`.
