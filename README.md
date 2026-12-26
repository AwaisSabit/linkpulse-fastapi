# LinkPulse

A small, honest uptime monitor API built with FastAPI. Register HTTP
targets, run checks on demand, and read back check history, downtime
incidents, uptime percentages, and an overall status summary.

Built as part of a 30-day portfolio challenge, Nov–Dec 2026.

## Features

- **Monitors** — create, list, update, and delete monitored targets with
  a name (unique), URL, method (`GET` or `HEAD`), expected status codes,
  check interval, timeout, enabled flag, and tags. List supports
  `enabled`, `tag`, and `q` (search name or URL) filters plus
  `limit`/`offset` pagination.
- **Checks on demand** — `POST /monitors/{id}/check` requests the URL
  with httpx and records timestamp, up/down status, HTTP status code,
  response time in milliseconds, and a classified error
  (`timeout`, `dns`, `connection`, `network`, `unexpected_status`).
  `POST /monitors/check-all` checks every enabled monitor, ready to be
  called from cron.
- **History** — `GET /monitors/{id}/checks` with `status`, `limit`, and
  `offset` parameters, plus `GET /monitors/{id}/checks/latest`.
- **Statistics** — `GET /monitors/{id}/stats?window=24h|7d|30d|all`
  returns current status, check counts, uptime percentage, average
  response time, last checked time, and consecutive failures.
- **Status summary** — `GET /status` (alias `GET /summary`) returns
  total/enabled monitors, up/down/unknown counts, open incident count,
  and an overall state: `operational`, `degraded`, `down`, or `unknown`.
- **Incidents** — a failing check opens an incident, repeated failures
  extend it, and the next success closes it with a duration. List them
  with `GET /incidents?state=open|closed|all` or per monitor with
  `GET /monitors/{id}/incidents`.
- **Optional API key** — set `LINKPULSE_API_KEY` and write endpoints
  require a matching `X-API-Key` header. Reads stay open. With no key
  set, writes are open for local use.
- **Health and docs** — `GET /health`, interactive OpenAPI docs at
  `/docs`, schema at `/openapi.json`.
- Consistent errors: `404` for a missing monitor, `409` for a duplicate
  name, `422` for invalid input, `401` for a missing or wrong API key.

## Stack

- Python 3.11+ (developed on 3.12)
- FastAPI + Pydantic v2, served by Uvicorn
- SQLAlchemy 2.x with SQLite storage
- httpx for outbound checks (and `httpx.MockTransport` in tests)
- pytest with FastAPI `TestClient`

## Setup and run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Optional: seed generic sample monitors (safe to run more than once)
.venv/bin/python -m scripts.seed

# Start the API
.venv/bin/uvicorn app.main:app --port 8000
```

Then open <http://127.0.0.1:8000/docs>.

Configuration is read from environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `LINKPULSE_DATABASE_URL` | `sqlite:///./linkpulse.db` | SQLAlchemy database URL |
| `LINKPULSE_API_KEY` | unset (writes open) | Require `X-API-Key` on writes |

## Example calls

```bash
# Create a monitor
curl -X POST http://127.0.0.1:8000/monitors \
  -H "Content-Type: application/json" \
  -d '{"name":"Example homepage","url":"https://example.com/","tags":["demo"]}'

# Check it now
curl -X POST http://127.0.0.1:8000/monitors/1/check

# Check every enabled monitor (call this from cron)
curl -X POST http://127.0.0.1:8000/monitors/check-all

# History, statistics, overall status, open incidents
curl "http://127.0.0.1:8000/monitors/1/checks?limit=10"
curl "http://127.0.0.1:8000/monitors/1/stats?window=7d"
curl http://127.0.0.1:8000/status
curl "http://127.0.0.1:8000/incidents?state=open"
```

More examples live in `examples/curl-examples.sh`. The stored
`interval_seconds` documents how often a monitor should be checked; an
external scheduler decides when to call the check endpoints, for
example a cron entry hitting `POST /monitors/check-all` every few
minutes.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

The suite covers CRUD, validation, check success and failure modes,
error classification, history and pagination, uptime statistics,
incident open/close behaviour, API-key modes, the status summary, and
the seed script. All outbound HTTP in tests goes through
`httpx.MockTransport`, so the suite never touches the real network.

## Project layout

```text
app/
  main.py          application factory, health and root routes
  config.py        environment settings
  database.py      engine and session helpers
  models.py        Monitor, CheckResult, Incident
  schemas.py       Pydantic request/response models and validation
  security.py      optional X-API-Key protection for writes
  routers/         monitors, checks, summary, incidents
  services/        checker, recording (incidents), stats
scripts/seed.py    generic sample monitors
examples/          curl examples
tests/             pytest suite (mocked transport only)
```

## Honest limits

- **No built-in scheduler.** Checks run only when an endpoint is
  called. `interval_seconds` is stored configuration, not an active
  timer; drive checks from cron or your own scheduler.
- **SQLite, single instance.** Tables are created with SQLAlchemy
  `create_all` at startup; there are no migrations. Changing the schema
  means starting from a fresh database file. Concurrent check-all runs
  from several processes are not coordinated.
- **No alerting.** There is no email, webhook, or chat notification
  when a monitor goes down. Poll `/status` or `/incidents?state=open`
  from your own tooling.
- **SSRF caution.** LinkPulse fetches URLs that callers supply. Run it
  in a trusted or local environment, set `LINKPULSE_API_KEY` before
  exposing writes, and do not point it at internal services you do not
  intend to probe.
- **Simple error classification.** DNS, timeout, and connection
  failures are separated by exception type and message hints; unusual
  network failures may land in the generic `network` bucket.
- Response time measures the full request as seen by httpx, including
  redirects, which are followed.

## License

MIT. See `LICENSE`.
