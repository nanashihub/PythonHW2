# Task Runner Backend

Бэкенд на **FastAPI** для запуска длительных вычислительных задач в фоне.
Домашнее задание 2 (модуль 2), задача C.

- Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 (SQLite)
- аутентификация по токену (заголовок `Authorization: Bearer <токен>`)
- задачи выполняются в отдельных процессах — запуск одной не блокирует остальные
- БД и файлы результатов лежат в папке `data/`, проброшенной в контейнер через `volumes`

## Структура проекта

```
app/
  main.py            приложение FastAPI, lifespan (инициализация БД, менеджер запусков)
  config.py          настройки из переменных окружения
  database.py        движок и сессии SQLAlchemy
  models.py          ORM-модели (таблицы)
  schemas.py         Pydantic-схемы API
  security.py        хэширование паролей, токены
  dependencies.py    зависимости FastAPI (сессия, текущий пользователь)
  repositories/      паттерн «Репозиторий» (users, tokens, task_types, runs, results)
  routers/           маршруты: auth, task_types, runs
  services/          run_service (создание запуска, результаты),
                     run_manager (очередь и процессы), run_worker (код процесса),
                     task_catalog (синхронизация типов задач с БД)
  tasks/             типы задач: base, busy_wait, tsp_annealing
scripts/seed_db.py   первичное заполнение БД
client/demo_client.py  интерактивный клиент-демонстрация (запуск на хосте)
tests/               pytest
Dockerfile, docker-compose.yaml, requirements.txt
```

## Таблицы БД

| Таблица | Назначение |
|---|---|
| `users` | пользователи (пароль хранится в виде PBKDF2-хэша) |
| `auth_tokens` | токены (хранится SHA-256 хэш, срок действия, признак отзыва) |
| `task_types` | типы задач + JSON-схемы параметров и результата |
| `runs` | запуски: пользователь, тип, параметры, статус, прогресс, ошибка, времена |
| `results` | результат запуска (JSON) |
| `result_files` | файлы результата (путь относительно `data/`) |

## Запуск в Docker

```bash
docker compose up --build
```

Сервис: <http://localhost:8000>, документация Swagger: <http://localhost:8000/docs>.
При старте контейнер выполняет `python -m scripts.seed_db` (создаёт таблицы,
типы задач и пользователей), затем запускает API.
Папка `./data` на хосте смонтирована в `/app/data` контейнера: там лежат `app.db`
и файлы результатов `data/results/<id запуска>/...`.

Пользователи по умолчанию: `alice / alice-pass`, `bob / bob-pass`, `demo / demo`
(можно задать свои переменной `SEED_USERS="логин:пароль,логин:пароль"`).

## Запуск без Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m scripts.seed_db
uvicorn app.main:app --port 8000
```

## Демонстрационный клиент

Работает на хосте и обращается к сервису в контейнере:

```bash
pip install -r client/requirements.txt
python client/demo_client.py              # интерактивное меню
python client/demo_client.py --demo --user alice --password alice-pass   # готовый сценарий
```

Меню: вход, список типов задач, запуск `busy_wait` / `tsp_annealing`
(без ожидания, id запоминаются), статусы запущенных задач, результаты
завершённых (для файлов выводятся путь в контейнере и на хосте), скачивание файлов.
Параметры: `--url` (по умолчанию `http://localhost:8000`), `--data-dir` (папка `data` на хосте).

## API

| Метод и путь | Описание |
|---|---|
| `POST /auth/login` | `{"username","password"}` → токен и срок действия |
| `POST /auth/logout` | отозвать текущий токен |
| `GET /task-types`, `GET /task-types/{name}` | типы задач, схемы параметров и результатов |
| `POST /runs` | `{"task_type","params"}` → 202, id запуска (запуск в фоне) |
| `GET /runs?status=&limit=&offset=` | свои запуски со статусами |
| `GET /runs/{id}` | статус, прогресс, параметры |
| `GET /runs/{id}/result` | результат или описание ошибки (409, если ещё считается) |
| `GET /runs/{id}/files/{file_id}` | скачать файл результата |
| `GET /health` | проверка работоспособности |

Все маршруты, кроме `/auth/login` и `/health`, требуют действующий токен.
Пользователь видит только свои запуски и результаты (чужие — 404).
Статусы: `pending` → `running` → `succeeded` | `failed`.

Пример:

```bash
TOKEN=$(curl -s localhost:8000/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"alice-pass"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s localhost:8000/runs -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"task_type":"busy_wait","params":{"duration_seconds":5}}'
curl -s localhost:8000/runs/1 -H "Authorization: Bearer $TOKEN"
curl -s localhost:8000/runs/1/result -H "Authorization: Bearer $TOKEN"
```

## Типы задач

Каждая задача — класс `BaseTask` с тремя элементами: схема параметров (Pydantic),
решатель `run()` и схема результата (Pydantic). Новая задача добавляется
созданием класса в `app/tasks/` и регистрацией в `app/tasks/__init__.py`.

1. **`busy_wait`** — бесполезные вычисления в течение `duration_seconds` секунд
   (тестовая задача; `fail_at_end=true` завершает её ошибкой). Файл: `report.txt`.
2. **`tsp_annealing`** — задача коммивояжёра методом имитации отжига (2-opt):
   `n_cities`, `iterations`, `seed`. При параметрах по умолчанию выполняется
   около 7–12 секунд. Файлы: `tour.svg` (рисунок маршрута), `tour.csv`.

## Фоновое выполнение

`RunManager` держит очередь и поток-диспетчер; каждый запуск выполняется в
отдельном процессе (`multiprocessing`, режим `spawn`), который сам пишет статус,
прогресс, результат и файлы в БД. Одновременно работает не более
`MAX_PARALLEL_RUNS` (по умолчанию 8) процессов, остальные ждут в очереди; сам
запрос `POST /runs` возвращается мгновенно. После перезапуска сервиса
незавершённые запуски помечаются как `failed`.

## Переменные окружения

| Переменная | По умолчанию | Смысл |
|---|---|---|
| `DATA_DIR` | `./data` (в контейнере `/app/data`) | БД и файлы результатов |
| `DATABASE_URL` | `sqlite:///<DATA_DIR>/app.db` | строка подключения |
| `TOKEN_TTL_SECONDS` | `3600` | срок жизни токена |
| `MAX_PARALLEL_RUNS` | `8` | число параллельных процессов |
| `SEED_USERS` | `alice:alice-pass,bob:bob-pass,demo:demo` | пользователи для seed |

## Тесты и стиль

```bash
pip install -r requirements-dev.txt
pytest -q
flake8 .
```

Код оформлен по PEP 8, у всех модулей, классов, функций и методов есть docstring.
