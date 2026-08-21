# Лендинг DIS-6

НХЛ в цифрах — русскоязычная аналитика НХЛ на данных: утренний разбор матчей, вероятности модели и публичный трекинг.

Сайт сделан **своей статикой**, не Tilda/Carrd: ИИ-краулеры должны видеть текст в HTML, `robots.txt`, sitemap и JSON-LD без JavaScript.

## Локально

Из корня репозитория:

```powershell
python scripts/waitlist_server.py
```

Откройте http://127.0.0.1:8080/ — форма пишет заявки в `data/waitlist/signups.csv` (файл в `.gitignore`, оплаты нет).

## Что учесть перед публикацией в выдаче ИИ

По [видео про AI search](https://youtu.be/HpWJCWMZIOI): три шлагбаума — достучаться, прочитать, процитировать.

1. Купить домен и **заменить** `hockeyvcifrah.ru` в `index.html`, `model.html`, `robots.txt`, `sitemap.xml`. Это кандидат под username канала, доступность имени надо проверить.
2. Залить папку `web/` на Cloudflare Pages / GitHub Pages / тот же VPS. Если Cloudflare — в AI Crawl Control **не блокировать** GPTBot, ClaudeBot, PerplexityBot, OAI-SearchBot.
3. Добавить sitemap в [Google Search Console](https://search.google.com/search-console) и [Bing Webmaster Tools](https://www.bing.com/webmasters): Bing часто кормит AI-поиск.
4. Одну и ту же фразу о продукте держать на сайте, в Telegram, на vc/Habr/Sports.ru.
5. Свежесть: раз в 1–2 месяца обновлять дату в подвале и факты модели.

Форма бота — заглушка гипотез (команда, job to be done, ценовой сигнал). Монетизация не включена.
