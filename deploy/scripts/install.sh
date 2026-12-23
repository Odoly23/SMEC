#!/usr/bin/env bash
# First-time setup of SMEC on a Debian or Ubuntu server. Run once as root:
#   sudo /srv/smec/deploy/scripts/install.sh
#
# Before running:
#   1. git clone the project to /srv/smec and create the venv (see docs/PRODUCTION.md)
#   2. cp .env.example .env and fill in the production values
#   3. replace smec.example.org and the certificate paths in deploy/nginx/smec.conf
#   4. have Redis, Nginx and MySQL/MariaDB running
# The script is safe to run again: it updates files and restarts the services.
set -euo pipefail

APP_DIR=/srv/smec
SITE=/etc/nginx/sites-available/smec

if [ "$(id -u)" -ne 0 ]; then
    echo "Run as root: sudo $0" >&2
    exit 1
fi
if [ ! -d "$APP_DIR/deploy" ]; then
    echo "The project must be in $APP_DIR first." >&2
    exit 1
fi
if [ ! -f "$APP_DIR/.env" ]; then
    echo "Create $APP_DIR/.env from .env.example first." >&2
    exit 1
fi
if [ ! -x "$APP_DIR/.venv/bin/python" ]; then
    echo "Create the virtual environment first: python3 -m venv $APP_DIR/.venv" >&2
    exit 1
fi
if grep -q "smec.example.org" "$APP_DIR/deploy/nginx/smec.conf"; then
    echo "Edit server_name and the certificate paths in $APP_DIR/deploy/nginx/smec.conf first." >&2
    exit 1
fi

# A system user with no login shell owns the app and runs the services.
if ! id smec >/dev/null 2>&1; then
    useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin smec
fi
chown -R smec:smec "$APP_DIR"
install -d -o smec -g smec -m 0755 /var/log/smec

# Dependencies, database, and static files, run as the smec user.
runuser -u smec -- "$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
runuser -u smec -- "$APP_DIR/.venv/bin/python" "$APP_DIR/manage.py" migrate --noinput
runuser -u smec -- "$APP_DIR/.venv/bin/python" "$APP_DIR/manage.py" collectstatic --noinput -v 0

# Services. The smec user may restart only these units, nothing else.
install -m 0644 "$APP_DIR"/deploy/systemd/smec-*.service /etc/systemd/system/
printf '%s\n' "smec ALL=(root) NOPASSWD: /usr/bin/systemctl restart smec-web smec-mqtt smec-modbus" > /etc/sudoers.d/smec-restart
chmod 0440 /etc/sudoers.d/smec-restart
visudo -cf /etc/sudoers.d/smec-restart >/dev/null
systemctl daemon-reload
systemctl enable smec-web smec-mqtt smec-modbus
systemctl restart smec-web smec-mqtt smec-modbus

# Scheduled jobs (cron), owned by the smec user.
crontab -u smec "$APP_DIR/deploy/cron/smec.crontab"

# Nginx: site file, enable it, check the syntax, then reload.
install -m 0644 "$APP_DIR/deploy/nginx/smec.conf" "$SITE"
ln -sf "$SITE" /etc/nginx/sites-enabled/smec
nginx -t
systemctl reload nginx

echo "SMEC is installed. Check the services with: systemctl status smec-web smec-mqtt smec-modbus"
echo "Create the first administrator with: runuser -u smec -- $APP_DIR/.venv/bin/python $APP_DIR/manage.py createsuperuser"
