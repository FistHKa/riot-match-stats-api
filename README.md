# Riot Match Stats API

Asynchronous backend service for collecting, storing, and exposing League of Legends player statistics through the Riot Games API.

The service resolves a player by Riot ID, synchronizes the player profile, ranked entries, and recent matches in the background, stores the data in PostgreSQL, and exposes a read-only API for retrieving statistics.

---

## Features

- Search for a player by Riot ID (`gameName#tagLine`)
- Retrieve a player profile and ranked information
- Retrieve recent matches with pagination
- Retrieve aggregated champion statistics
- Asynchronous player synchronization through a background worker
- PostgreSQL-backed synchronization job queue
- Synchronization job status tracking
- Deduplication of already stored matches
- Retry handling for Riot API rate-limit, server, timeout, and network errors
- Automatic Alembic migrations on Docker Compose startup
- Swagger/OpenAPI documentation

---

## Technology Stack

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

## Architecture

The project is split into focused layers:

### API Layer

FastAPI routers receive HTTP requests, validate input, and return HTTP responses.

Public player endpoints read data only from PostgreSQL. The administrative refresh endpoint does not call Riot API directly. It creates a synchronization job and returns `202 Accepted`.

### Background Worker

A separate worker process polls PostgreSQL for pending synchronization jobs.

For each job, it:

1. marks the job as `running`;
2. calls the synchronization service;
3. retrieves data from Riot API;
4. stores the synchronized data in PostgreSQL;
5. marks the job as `completed` or `failed`.

The worker reuses one `RiotClient` and its underlying `httpx.AsyncClient` during the process lifetime.

### Service Layer

`PlayerSyncService` contains the synchronization workflow:

- resolve Riot ID to PUUID;
- retrieve the Summoner profile;
- retrieve ranked entries;
- retrieve recent match IDs;
- skip matches already stored in PostgreSQL;
- retrieve and store only new match details.

### Repository Layer

Repositories isolate database access through SQLAlchemy:

- `PlayerRepository`
- `MatchRepository`
- `SyncJobRepository`

They contain query and persistence logic without HTTP-specific behavior.

### Riot Client

`RiotClient` isolates communication with Riot Games API:

- authentication through `X-Riot-Token`;
- platform and regional routing;
- URL encoding for Riot IDs;
- retry handling;
- `Retry-After` support for HTTP `429`;
- exponential backoff for HTTP `5xx`;
- timeout and network error handling;
- concurrency control through `asyncio.Semaphore`.

---

## Project Structure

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

## Database Model

### `players`

Stores the player profile.

Important fields:

- internal integer primary key;
- unique PUUID;
- game name;
- tag line;
- summoner level;
- profile icon ID;
- creation and update timestamps.

PUUID is used as the stable domain identifier because Riot ID can change.

### `ranked_entries`

Stores ranked queue information for a player, including:

- queue type;
- tier;
- rank;
- league points;
- wins;
- losses.

### `matches`

Stores general match information:

- Riot Match ID;
- queue ID;
- game creation time;
- game duration;
- patch;
- raw Riot response in PostgreSQL `JSONB`.

### `player_matches`

Stores the selected player's statistics in a match:

- champion;
- kills;
- deaths;
- assists;
- result;
- team position.

A unique constraint prevents the same player-match pair from being stored twice.

### `sync_jobs`

Stores background synchronization jobs.

Available statuses:

```text
pending
running
completed
failed
```

The table also stores:

- Riot ID;
- queue ID;
- requested match count;
- number of attempts;
- number of newly saved matches;
- error message;
- creation, start, and finish timestamps.

---

## Synchronization Workflow

Create a synchronization job:

```http
POST /admin/players/refresh
```

Example request:

```json
{
  "game_name": "G2 SkewMond",
  "tag_line": "3327",
  "queue_id": 420,
  "match_count": 20
}
```

Example response:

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

Check job status:

```http
GET /admin/sync-jobs/{job_id}
```

The worker processes jobs using the following flow:

1. Riot ID -> PUUID
2. Summoner profile retrieval
3. Ranked entries retrieval
4. Recent match ID retrieval
5. Existing Match ID lookup in PostgreSQL
6. New match details retrieval
7. Player and match persistence
8. Job status update

Repeated synchronization does not duplicate stored matches and does not request details for Match IDs already present in PostgreSQL.

---

## Public API

### Search by Riot ID

```http
GET /players/search?game_name={game_name}&tag_line={tag_line}
```

Search is case-insensitive.

### Get player profile

```http
GET /players/{puuid}
```

Returns the player profile and ranked entries.

### Get recent matches

```http
GET /players/{puuid}/matches
```

Query parameters:

```text
limit
offset
```

### Get champion statistics

```http
GET /players/{puuid}/champions
```

Returns:

- games;
- wins;
- losses;
- win rate;
- average kills;
- average deaths;
- average assists;
- KDA.

### Create synchronization job

```http
POST /admin/players/refresh
```

### Get synchronization job

```http
GET /admin/sync-jobs/{job_id}
```

### Health check

```http
GET /healthz
```

Example response:

```json
{
  "status": "ok",
  "app_name": "riot-match-stats-api",
  "env": "dev"
}
```

---

## Riot API Routing

The service uses two Riot API routing groups.

### Regional Routing

Used for:

- Account-V1
- Match-V5

Example:

```text
europe.api.riotgames.com
```

### Platform Routing

Used for:

- Summoner-V4
- League-V4

Example:

```text
euw1.api.riotgames.com
```

---

## Error Handling

### HTTP `401` / `403`

The API key is missing, invalid, or expired.

The request is not retried.

### HTTP `404`

The requested Riot resource does not exist.

The request is not retried.

### HTTP `429`

The Riot API rate limit was exceeded.

The client waits for the value from the `Retry-After` response header before retrying.

### HTTP `5xx`

Temporary Riot server error.

The client retries the request with exponential backoff.

### Network and timeout errors

HTTPX timeout and request errors are retried with exponential backoff and then converted to application-level `RiotApiError` exceptions.

---

## Date and Time Handling

All timestamps are stored in UTC.

PostgreSQL uses timezone-aware timestamps:

```text
TIMESTAMPTZ
```

Riot `gameCreation` values are converted from Unix milliseconds to timezone-aware UTC `datetime`.

`gameDuration` is stored in seconds.

---

## Running the Project

### 1. Create the environment file

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Set your Riot API key:

```env
RIOT_API_KEY=your_riot_api_key
```

A development Riot API key can be obtained from the Riot Developer Portal:

```text
https://developer.riotgames.com/
```

### 2. Start the application

```bash
docker compose up --build
```

Docker Compose will:

- start PostgreSQL;
- wait until the database is healthy;
- apply Alembic migrations;
- start the FastAPI API;
- start the background worker.

### 3. Open API documentation

```text
http://localhost:8000/docs
```

---

## Environment Variables

Example:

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

The Riot API key is represented as Pydantic `SecretStr` inside the application to reduce accidental exposure in logs or debug output.

---

## Technical Decisions

- Public endpoints read only from PostgreSQL and do not depend on Riot API availability.
- Player synchronization is executed by a separate background worker.
- PostgreSQL is used as a lightweight persistent job queue.
- Synchronization state is exposed through a dedicated job-status endpoint.
- One `httpx.AsyncClient` is reused during the worker process lifetime.
- PUUID is the stable domain identifier, while an integer surrogate key is used internally by the database.
- Existing Match IDs are queried before requesting match details.
- Raw Riot responses are stored in `JSONB` for future extension and debugging.
- Player, ranked, and match synchronization is committed as one transaction to preserve a fully consistent snapshot.
- SQLAlchemy repositories isolate persistence logic.
- `PlayerSyncService` contains the synchronization use case.
- Riot-specific HTTP behavior is isolated in `RiotClient`.
- All timestamps are stored in UTC.
- Alembic manages database schema changes.
- Docker Compose provides a one-command local environment.
