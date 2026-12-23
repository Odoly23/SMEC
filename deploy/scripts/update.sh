#!/usr/bin/env bash
# Update SMEC to the latest commit of a branch. Run as the smec user:
#   sudo -u smec /srv/smec/deploy/scripts/update.sh [branch]
# Stops at the first error, so a failed step never restarts the services with half an update.
set -euo pipefail

APP_DIR=/srv/smec
BRANCH="${1:-claude/elegant-lamport-k04v1m}"
PY="$APP_DIR/.venv/bin/python"

cd "$APP_DIR"
git fetch origin "$BRANCH"
# Fast-forward only: a server that has local commits must be looked at by hand.
git merge --ff-only "origin/$BRANCH"
"$APP_DIR/.venv/bin/pip" install -q -r requirements.txt
"$PY" manage.py migrate --noinput
"$PY" manage.py collectstatic --noinput -v 0
"$PY" manage.py check --deploy
sudo systemctl restart smec-web smec-mqtt smec-modbus
echo "SMEC is now at $(git rev-parse --short HEAD) on $BRANCH"
