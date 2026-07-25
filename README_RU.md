# Riot Match Stats API

Асинхронный backend-сервис для сбора, хранения и предоставления статистики игроков League of Legends через Riot Games API.

Сервис находит игрока по Riot ID, в фоновом режиме синхронизирует профиль, ranked-информацию и последние матчи, сохраняет данные в PostgreSQL и предоставляет read-only API для получения статистики.

---

## Возможности

- Поиск игрока по Riot ID (`gameName#tagLine`)
- Получение профиля и ranked-информации
- Получение последних матчей с пагинацией
- Получение агрегированной статистики по чемпионам
- Асинхронная синхронизация игрока через отдельный worker
- Очередь задач синхронизации на PostgreSQL
- Отслеживание статуса задач
- Пропуск уже сохранённых матчей
- Повторные попытки при rate-limit, серверных, сетевых ошибках и timeout
- Автоматическое применение Alembic-миграций при запуске Docker Compose
- Swagger/OpenAPI-документация

---

## Технологии

- Python 3.12
- FastAPI
- SQLAlchemy 2.x Async
- PostgreSQL 16
- Alembic
- Pydantic v2
- HTTPX
- Docker
- Docker Compose

---

## Архитектура

Проект разделён на отдельные слои с понятной ответственностью.

### API Layer

FastAPI-роутеры принимают HTTP-запросы, валидируют данные и формируют HTTP-ответы.

Публичные endpoints читают данные только из PostgreSQL. Административный endpoint обновления не обращается к Riot API напрямую: он создаёт задачу синхронизации и возвращает `202 Accepted`.

### Background Worker

Отдельный worker-процесс периодически ищет в PostgreSQL ожидающие задачи синхронизации.

Для каждой задачи worker:

1. устанавливает статус `running`;
2. вызывает сервис синхронизации;
3. получает данные из Riot API;
4. сохраняет данные в PostgreSQL;
5. устанавливает статус `completed` или `failed`.

Worker переиспользует один `RiotClient` и один внутренний `httpx.AsyncClient` в течение жизни процесса.

### Service Layer

`PlayerSyncService` содержит сценарий синхронизации:

- преобразование Riot ID в PUUID;
- получение Summoner-профиля;
- получение ranked-информации;
- получение идентификаторов последних матчей;
- проверка уже сохранённых матчей;
- загрузка и сохранение только новых матчей.

### Repository Layer

Репозитории изолируют доступ к PostgreSQL через SQLAlchemy:

- `PlayerRepository`
- `MatchRepository`
- `SyncJobRepository`

Они содержат запросы и операции сохранения, но не зависят от HTTP.

### Riot Client

`RiotClient` изолирует взаимодействие с Riot Games API:

- авторизацию через `X-Riot-Token`;
- platform и regional routing;
- URL-кодирование Riot ID;
- повторные попытки;
- обработку `Retry-After` для HTTP `429`;
- exponential backoff для HTTP `5xx`;
- обработку timeout и сетевых ошибок;
- ограничение параллельных запросов через `asyncio.Semaphore`.

---

## Структура проекта

```text
app/
├── api/
│   └── routers/
│       ├── admin.py
│       └── players.py
├── clients/
│   └── riot.py
├── core/
│   └── config.py
├── db/
│   ├── base.py
│   └── session.py
├── models/
│   ├── match.py
│   ├── player.py
│   ├── player_match.py
│   ├── ranked_entry.py
│   └── sync_job.py
├── repositories/
│   ├── match.py
│   ├── player.py
│   └── sync_job.py
├── schemas/
│   ├── champion_stats.py
│   ├── match.py
│   ├── player.py
│   ├── ranked_entry.py
│   └── refresh.py
├── services/
│   └── player_sync.py
├── main.py
└── worker.py

alembic/
docker-compose.yml
Dockerfile
alembic.ini
requirements.txt
.env.example
.gitignore
.dockerignore
```

---

## Схема данных

### `players`

Хранит профиль игрока.

Основные поля:

- внутренний целочисленный primary key;
- уникальный PUUID;
- game name;
- tag line;
- summoner level;
- profile icon ID;
- даты создания и обновления.

PUUID используется как стабильный доменный идентификатор, поскольку Riot ID может измениться.

### `ranked_entries`

Хранит информацию о рейтинговых очередях:

- queue type;
- tier;
- rank;
- league points;
- wins;
- losses.

### `matches`

Хранит общую информацию о матчах:

- Riot Match ID;
- Queue ID;
- время создания;
- продолжительность;
- patch;
- исходный ответ Riot в PostgreSQL `JSONB`.

### `player_matches`

Хранит статистику выбранного игрока в конкретном матче:

- champion;
- kills;
- deaths;
- assists;
- результат;
- team position.

Уникальное ограничение не позволяет дважды сохранить одну пару «игрок — матч».

### `sync_jobs`

Хранит фоновые задачи синхронизации.

Статусы:

```text
pending
running
completed
failed
```

Также сохраняются:

- Riot ID;
- queue ID;
- запрошенное количество матчей;
- количество попыток;
- количество новых сохранённых матчей;
- текст ошибки;
- время создания, запуска и завершения.

---

## Синхронизация игрока

Создание задачи:

```http
POST /admin/players/refresh
```

Пример запроса:

```json
{
  "game_name": "G2 SkewMond",
  "tag_line": "3327",
  "queue_id": 420,
  "match_count": 20
}
```

Пример ответа:

```http
202 Accepted
```

```json
{
  "id": 1,
  "game_name": "G2 SkewMond",
  "tag_line": "3327",
  "queue_id": 420,
  "match_count": 20,
  "status": "pending",
  "attempts": 0,
  "new_matches_saved": 0,
  "error": null,
  "created_at": "2000-01-12T00:33:14Z",
  "started_at": null,
  "finished_at": null
}
```

Проверка статуса задачи:

```http
GET /admin/sync-jobs/{job_id}
```

Алгоритм worker:

1. Riot ID -> PUUID
2. Получение Summoner-профиля
3. Получение ranked-информации
4. Получение идентификаторов последних матчей
5. Проверка Match ID в PostgreSQL
6. Загрузка деталей только новых матчей
7. Сохранение игрока и матчей
8. Обновление статуса задачи

Повторная синхронизация не создаёт дубликаты и не запрашивает детали матчей, которые уже находятся в PostgreSQL.

---

## Публичный API

### Поиск по Riot ID

```http
GET /players/search?game_name={game_name}&tag_line={tag_line}
```

Поиск выполняется без учёта регистра.

### Получение профиля

```http
GET /players/{puuid}
```

Возвращает профиль и ranked-информацию.

### Получение последних матчей

```http
GET /players/{puuid}/matches
```

Параметры:

```text
limit
offset
```

### Статистика по чемпионам

```http
GET /players/{puuid}/champions
```

Возвращает:

- количество игр;
- победы;
- поражения;
- win rate;
- средние kills;
- средние deaths;
- средние assists;
- KDA.

### Создание задачи синхронизации

```http
POST /admin/players/refresh
```

### Получение задачи синхронизации

```http
GET /admin/sync-jobs/{job_id}
```

### Health check

```http
GET /healthz
```

Пример:

```json
{
  "status": "ok",
  "app_name": "riot-match-stats-api",
  "env": "dev"
}
```

---

## Riot API Routing

Используются две группы Riot API-хостов.

### Regional Routing

Для:

- Account-V1
- Match-V5

Пример:

```text
europe.api.riotgames.com
```

### Platform Routing

Для:

- Summoner-V4
- League-V4

Пример:

```text
euw1.api.riotgames.com
```

---

## Обработка ошибок

### HTTP `401` / `403`

API key отсутствует, невалиден или истёк.

Повтор не выполняется.

### HTTP `404`

Ресурс Riot не найден.

Повтор не выполняется.

### HTTP `429`

Превышен лимит Riot API.

Клиент ожидает время из заголовка `Retry-After` и повторяет запрос.

### HTTP `5xx`

Временная ошибка Riot.

Запрос повторяется с exponential backoff.

### Сетевые ошибки и timeout

HTTPX timeout и request errors повторяются с exponential backoff, после чего преобразуются в прикладное исключение `RiotApiError`.

---

## Дата и время

Все даты хранятся в UTC.

В PostgreSQL используется timezone-aware тип:

```text
TIMESTAMPTZ
```

Значение Riot `gameCreation` преобразуется из Unix timestamp в миллисекундах в UTC `datetime`.

`gameDuration` хранится в секундах.

---

## Запуск проекта

### 1. Создать `.env`

```bash
cp .env.example .env
```

Для Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Указать Riot API key:

```env
RIOT_API_KEY=your_riot_api_key
```

Development API key можно получить в Riot Developer Portal:

```text
https://developer.riotgames.com/
```

### 2. Запустить проект

```bash
docker compose up --build
```

Docker Compose:

- запускает PostgreSQL;
- ожидает готовности базы;
- применяет Alembic-миграции;
- запускает FastAPI API;
- запускает background worker.

### 3. Открыть документацию

```text
http://localhost:8000/docs
```

---

## Переменные окружения

Пример:

```env
APP_NAME=riot-match-stats-api
ENV=dev

POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=riot_match_stats

RIOT_API_KEY=your_riot_api_key
RIOT_PLATFORM_REGION=euw1
RIOT_REGIONAL_REGION=europe
```

Внутри приложения Riot API key представлен через Pydantic `SecretStr`, что снижает риск его случайного вывода в логах или debug-информации.

---

## Основные технические решения

- Публичные endpoints читают только PostgreSQL и не зависят от доступности Riot API.
- Синхронизация выполняется отдельным background worker.
- PostgreSQL используется как простая персистентная очередь задач.
- Статус синхронизации доступен через отдельный endpoint.
- Один `httpx.AsyncClient` переиспользуется в течение жизни worker-процесса.
- PUUID является стабильным доменным идентификатором, а integer используется как внутренний surrogate key.
- Перед загрузкой деталей матчей выполняется проверка существующих Match ID.
- Исходные ответы Riot сохраняются в `JSONB` для расширения и отладки.
- Синхронизация игрока, ranked-информации и матчей фиксируется одной транзакцией для сохранения целостного снимка данных.
- SQLAlchemy repositories изолируют persistence-логику.
- `PlayerSyncService` содержит сценарий синхронизации.
- HTTP-особенности Riot API изолированы в `RiotClient`.
- Все даты хранятся в UTC.
- Alembic управляет изменениями схемы БД.
- Docker Compose предоставляет локальное окружение, запускаемое одной командой.
