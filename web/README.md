# Лендинг DIS-6

НХЛ в цифрах — русскоязычная аналитика НХЛ на данных: утренний разбор матчей, вероятности модели и публичный трекинг.

Сайт сделан **своей статикой**, не Tilda/Carrd: ИИ-краулеры должны видеть текст в HTML, `robots.txt`, sitemap и JSON-LD без JavaScript.

**Домен:** [hockeynumbers.app](https://hockeynumbers.app) (куплен 25.08.2026). Канонические URL, sitemap и JSON-LD уже на него.

## Локально

Из корня репозитория:

```powershell
python scripts/waitlist_server.py
```

Откройте http://127.0.0.1:8080/ — форма пишет заявки в `data/waitlist/signups.csv` (файл в `.gitignore`, оплаты нет).

## Перед выдачей в поиске и ИИ

По [видео про AI search](https://youtu.be/HpWJCWMZIOI): три шлагбаума — достучаться, прочитать, процитировать.

1. ~~Купить домен и заменить placeholder.~~ **Сделано:** `hockeynumbers.app`.
2. Залить папку `web/` на Cloudflare Pages / GitHub Pages / тот же VPS. Если Cloudflare — в AI Crawl Control **не блокировать** GPTBot, ClaudeBot, PerplexityBot, OAI-SearchBot.
3. Добавить sitemap `https://hockeynumbers.app/sitemap.xml` в [Google Search Console](https://search.google.com/search-console) и [Bing Webmaster Tools](https://www.bing.com/webmasters): Bing часто кормит AI-поиск.
4. Одну и ту же фразу о продукте держать на сайте, в Telegram, на vc/Habr/Sports.ru.
5. Свежесть: раз в 1–2 месяца обновлять дату в подвале и факты модели.

Форма бота — заглушка гипотез (команда, job to be done). Монетизация не включена.
