 is showing failed to load page# Device API

A small FastAPI modular monolith with route, service, repository, and event responsibilities. Device records and alerts are stored in SQLite at `netpulse.db` and persist across server restarts.

## Run NetPulse

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

API documentation is available at `http://127.0.0.1:8000/docs`.

`GET /devices` accepts `status`, `device_type`, case-insensitive name `search`,
`limit` (1-100), and `offset` (0 or greater). Results are sorted by device ID.
Without pagination parameters all matches are returned; an offset without a
limit uses the default page size of 50.

To add the 15 demo devices without replacing existing records, run
`python scripts/seed_devices.py` from the project root. Matching names or IP
addresses are skipped, so running it again is safe.

## Dashboard

With FastAPI running at `http://127.0.0.1:8000`, start the React dashboard in a
second terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL printed in the terminal. The development server proxies
`/devices` and `/analytics` to FastAPI; the dashboard reads the current SQLite
inventory and analytics.

## Advanced Analytics

`GET /analytics/devices` returns the device totals, online/offline counts by
device type, alert totals per device (including devices with no alerts),
repeated-alert devices, and the latest alert for each device. The SQLite schema
uses `devices(device_id, name, device_type, ip_address, status)` and
`alerts(id, device_id, message, timestamp)`. `alerts.device_id` is not declared
as a foreign key, so analytics joins on the UUID explicitly and uses an outer
join where devices without alerts must remain visible.

The grouped device query combines AND/OR predicates with `COUNT` and `GROUP BY`.
Alert counts use a `LEFT OUTER JOIN`; repeat offenders use an `INNER JOIN`,
`GROUP BY`, and `HAVING COUNT(alerts.id) > 1`. A `ROW_NUMBER()` subquery chooses
each device's latest alert, ordered by timestamp and alert ID for deterministic
ties. Query plans are documented in
`submission-evidence/hands-on-7-report.md`. No permanent alert index is added
for the current 17-device, 4-alert sample; SQLite already selects an automatic
lookup index for the left join.

To seed four repeatable Hands-on 7 demonstration alerts for the existing
`Cisco-Core-Router-01`, `Cisco-Edge-Switch-01`, and `App-Server-01` records, run
`python scripts/seed_demo_alerts.py`. Every row is marked
`[NETPULSE-H7-DEMO]`; rerunning the command does not duplicate rows. Remove only
these marked alerts with `python scripts/seed_demo_alerts.py --cleanup`.
Back up `netpulse.db` before running either write command.

## Request IDs and Logs

Each HTTP response includes `X-Request-ID`. A caller may provide a 1-64 character value containing only letters, numbers, underscores, or hyphens; otherwise NetPulse generates a UUID hex value. `request_id` correlates events from one HTTP request. `device_id` identifies a persisted device and may appear in multiple requests.

Application events are one JSON object per line. A status transition can produce records like:

```json
{"device_id":"d2b8d6f0-75d8-4dd3-a63b-c5dcd8138dd0","previous_status":"online","status":"offline","event":"device_status_changed","request_id":"lab-trace-401","level":"info","logger":"app.services.device_service","timestamp":"2026-11-30T10:20:50.395978Z"}
{"device_id":"d2b8d6f0-75d8-4dd3-a63b-c5dcd8138dd0","event":"offline_alert_created","request_id":"lab-trace-401","level":"info","logger":"app.services.device_service","timestamp":"2026-11-30T10:20:50.396271Z"}
{"request_id":"lab-trace-401","method":"PATCH","path":"/devices/{device_id}/status","status_code":200,"duration_ms":33.27,"event":"request_completed","level":"info","logger":"app.main","timestamp":"2026-11-30T10:20:50.424962Z"}
```

In this runtime check, device `d2b8d6f0-75d8-4dd3-a63b-c5dcd8138dd0` moved from online to offline under `lab-trace-401`, and the response returned the same request ID. The persisted alert count increased from two to three. Repeating the offline update with `lab-trace-402` left the count at three.

`INFO` records successful registration and status workflows plus every completed request. `WARNING` records handled 404 and 409 domain errors. `ERROR` records unexpected exceptions with their type and traceback; the HTTP error response does not expose exception details.

The redaction processor masks top-level fields named `password`, `token`, `api_key`, `authorization`, or `secret`, regardless of case. This is a last-resort safety net, not permission to log secrets. Do not log whole request bodies, credentials, connection URLs, personal data, or nested sensitive structures.

## ASGI and WSGI

FastAPI and Uvicorn serve the API through ASGI. Persistence currently uses synchronous SQLAlchemy sessions and repositories. FastAPI runs synchronous `def` route handlers in its worker thread pool, which keeps blocking database calls off the event loop; avoid adding synchronous database work directly to `async def` handlers. This keeps the current repository and transaction model simple, while an async SQLAlchemy migration may be useful if database concurrency becomes a bottleneck.

## Test

```bash
python -m pytest -q
```
