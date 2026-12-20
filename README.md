# Mini Survey Platform

Небольшая платформа опросов: администратор создаёт опросы через REST API (FastAPI),
респонденты проходят их в Telegram-боте (aiogram 3), администратор смотрит сводные
результаты и выгружает ответы в CSV.

**Стек:** Python 3.11+, FastAPI, SQLAlchemy 2 + Alembic, PostgreSQL, JWT (PyJWT + bcrypt),
aiogram 3, httpx, pytest. Redis — необязательно (хранение состояния бота).

## Быстрый старт

```bash
# 1. зависимости
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. PostgreSQL (и Redis) в Docker
docker compose up -d

# 3. настройки
cp .env.example .env        # впишите SECRET_KEY, BOT_API_KEY и BOT_TOKEN от @BotFather

# 4. миграции
alembic upgrade head

# 5. API  ->  http://localhost:8000/docs  (Swagger)
uvicorn app.main:app --reload

# 6. бот (в отдельном терминале)
python -m bot.main
```

### Как попробовать
1. `POST /auth/register` и `POST /auth/login` — получить JWT (в Swagger: кнопка **Authorize**).
2. `POST /surveys` с `"status": "active"` — создать опрос (пример в `docs/api-examples.md`).
3. В боте `/start` -> выбрать опрос -> пройти.
4. `GET /surveys/{id}/results` — результаты, `GET /surveys/{id}/export` — CSV.

### Тесты
```bash
pytest -q          # 46 тестов, SQLite in-memory, PostgreSQL не нужен
```
GitHub Actions (`.github/workflows/tests.yml`) запускает их при каждом push.

## Структура
```
app/            API: models, schemas, routers/, services/ (бизнес-логика), security, deps
bot/            Telegram-бот: handlers (FSM), api_client, validators
alembic/        миграции
tests/          pytest
docs/           схема БД, примеры запросов, заметки к защите
```

## API (кратко)

| Метод | Путь | Доступ |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | открыто |
| CRUD | `/surveys`, `/surveys/{id}` | JWT |
| POST/PATCH/DELETE | `/surveys/{id}/questions`, `/questions/{id}` | JWT |
| POST/PATCH/DELETE | `/questions/{id}/options`, `/options/{id}` | JWT |
| GET | `/surveys/{id}/results` | JWT |
| GET | `/surveys/{id}/export` (CSV) | JWT |
| GET | `/surveys/{id}/responses?limit&offset&telegram_id` | JWT |
| GET | `/public/surveys`, `/public/surveys/{id}` | X-Bot-Key |
| POST | `/public/surveys/{id}/responses` | X-Bot-Key |

## Принятые решения

- **Sync SQLAlchemy + FastAPI.** Проще читать и отлаживать; для такой нагрузки async не нужен.
  Бот при этом асинхронный и ходит в API по HTTP, а не напрямую в БД — вся валидация живёт в одном месте.
- **Модель ответов.** `Answer` — одна строка на одно значение: `option_id` *или* `text_value` *или* `number_value`.
  Multi-choice = несколько строк с одним `question_id`. Так агрегации (`COUNT/AVG/MIN/MAX ... GROUP BY`) делаются
  обычным SQL без JSON-полей.
- **Один раз на опрос** — `UNIQUE(survey_id, respondent_id)` в БД + проверка в коде (быстрый 409).
  Уникальность на уровне БД защищает от гонок (два одновременных запроса).
- **`Response` создаётся только в конце**, когда бот отправил все ответы, поэтому «завершённый ответ» = строка в `responses`.
- **Порядок.** `position` у вопросов и вариантов; сервер сам держит нумерацию 1..n без дыр
  (вставка/перемещение/удаление перенумеровывают соседей).
- **Статусы.** `active` нельзя выставить без вопросов или у choice-вопроса с < 2 вариантами. Структуру опроса
  (вопросы/варианты/порядок) можно менять только пока он `draft` и без ответов — иначе сломается собранная статистика.
  Опечатку в тексте вопроса можно править всегда.
- **Результаты — 4 SQL-запроса** независимо от числа ответов (total, ответившие на вопрос, голоса по вариантам
  через `LEFT JOIN ... GROUP BY`, `AVG/MIN/MAX` для чисел). Python только раскладывает готовые цифры.
  Процент = голоса за вариант / число респондентов, ответивших на вопрос (для multi_choice сумма может быть > 100%).
- **Бот и API.** Публичные эндпоинты `/public/*` закрыты общим ключом `X-Bot-Key`, JWT администратора им не нужен.
  Все вопросы обязательны. Ввод проверяется и в боте (удобство), и на сервере (безопасность).
- **Enum как VARCHAR** (`native_enum=False`) — миграции без `ALTER TYPE` в PostgreSQL.
- **Секреты** только в `.env` (в `.gitignore`), шаблон — `.env.example`. `ALLOW_REGISTRATION=false` закрывает
  регистрацию администраторов после создания первого.
- **CSV:** кодировка UTF-8 с BOM (Excel открывает кириллицу), защита от формул (`=`, `+`, `-`, `@` в начале ячейки).

## Дополнительно сделано
- Пагинация и фильтр по `telegram_id` в списке ответов.
- Бот хранит состояние в Redis, если задан `REDIS_URL` — незавершённый опрос переживает перезапуск.
- GitHub Actions с тестами, `docker-compose.yml` для PostgreSQL и Redis.

## Что не сделано
Логика переходов (ветвление «если в Q2 «Нет» -> Q5») и деплой.
