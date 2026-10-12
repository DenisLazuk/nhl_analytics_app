# Лендинг DIS-6

НХЛ в цифрах — русскоязычная аналитика НХЛ на данных: утренний разбор матчей, вероятности модели и публичный трекинг.

Сайт сделан **своей статикой**, не Tilda/Carrd: ИИ-краулеры должны видеть текст в HTML, `robots.txt`, sitemap и JSON-LD без JavaScript.

**Домен:** [hockeynumbers.app](https://hockeynumbers.app) (куплен 25.08.2026). Канонические URL, sitemap и JSON-LD уже на него.

**Хостинг:** VPS (NL) + Cloudflare DNS/прокси. Конфиги и ETL: [`deploy/README.md`](../deploy/README.md).

## Локально

Из корня репозитория:

```powershell
python scripts/waitlist_server.py
```

Откройте http://127.0.0.1:8080/ — форма пишет заявки в `data/waitlist/signups.csv` (файл в `.gitignore`, оплаты нет).

## Деплой на VPS (закрыть DIS-6)

### 1. Cloudflare DNS

1. DNS → запись **A** `@` → публичный IPv4 VPS, прокси **включён** (оранжевое облако).
2. Опционально **CNAME** `www` → `hockeynumbers.app`, тоже прокси.
3. SSL/TLS → режим **Full (strict)**.
4. SSL/TLS → Origin Server → Create certificate (15 years, hostnames `hockeynumbers.app`, `www.hockeynumbers.app`). Скачать `.pem` и `.key`.
5. **AI Crawl Control / Bot Fight:** не блокировать GPTBot, ClaudeBot, PerplexityBot, OAI-SearchBot. Поиск (Google, Bing, Yandex) тоже не резать.

### 2. Сертификат на VPS

```bash
sudo mkdir -p /etc/ssl/cloudflare
sudo nano /etc/ssl/cloudflare/hockeynumbers.app.pem   # вставить Origin cert
sudo nano /etc/ssl/cloudflare/hockeynumbers.app.key   # вставить Origin key
sudo chmod 600 /etc/ssl/cloudflare/hockeynumbers.app.key
```

### 3. Код и nginx

На сервере (Ubuntu 24.04), репозиторий в `/opt/hockeynumbers`:

```bash
sudo git clone <URL_РЕПО> /opt/hockeynumbers
cd /opt/hockeynumbers
sudo bash deploy/setup-vps.sh
```

Проверки:

```bash
curl -I https://hockeynumbers.app/
curl -I https://hockeynumbers.app/robots.txt
curl -I https://hockeynumbers.app/sitemap.xml
```

Форма с лендинга должна открывать `/thanks.html`. Заявки: `/opt/hockeynumbers/data/waitlist/signups.csv`.

### 4. Google Search Console и Bing

После того как сайт открывается по HTTPS:

1. [Google Search Console](https://search.google.com/search-console) → добавить ресурс **https://hockeynumbers.app** → подтвердить DNS TXT в Cloudflare → sitemap `https://hockeynumbers.app/sitemap.xml`.
2. [Bing Webmaster Tools](https://www.bing.com/webmasters) → добавить сайт (можно импорт из GSC) → тот же sitemap.

Это 10 минут в их кабинетах, из репозитория зарегистрировать нельзя.

**Яндекс.Вебмастер.** В «Индексирование → Файлы Sitemap» добавлять только `https://hockeynumbers.app/sitemap.xml`. Не добавлять `model.html`, главную и другие HTML-страницы: робот тогда читает их как карту сайта, пишет «Некорректный MimeType» и «Неизвестный тег html». Саму страницу модели просить в «Переобход страниц», не в Sitemap.

**Фавиконка (Яндекс, 11.09):** робот не грузил `img/logo.png` (1024×1024, не в корне, без `type`). Канон: файлы в корне `web/favicon.png` (120×120) и `web/favicon.ico`, в `<head>` — абсолютный URL и `type`. Пересобрать из логотипа:

```powershell
python -c "from PIL import Image; from pathlib import Path; s=Image.open('web/img/logo.png').convert('RGBA'); s.resize((120,120), Image.Resampling.LANCZOS).save('web/favicon.png', format='PNG', optimize=True); s.save('web/favicon.ico', format='ICO', sizes=[(16,16),(32,32),(48,48)])"
```

После деплоя — Переобход главной. Документация Яндекса: [как установить фавиконку](https://yandex.ru/support/webmaster/ru/search-results/favicon).

## Перед выдачей в поиске и ИИ

По [видео про AI search](https://youtu.be/HpWJCWMZIOI): три шлагбаума — достучаться, прочитать, процитировать.

1. ~~Купить домен.~~ **Сделано:** `hockeynumbers.app`.
2. ~~Не блокировать ИИ в `robots.txt`.~~ **Сделано** (`web/robots.txt`). На хостинге — шаг 1.5 выше.
3. Залить на VPS (шаги 1–3).
4. GSC + Bing (шаг 4).
5. Одну и ту же фразу о продукте держать на сайте, в Telegram, на vc/Habr/Sports.ru.
6. Свежесть: раз в 1–2 месяца обновлять дату в подвале и факты модели.

### Bing

**Факт 12.10:** DIS-6c закрыт. Support Bing Webmaster помог: Index и Live URL зелёные.

До этого, на **04.10**, URL Inspection был «Discovered but not crawled» / «URL cannot appear on Bing» (так же 11.09, обнаружен 28.08). Request indexing статус не сдвинул. Сайт при этом отдавал 200, Google уже был в индексе, `Bingbot` разрешён, Live URL в кабинете была зелёная. Тикет отправлен **05.10**.

Пока Index был красным, помогали IndexNow после деплоя (`python scripts/indexnow_ping.py`, ожидание HTTP 202), передобавление sitemap и проверка, что Cloudflare не режет Bingbot. Request indexing сам статус не сдвинул. Закрыл тикет в Support.

**После деплоя `web/` на VPS** (Git Bash, из любой папки):

```bash
bash "/c/Users/denis/Software/NHL Analytics App/deploy/publish-web.sh"
```

Или по шагам — `deploy/README.md`, раздел «Обновить только сайт». Чтобы MIME фавиконки совпал с Яндексом, выложить и nginx-конфиг (`deploy/nginx-hockeynumbers.app.conf`) и `nginx -t && systemctl reload nginx`.

**Cloudflare:** Security → Bots — не резать Bingbot и не блокировать `Python-urllib` (скрипт `indexnow_ping.py` шлёт User-Agent `hockeynumbers-indexnow/1.0`). Если ключ отдаёт 403 только из Python, а `curl` — 200, деплой уже ок: обновите `scripts/indexnow_ping.py` на VPS и перезапустите пинг.

**Внешние ссылки:** статьи Sports.ru с упоминанием `hockeynumbers.app` ускоряют обнаружение (у Google уже сработало).

Форма бота — заглушка гипотез (команда, job to be done). Монетизация не включена.

