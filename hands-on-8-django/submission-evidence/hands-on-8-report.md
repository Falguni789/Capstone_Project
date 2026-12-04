# NetPulse Django: Hands-on 8 Evidence

## Independent project

This project is isolated in `hands-on-8-django/` with its own Django 6.1.4 virtual environment, migrations, and `db.sqlite3`. The root FastAPI `netpulse.db` was not used. Before seeding, the Django database had 0 devices and 0 superusers.

## Seed results

First `python manage.py seed_devices` run:

```text
Created: 15; existing: 0; current total: 15
```

Second run:

```text
Created: 0; existing: 15; current total: 15
```

The resulting fresh-database dashboard is 15 total, 11 online, 4 offline, and 5 distinct locations. The data contains exactly five routers, five switches, and five servers. Seed tests also verify that pre-existing rows and customized matching IDs remain unchanged.

## Validation

- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py showmigrations devices`: `0001_initial` applied.
- `python manage.py test devices`: 14 tests pass (model, Admin configuration/changelist, dashboard, filters, empty state, and seed behavior).
- The Admin changelist test uses only an ephemeral test database and an unusable-password test superuser. The local database has no superuser; create one interactively with `python manage.py createsuperuser` to sign in to Admin.

## Screenshots

- `01-dashboard-seeded.png`: desktop overview with 15 / 11 / 4 / 5 totals.
- `02-inventory-search-filter.png`: Chennai + Router + Online combined filter result.
- `03-admin-login.png`: actual Django Admin sign-in.
- `04-dashboard-mobile.png`: responsive mobile dashboard.
- `05-add-device-admin-login.png`: Add Device Admin authentication redirect.
- `06-seed-and-test-results.png`: seed repeatability and Django checks/tests summary.
- `07-admin-changelist-test-db.png`: actual Django Admin Device changelist with 15 rows, filters, search, and Add action; rendered from a disposable test database.

The Add Device link reverses to `/admin/devices/device/add/`; unauthenticated visitors are redirected to the Admin login. No credentials were generated or stored by the agent.