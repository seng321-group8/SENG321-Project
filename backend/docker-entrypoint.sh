#!/bin/sh
set -eu

python manage.py migrate --run-syncdb --noinput

case "${SEED_DEMO:-false}" in
  1|true|TRUE|yes|YES|on|ON)
    python manage.py seed_demo --if-empty
    ;;
esac

exec python manage.py runserver 0.0.0.0:8000
