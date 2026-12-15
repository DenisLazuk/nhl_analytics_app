# Архитектура MVP — «НХЛ в цифрах»

**Дата схемы:** 11.08.2026 · **Стек зафиксирован (DIS-4):** 14.08.2026  
**Основание:** консультация с разработчиком — простая схема на MVP ок; нужна явная схема «кто куда ходит».  
**Принцип:** не изобретать Boeing. Сначала ежедневный пост/рассылка, потом FastAPI/Postgres/Celery.

Связанные файлы: `docs/planning/PLAN.md`, `docs/product/PRD.md`, `docs/planning/ГРАФИК.md`, `scripts/nhl_predict.py`, `docs/operations/Расходы.xlsx` (VPS позже).

---

## 0. Стек MVP — решение DIS-4 (14.08.2026)

Канон до чекпойнта ~31.10. Язык бота **не** входит в DIS-4 → отдельно **DIS-8** (обсуждение **20.02.2027**).

| Слой | Выбор | Не берём на MVP |
|---|---|---|
| Runtime | **Python 3** + `scripts/` | — |
| ETL / данные | **pandas**, **requests**; кэш `data/api_cache/` | Evolving-Hockey, SportsDataIO |
| Модель | **`nhl_predict.py`** — ручные веса / эвристики на pandas (не sklearn) | Обучаемые веса — позже (METRICS) |
| Источники | **NHL API** + **MoneyPuck CSV** (+ атрибуция MP) | Платные API до монетизации |
| Хранение лога | **CSV + JSON дня** `data/preds/` (**BOT-2 ✅ 13.09**); публичный трек — Google Sheet | Postgres не блокер ежедневки
| Планировщик | **cron** (VPS) / **Task Scheduler** (ПК); APScheduler ок внутри скрипта | Redis + Celery |
| Публикация канала | Скрипт → **Telegram Bot API** → канал; шаблоны утро/вечер, фильтр **топ-7** (с 21.11.2026; до этого топ-6) | Max/VK до триггера риска |
| Бот (команды) | Тонкий клиент **над логом дня**, не гоняет модель; язык — **DIS-8** | Бот → NHL/MP напрямую |
| HTTP API | **Нет** | FastAPI — после спроса / Java-контракта |
| Хостинг | VPS (NL) → лендинг DIS-6 + ETL heartbeat INF-1 ✅ **30.08**; автопост в канал — BOT-3 **16.09** | k8s / микросервисы |
| Лендинг | Статика `web/` + nginx; форма `scripts/waitlist_server.py` (systemd). Не Tilda | Конструктор как единственный хостинг |
| Зависимости | `requirements.txt` (рантайм) + `requirements-dev.txt` (ruff, pytest); CI: `.github/workflows/ci.yml` | — |

**Правило исполнения:** модель считает **один раз** за прогон → пишет лог/slate → publisher и (позже) бот только **читают**.

---

## 1. Картина целиком (MVP)

**Контент канала (решение 11.08, список расширен 21.11.2026):** утром — разбор ночи по **топ-7** команд (без % в лиде поста); вечером — короткий анонс на ночь (% ок). Полный слайт модели может считаться в ядре, в ленту — только топ-7: WSH, MIN, TBL, TOR, CHI, PIT, MTL. До 21.11 в ленте было шесть, без Монреаля. Бот до ноября — не обязателен.

```mermaid
flowchart TB
  subgraph External["Внешние источники"]
    NHL["NHL API"]
    MP["MoneyPuck CSV"]
  end

  subgraph Core["Ядро на Python — твой ПК → потом VPS"]
    ETL["ETL / загрузка"]
    CACHE["Кэш файлов<br/>data/api_cache/"]
    FE["Признаки"]
    MODEL["Модель v0.1<br/>nhl_predict.py"]
    STORE["Лог прогнозов<br/>CSV / SQLite"]
    CRON["Планировщик<br/>cron / Task Scheduler"]
    FILTER["Фильтр топ-7<br/>content/channel/Топ-6 команд.md"]
  end

  subgraph Publish["Публикация"]
    AM["Шаблон: утренний разбор"]
    PM["Шаблон: вечерний анонс"]
    CH["Telegram-канал<br/>t.me/hockey_v_cifrah"]
    BOT["Telegram-бот<br/>(по сигналам спроса)"]
  end

  subgraph People["Люди"]
    DENIS["Денис"]
    VIKA["Вика"]
    USER["Читатель «счёт утром»"]
  end

  NHL --> ETL
  MP --> ETL
  ETL --> CACHE
  CACHE --> FE
  FE --> MODEL
  MODEL --> STORE
  MODEL --> FILTER
  FILTER --> AM
  FILTER --> PM
  CRON --> ETL
  CRON --> MODEL
  AM --> CH
  PM --> CH
  USER --> CH
  USER -.-> BOT
  BOT -.-> STORE
  DENIS --> MODEL
  DENIS --> CH
  VIKA --> USER
```

---

## 2. Кто куда обращается (таблица)

| Кто | Куда | Зачем | Когда на MVP |
|---|---|---|---|
| **Cron / Task Scheduler** | ETL → модель → шаблон | Ежедневный прогон «матчи дня» | С ~10–16.09 на VPS |
| **ETL** | NHL API | Расписание, счета, standings, stats, boxscore, goalies, ST | `scripts/nhl_api/` |
| **ETL** | SQLite `data/nhl.db` | Персистентные teams/games/goalies/team_form | `scripts/nhl_store/` |
| **ETL** | MoneyPuck | xG CSV + атрибуция | Уже; перед $ — письмо |
| **Модель** | SQLite / API fallback | Признаки + прогноз (`--use-db`) | Сейчас |
| **Модель** | CSV/SQLite лог | Трекинг «что сказали / что вышло» | К боту / публичному треку |
| **Publisher (скрипт)** | Telegram Bot API → **канал** | Пост slate / разбор | Руками сейчас → авто с сентября |
| **Бот** | Telegram Bot API | Ответ юзеру на `/today` и т.п. | Недели 5–6 |
| **Бот** | Лог прогнозов (файл/БД) | Читать готовый прогноз дня, **не** гонять модель в каждом чате | Недели 5–6 |
| **Читатель** | Канал | Лента | Уже |
| **Читатель** | Бот | Запрос на день / команду | С сентября |
| **Вика** | Чаты / площадки | Кандидаты на интервью | Авг |
| **Денис** | Кандидаты | Интервью 15 мин | Авг–сен |
| ~~Бот~~ | ~~NHL API напрямую~~ | — | **Не нужно** на MVP |
| ~~Бот~~ | ~~MoneyPuck~~ | — | **Не нужно** |
| ~~Юзер~~ | ~~FastAPI~~ | — | **Отложить** |

---

## 3. Поток одного игрового дня

```mermaid
sequenceDiagram
  participant Cron as Планировщик
  participant ETL as ETL
  participant NHL as NHL API
  participant MP as MoneyPuck
  participant Model as Модель
  participant Log as Лог CSV/SQLite
  participant Pub as Шаблон + отправка
  participant TG as Telegram канал
  participant Bot as Бот
  participant U as Юзер

  Cron->>ETL: старт (утро / за N часов до матчей)
  ETL->>NHL: schedule + stats
  ETL->>MP: xG CSV (если обновление)
  ETL->>Model: готовые признаки / кэш
  Model->>Model: predict slate
  Model->>Log: записать прогнозы дня
  Model->>Pub: JSON/словарь матчей
  Pub->>TG: пост в канал
  Note over Bot,U: Позже в тот же день
  U->>Bot: /today
  Bot->>Log: прочитать прогнозы дня
  Bot->>U: ответ текстом
```

Важно: **модель считает один раз** (по крону). Бот и канал только **читают результат**.

---

## 4. Что сознательно НЕ делаем на MVP

| Не делаем | Почему |
|---|---|
| FastAPI как обязательный слой | Лишний сервис, пока потребителей API нет |
| Postgres с первого дня | SQLite/CSV хватит для лога прогнозов |
| Redis + Celery | Один cron-скрипт проще |
| Бот ходит в NHL/MoneyPuck сам | Дублирование, таймауты, разный результат |
| Микросервисы, очереди, k8s | Boeing |
| Evolving-Hockey / SportsDataIO в пайплайне | Лицензия / цена (см. PLAN) |

**MVP-стек:** см. **§0 (DIS-4, 14.08.2026)**. Кратко: Python-скрипты + cron + CSV/SQLite + Telegram; без FastAPI/Postgres/Celery на старте. Язык бота — §5 / DIS-8.

---

## 5. Бот: Python vs Java (предложение разработчика)

Разработчик может написать бота на **Java** (сильная компетенция).

```mermaid
flowchart LR
  subgraph Python["Python — зона Дениса"]
    M[Модель + ETL]
    L[Лог / файл / позже API]
  end

  subgraph BotLayer["Слой бота — один язык"]
    JP[Вариант A: aiogram Python]
    JJ[Вариант B: Java-бот]
  end

  M --> L
  L --> JP
  L --> JJ
  JP --> TG[Telegram]
  JJ --> TG
```

| | A — Python (aiogram) | B — Java-бот (друг) |
|---|---|---|
| Плюс | Один язык со скриптами; ты правишь сам | Быстрее/качественнее, если пишет он |
| Минус | Твой time-to-bot | Два языка, нужен **контракт** (JSON-файл или HTTP) |
| Условие ок | Ты владеешь пайплайном | Модель **остаётся** в Python; бот только читает выдачу |

**Рекомендация:**  
- Если друг готов сделать бота и сопровождать до старта сезона — **Java ок**, но только как тонкий UI: вход = готовый slate (JSON/SQLite/простой HTTP).  
- Если бота будешь поддерживать **ты** один — лучше **Python**, иначе отладка двух стеков на VPS 441 ₽.  
- Решение — задача **DIS-8**, обсуждение **20.02.2027** (вынесено из DIS-4; стек без языка бота — к 14.08; раньше срок был ~30.09, затем ~07.11).

Контракт на выдачу дня (**BOT-2**, файл `data/preds/YYYY-MM-DD.json`; сводка `data/preds/predictions.csv`):

```json
{
  "date": "2026-09-16",
  "generated_at": "2026-09-16T08:00:00+03:00",
  "games": [
    {
      "home": "VAN",
      "away": "EDM",
      "p_home": 0.43,
      "p_away": 0.57,
      "total_goals": 6.1,
      "confidence": "medium",
      "why": ["5v5 xG", "B2B", "goalie"],
      "lean": "EDM"
    }
  ]
}
```

---

## 6. Эволюция (когда уже не MVP)

```mermaid
flowchart LR
  MVP["Сейчас → сентябрь<br/>скрипт + cron + CSV + TG"] --> V1["После спроса<br/>SQLite/Postgres + бот-команды"]
  V1 --> V2["FastAPI + профили<br/>+ оплата"]
  V2 --> V3["Второй адаптер Max/VK<br/>по триггеру риска"]
```

---

## 7. Чеклист «схема готова»

- [x] Нарисовано: источники → ядро → канал/бот → люди  
- [x] Таблица «кто куда»  
- [x] Явно отложено: FastAPI, Celery, Postgres на старте  
- [x] **DIS-4** стек MVP зафиксирован (**14.08.2026**, §0) — без языка бота  
- [ ] Выбрать язык бота (Python vs Java) — **DIS-8, обсуждение 20.02.2027**  
- [ ] При Java — описать контракт JSON и кто деплоит бота на VPS  
