#!/bin/sh
set -eu

DATA_DIR=/data

drop_privileges() {
  if [ "$(id -u)" = 0 ]; then
    mkdir -p "$DATA_DIR"
    chown app:app "$DATA_DIR"
    exec setpriv --reuid=app --regid=app --init-groups "$0" "$@"
  fi
}

migrate() {
  alembic upgrade head
}

serve() {
  exec uvicorn --factory predictor.main:create_app \
    --host 0.0.0.0 --port 8080 --workers 1 \
    --proxy-headers --forwarded-allow-ips="*"
}

drop_privileges "$@"
migrate
serve
