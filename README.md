# SMEC — Smart Energy Monitoring and Control System

Django project for monitoring and controlling electricity consumption.

> **Status:** foundation, locations, machines, IoT devices, monitoring, simulator, notifications, and physical device integration (HTTP, MQTT, Modbus TCP), live charts over WebSocket, and energy totals with data retention. Django configuration, MySQL, four-language setup
> (Tetun default), language switcher, Bootstrap 4 layout based on the owner's template,
> login, locations/buildings, machines, IoT devices, monitoring, simulator, notifications, physical device integration, live charts, and energy totals. AI and reports are not built yet. See `docs/DEVELOPMENT_PROGRESS.md`.

## Production

See `docs/PRODUCTION.md` for Gunicorn, Nginx, HTTPS, environment variables, and how devices send readings.

## Project structure

```
smec/          project settings and root URLs
users/         custom user (role, preferred language), login, password change
main/          layout, navbar, home, error pages, language switcher, middleware
locations/     locations and buildings (CRUD, search, validation)
machines/      machines per building: type, power, status, technicians
iot/           IoT devices and sensors; device keys stored as hashes
monitoring/    readings API for devices, monitoring pages, chart data, CSV export
simulator/     simulated device that sends readings through the real device API
notifications/ in-app notifications, navbar bell, offline device check
  templates/main/   layout.html, navbar.html, language_switcher.html
  templates/home/   home.html, 403.html, 404.html, 500.html
  static/main/      Bootstrap 4, jQuery, Font Awesome 4, logo, main.css, app.js
locale/        translation catalogs (tet, id, en, pt)
docs/          project documentation
```

Frontend: Bootstrap 4 (owner decision), jQuery, Font Awesome 4.7.

## Requirements

- Python 3.12 or newer (tested with Python 3.13)
- MySQL 8.x (tested with MariaDB 10.11, which uses the MySQL protocol)
- GNU gettext tools (required for `makemessages` and `compilemessages`)
- Dependencies in `requirements.txt`

## Setup (Linux / macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then edit .env; never commit it
python manage.py migrate
python manage.py runserver
```

Create the database first (run as a MySQL administrator):

```sql
CREATE DATABASE smec CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'smec'@'localhost' IDENTIFIED BY 'choose-a-strong-password';
GRANT ALL PRIVILEGES ON smec.* TO 'smec'@'localhost';
```

Django's test runner creates `test_smec`, so the user also needs rights on test databases.

## Setup (Windows)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py runserver
```

`mysqlclient` needs MySQL client headers on Windows. Install the MySQL Connector/C
or a prebuilt wheel if `pip install` fails.

### Installing GNU gettext on Windows

Only needed to regenerate translations (`makemessages`, `compilemessages`). The
compiled `.mo` files are committed, so running the project does not need gettext.

1. Download the "gettext-tools" or "gettext-iconv-windows" build from
   <https://mlocati.github.io/articles/gettext-iconv-windows.html>.
2. Extract it and add its `bin` folder to `PATH`.
3. Open a new terminal and check: `msgfmt --version`.

## Languages

| Order | Language | Code | Notes |
|-------|----------|------|-------|
| 1 (default) | Tetun INL | `tet` | Draft translations; native-speaker review pending |
| 2 | Bahasa Indonesia | `id` | |
| 3 | English | `en` | Source language for message IDs |
| 4 | Português | `pt` | |

- Default timezone: `Asia/Dili`. Default currency: `USD`.
- First-time visitors see Tetun regardless of browser language.
- The choice is stored in the `django_language` cookie and, for logged-in users, in
  the account's `preferred_language` field.

Terminology is in `docs/TRANSLATION_GLOSSARY.md`.

## Translation workflow

```bash
python manage.py makemessages -l tet
python manage.py makemessages -l id
python manage.py makemessages -l en
python manage.py makemessages -l pt

python manage.py makemessages -d djangojs -l tet
python manage.py makemessages -d djangojs -l id
python manage.py makemessages -d djangojs -l en
python manage.py makemessages -d djangojs -l pt

python manage.py compilemessages
```

`makemessages` excludes `.venv`, `staticfiles`, and `static/vendor` when you pass
`--ignore`. Example:
`python manage.py makemessages -l tet --ignore=".venv/*" --ignore="staticfiles/*" --ignore="static/vendor/*"`

After translating, commit the `.po` and `.mo` files together.

## Tests

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test main users
```

Tests use MySQL, not SQLite, so MySQL-specific behavior is exercised.

```bash
python manage.py test main users
```

## Security notes

- `DJANGO_DEBUG` must be `False` in production.
- `DJANGO_SECRET_KEY` is required when `DJANGO_DEBUG` is `False`.
- Set `DJANGO_SECURE_COOKIES=True` (default) and serve the site over HTTPS.
- Raise `DJANGO_HSTS_SECONDS` only after HTTPS works everywhere.
