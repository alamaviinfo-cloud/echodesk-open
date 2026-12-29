#!/usr/bin/env bash
# Prepares the disk and the database, then runs the API, the scheduler and the web server. When one of them stops, the
# container stops, and the platform starts it again.
set -euo pipefail

manage=(/app/.venv/bin/python manage.py)

drop_root=(setpriv --reuid=app --regid=app --init-groups --inh-caps=-all --no-new-privs env HOME=/home/app)

as_app() { "${drop_root[@]}" "$@"; }

# For `serve … &`: the program takes the place of the subshell, so the stop signal reaches it.
serve() { exec "${drop_root[@]}" "$@"; }

if ! mountpoint -q /data && [ "${ALLOW_TEMPORARY_FILES:-false}" != "true" ]; then
  echo "No disk is mounted at /data: uploaded files would be lost at the next start. Attach a volume there." >&2
  exit 1
fi
mkdir -p /data/media /data/private_media
chown app:app /data/media /data/private_media

# On a first start the database may need longer than this server.
for attempt in $(seq 1 30); do
  if problem=$(as_app "${manage[@]}" shell -c "from django.db import connection; connection.ensure_connection()" 2>&1); then
    break
  fi
  if [ "$attempt" = 30 ]; then
    echo "The settings are wrong or the database does not answer (see DATABASE__*):" >&2
    # The driver names the cause (refused, wrong password) before the general error at the end.
    { grep -F ' psycopg.pool ' <<<"$problem" | tail -n 1; tail -n 3 <<<"$problem"; } >&2 || true
    exit 1
  fi
  sleep 2
done

as_app "${manage[@]}" migrate --noinput
as_app "${manage[@]}" seed_currencies
as_app "${manage[@]}" seed_permissions
# This puts the built-in roles back to their standard permissions, so only a new version may do it. At every start it
# would quietly undo what an owner has taken away.
build=$(cat /etc/echodesk-build)
if [ "$(cat /data/.build 2>/dev/null || true)" != "$build" ]; then
  as_app "${manage[@]}" sync_role_permissions
  echo "$build" >/data/.build
fi

# The first start creates the organisation. Later starts leave it, and the invitation link, alone.
if [ -n "${ORGANIZATION_NAME:-}" ] && [ -n "${OWNER_EMAIL:-}" ]; then
  organisations=$(as_app "${manage[@]}" shell -v 0 -c "from apps.tenants.models import Charity; print(Charity.objects.count())" | tail -n 1)
  if [ "$organisations" = 0 ]; then
    as_app "${manage[@]}" create_organization --name "$ORGANIZATION_NAME" --owner-email "$OWNER_EMAIL" \
      --locale "${ORGANIZATION_LANGUAGE:-en}"
  fi
fi

pids=()
stop() {
  trap - TERM INT
  kill -TERM "${pids[@]}" 2>/dev/null || true
  # A slow request must not hold the container open: the platform would see a running server that answers nobody.
  ( sleep 20; kill -KILL "${pids[@]}" 2>/dev/null ) &
  wait "${pids[@]}" 2>/dev/null || true
}
trap 'stop; exit 0' TERM INT

# The API trusts only the web server next to it, so it reads the visitor's address itself (DOMAIN__TRUSTED_PROXIES).
serve /app/.venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers &
pids+=($!)
serve "${manage[@]}" run_scheduler &
pids+=($!)
serve caddy run --config /etc/caddy/Caddyfile --adapter caddyfile &
pids+=($!)

wait -n || true
echo "A part of the server stopped. Stopping the rest." >&2
stop
exit 1
