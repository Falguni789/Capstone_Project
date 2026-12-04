# Hands-on 7: Advanced SQLite Analytics

## Actual SQLite schema

- `devices`: `device_id`, `name`, `device_type`, `ip_address`, `status`
- `alerts`: `id`, `device_id`, `message`, `timestamp`
- `alerts.device_id` has no declared foreign key. Joins compare the UUID values directly.

## SQL concepts in the endpoint

- `AND`/`OR` constrain valid type/status pairs for grouped device metrics.
- `COUNT` and `GROUP BY device_type, status` produce the three stacked-bar categories.
- `LEFT OUTER JOIN` keeps all devices in `alert_counts_by_device`, including zero-alert devices.
- `INNER JOIN`, `GROUP BY`, and `HAVING COUNT(alerts.id) > 1` find repeat-alert devices.
- `ROW_NUMBER() OVER (PARTITION BY device_id ORDER BY timestamp DESC, id DESC)` in a subquery chooses the latest alert per device, with deterministic tie-breaking.
- `ORDER BY` sorts repeat counts and latest alerts for stable presentation.

## Query plan findings

`EXPLAIN QUERY PLAN` was run against the seeded local SQLite database:

- Left-join counts: scan devices using the primary-key index; search alerts using SQLite's automatic covering index on `device_id`.
- Repeated alerts: scan the four alert rows, look up devices by primary key, and use a temporary B-tree for grouping.
- Latest alerts: scan the four alert rows and use a temporary B-tree for the window ordering.

No permanent index was added. The alert table currently contains only four rows, and SQLite already creates an automatic lookup for the left join; a permanent index is not justified by this sample. Revisit the plan if alert volume grows.

## Demo records and recovery

Backup created before seeding: `/home/fverma615/netpulse-before-h7-demo-2026-12-04.db`. SQLite `PRAGMA integrity_check` returned `ok`; the backup contains 17 devices and 0 alerts.

The seed command was run twice. Both runs reported the same four IDs, leaving exactly four demo alerts and no duplicate rows:

| Alert ID | Device | Marked message |
| --- | --- | --- |
| 1 | Cisco-Core-Router-01 | `[NETPULSE-H7-DEMO] router link flap` |
| 2 | Cisco-Core-Router-01 | `[NETPULSE-H7-DEMO] router packet loss` |
| 3 | Cisco-Edge-Switch-01 | `[NETPULSE-H7-DEMO] switch uplink errors` |
| 4 | App-Server-01 | `[NETPULSE-H7-DEMO] server disk threshold` |

The database remains at 17 devices and has 4 alerts. Analytics reports 13 online, 4 offline, and one repeated-alert device: `Cisco-Core-Router-01` with 2 alerts. The latest-alert results are `App-Server-01`, `Cisco-Edge-Switch-01`, and `Cisco-Core-Router-01`, in descending timestamp order.

To remove only the demonstration rows, run `python scripts/seed_demo_alerts.py --cleanup`. Cleanup targets messages beginning with `[NETPULSE-H7-DEMO]`; it does not delete or update learner alerts or device rows. To restore the exact pre-seed database instead, stop the API and restore the backup file over `netpulse.db`.

## Evidence

- `21-hands-on-7-dashboard.png`: desktop dashboard with device distribution, repeat-alert summary, latest alerts, and inventory.
- `22-analytics-api-response.png`: formatted excerpt of the live `GET /analytics/devices` response.
- `23-mobile-analytics-dashboard.png`: responsive mobile dashboard.
- `24-validation-results.png`: backend tests, frontend build, diff check, and database integrity summary.
- `/openapi.json` includes the `/analytics/devices` operation and `DeviceAnalyticsResponse` schema. The interactive Swagger UI's external bundle timed out in this environment; the API itself and OpenAPI document were verified directly.

## Validation

- `.venv/bin/python -m pytest -q`: 40 passed, 1 pre-existing Starlette/httpx deprecation warning.
- `npm run build` in `frontend/`: successful with Vite 8.4.1.
- `git diff --check`: passed.
- SQLite `PRAGMA integrity_check`: `ok`; live counts are 17 devices and 4 alerts.