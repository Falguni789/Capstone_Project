# NetPulse Django

An independent Django implementation of the NetPulse device-monitoring scenario. This subproject has its own virtual environment, migrations, and `db.sqlite3`; it does not use the FastAPI/React application or its `netpulse.db`.

## Project and app

`netpulse_django` is the project: it holds global settings and root URL routing. `devices` is the app: it owns the Device model, Admin configuration, views, templates, and tests.

## Setup

```bash
cd hands-on-8-django
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py runserver 127.0.0.1:8085
```

PowerShell activation: `\.venv\Scripts\Activate.ps1`. The Django project root for these commands is this directory.

For deployment, set a private `DJANGO_SECRET_KEY`; the checked-in fallback is only for local practice. Never commit `.env` files or admin credentials.

## Migrations and Admin

After changing a model, run `python manage.py makemigrations` and `python manage.py migrate`. Check migration state with `python manage.py makemigrations --check --dry-run` and `python manage.py showmigrations devices`.

Create your own admin account interactively with `python manage.py createsuperuser`, then sign in at `/admin/`. Credentials are not supplied or stored in this project. The Device admin provides add, change, and delete CRUD; search by ID/name/IP; type/status filters; and ID ordering.

## Django ORM and MTV

The dashboard uses `Device.objects.count()`, filtered counts, `values('location').distinct().count()`, and an ordered inventory queryset. GET filters are composed server-side and never modify rows.

MTV request flow: browser request -> URL pattern -> view -> Device model/ORM -> independent SQLite database -> Django template -> HTML response in the browser.

Try the ORM in `python manage.py shell`:

```python
from devices.models import Device

Device.objects.all()
Device.objects.count()
Device.objects.filter(status=Device.Status.ONLINE)
Device.objects.filter(device_type=Device.DeviceType.ROUTER)
Device.objects.filter(location='Chennai')
Device.objects.filter(device_name__icontains='router')
```

Each queryset represents a SQL operation: `all()` selects rows, `count()` counts them, `filter()` adds a `WHERE` condition, and `__icontains` performs a case-insensitive substring match.

## Seed practice devices

Run `python manage.py seed_devices` to add 15 predefined devices using `get_or_create(device_id=..., defaults=...)`. The command does not overwrite existing rows. Run it again safely; the second run inserts 0 devices. On a fresh database the expected totals are 15 devices, 11 online, 4 offline, 5 routers, 5 switches, 5 servers, and 5 locations. Existing learner records remain and contribute to actual dashboard totals.

## Routes and evidence

- `/`: live dashboard totals.
- `/devices/`: inventory with server-side search by name, ID, IP, and location, plus type/status filters.
- `/admin/`: Django Admin CRUD. The dashboard's Add Device links to the reversed Admin add route.

Evidence screenshots and command results are in `submission-evidence/`; see `submission-evidence/hands-on-8-report.md`. The Admin login and Add Device authentication redirect are captured. Creating a superuser is an interactive local step; after `python manage.py createsuperuser`, sign in to see the Device changelist and CRUD controls. Do not share or commit those credentials.

## Tests

```bash
python manage.py test devices
```