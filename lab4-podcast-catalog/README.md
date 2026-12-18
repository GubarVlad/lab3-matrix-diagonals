# Лабораторная № 4 — Каталог подкастов

Сделал сервер для каталога подкастов по ТЗ 20-1. Через API можно посмотреть подкасты и выпуски, подписаться на подкаст и получить свою ленту.

## Как запустить

Нужны Python и запущенный PostgreSQL. Из корня репозитория в терминале macOS:

```bash
cd lab4-podcast-catalog
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

psql -d postgres -f db/01_create_database.sql
psql -d podcast_catalog -f db/02_schema.sql
psql -d podcast_catalog -f db/03_data.sql

python -m uvicorn main:app --port 8001
```

## Как проверить

Открой [Swagger](http://127.0.0.1:8001/docs).

1. `GET /api/v1/podcasts` — каталог. Заголовок можно оставить пустым.
2. `POST /api/v1/auth/login` — войди как `ivanov@podcasts.example` с паролем `User12345!`.
3. Скопируй `data.id` из ответа и вставь в поле `X-User-Id` у `GET /api/v1/feed`. Появятся выпуски из подписок Иванова.

Учебный администратор — `admin@podcasts.example`, пароль — `Admin12345!`.

SQL-скрипты лежат в `db`, описание запросов — в `openapi.yaml`.
