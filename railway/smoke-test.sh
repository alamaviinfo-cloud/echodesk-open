#!/usr/bin/env bash
# Starts the two images with a database and a virus scanner, the way the Railway template connects them, and checks
# what a new installation needs. It leaves nothing behind.
#
#   railway/smoke-test.sh <server image> <web image>
set -euo pipefail
server_image=$1 web_image=$2
run="echodesk-smoke-$$"
base=http://127.0.0.1:18080

clean_up() {
  code=$?
  if [ "$code" != 0 ]; then
    for part in server web; do docker logs --tail 80 "$run-$part" || true; done
  fi
  docker rm -fv "$run-server" "$run-web" "$run-db" "$run-scanner" >/dev/null 2>&1 || true
  docker volume rm "$run-data" >/dev/null 2>&1 || true
  docker network rm "$run" >/dev/null 2>&1 || true
}
trap clean_up EXIT

wait_for() { # <seconds> <command…>
  local end=$((SECONDS + $1)); shift
  until "$@" >/dev/null 2>&1; do
    [ "$SECONDS" -lt "$end" ] || { echo "Timed out: $*" >&2; return 1; }
    sleep 3
  done
}
status() { curl -s -o /dev/null -w '%{http_code}' "$@"; }

password=$(openssl rand -hex 16)
docker network create "$run" >/dev/null
docker volume create "$run-data" >/dev/null
docker run -d --name "$run-db" --network "$run" --network-alias db \
  -e POSTGRES_DB=echodesk -e POSTGRES_USER=echodesk -e POSTGRES_PASSWORD="$password" postgres:17-alpine >/dev/null
docker run -d --name "$run-scanner" --network "$run" --network-alias scanner clamav/clamav:stable >/dev/null
docker run -d --name "$run-web" --network "$run" --network-alias web -e HOST=:: -e PORT=3000 "$web_image" >/dev/null

secret_key=$(openssl rand -hex 32)
start_server() {
  docker run -d --name "$run-server" --network "$run" -p 127.0.0.1:18080:8080 -v "$run-data:/data" \
    -e PORT=8080 -e DEBUG=false -e SECRET_KEY="$secret_key" -e WEB_UPSTREAM=web:3000 \
    -e DATABASE__TYPE=postgres -e DATABASE__HOST=db -e DATABASE__NAME=echodesk -e DATABASE__USER=echodesk \
    -e DATABASE__PASSWORD="$password" -e DOMAIN__ALLOWED_HOSTS=app.example.org -e DOMAIN__TRUSTED_PROXIES=127.0.0.1/32 \
    -e EMAIL__FRONTEND_URL=https://app.example.org -e MEDIA_BASE_URL=https://app.example.org \
    -e UPLOADS__CLAMD_URL=tcp://scanner:3310 -e ORGANIZATION_NAME="Example Aid" -e OWNER_EMAIL=owner@example.org \
    "$server_image" >/dev/null
  wait_for 240 curl -fsS "$base/api/v1/health"
}
links() { docker logs "$run-server" 2>&1 | grep -oE 'https://app\.example\.org/invite/[A-Za-z0-9_-]+' | sort -u; }

start_server
echo "The server is up."

test "$(status "$base/api/v1/charities")" = 401
wait_for 60 curl -fsS "$base/auth/login"
page=$(curl -fsS "$base/auth/login")
[[ "$page" == *'<div id="__nuxt"'* ]]
echo "The API and the web app answer at one address."

docker top "$run-server" -eo pid,uid,args |
  awk '/uvicorn|run_scheduler|caddy run/ {n++; if ($2 == 0) root = 1} END {exit !(n == 3 && !root)}'
docker exec "$run-server" /app/.venv/bin/python -c \
  "from config import settings as s; assert (s.database.port, s.email.port) == (5432, 587)"
echo "Three programs run, none as root, with the right ports."

# Public pictures are served, private files and folder lists are not.
docker exec "$run-server" sh -c 'echo public >/data/media/logo.txt; echo private >/data/private_media/paper.txt'
test "$(curl -fsS "$base/media/logo.txt")" = public
test "$(status "$base/media/")" = 404
for path in /media/paper.txt /media/../private_media/paper.txt /media/..%2fprivate_media/paper.txt /private_media/paper.txt; do
  if curl -s --path-as-is "$base$path" | grep -q '^private$'; then echo "Private file served at $path" >&2; exit 1; fi
done
echo "Private files stay private."

# A visitor cannot choose the address that sign-in limits count: X-Real-IP comes from the platform. The limit is 30.
sign_in() { # <X-Real-IP> <X-Forwarded-For> <name>
  status -X POST "$base/api/v1/auth/token" -H "X-Real-IP: $1" -H "X-Forwarded-For: $2" \
    -d "username=$3@example.org" -d password=wrong-password
}
export -f sign_in status; export base
limited() { # <address>: the limit counts in fixed ten-minute windows, so a run across a border may need a second go
  seq 1 31 | xargs -P 6 -I{} bash -c "sign_in $1 198.51.100.{} $RANDOM-{}" >/dev/null
  [ "$(sign_in "$1" 198.51.100.200 "$RANDOM-last")" = 429 ]
}
limited 203.0.113.7 || limited 203.0.113.9
test "$(sign_in 203.0.113.8 203.0.113.7 other)" = 401
echo "Sign-in limits count each visitor."

scan() { # <python expression for the bytes> <True|False: infected>
  docker exec "$run-server" /app/.venv/bin/python -c "import io; from apps.uploads.clamd import instream; assert instream('tcp://scanner:3310', io.BytesIO($1), timeout=30).infected is $2"
}
wait_for 300 scan "b'hello'" False
# The standard harmless test file, in pieces so that scanners leave this script alone.
scan "b'X5O!P%@AP[4' + bytes([92]) + b'PZX54(P^)7CC)7}' + b'\$EICAR-STANDARD-' + b'ANTIVIRUS-TEST-FILE!\$H+H*'" True
echo "The virus scanner answers."

first=$(links)
test "$(wc -l <<<"$first" | tr -d ' ')" = 1
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$base/api/v1/charities/invitations/${first##*/}/register" \
  -H 'Content-Type: application/json' -d "{\"first_name\":\"Test\",\"last_name\":\"Owner\",\"password\":\"$password\"}")
test "${code:0:1}" = 2
echo "The invitation link in the log works."

# A new version: same disk and database, no second organisation or invitation.
docker stop -t 30 "$run-server" >/dev/null
test "$(docker inspect -f '{{.State.ExitCode}}' "$run-server")" = 0
docker rm "$run-server" >/dev/null
start_server
test -z "$(links)"
test "$(docker logs "$run-server" 2>&1 | grep -c '^Synced')" = 0
test "$(curl -fsS "$base/media/logo.txt")" = public
echo "A restart keeps the data and the roles, and creates nothing twice."

# A failed request is logged without its address.
docker stop -t 10 "$run-web" >/dev/null
test "$(status -H 'Referer: https://app.example.org/invite/secret-word' "$base/invite/secret-word")" = 502
sleep 2 # Docker writes the log a moment later.
log=$(docker logs "$run-server" 2>&1)
[[ "$log" == *'"status":502'* && "$log" != *secret-word* ]]
echo "Links stay out of the log."

# When one program stops, the container stops, so the platform can start it again. ("[r]un": not this shell itself.)
docker exec "$run-server" sh -c 'for p in /proc/[0-9]*; do case "$(tr "\0" " " <"$p/cmdline")" in *[r]un_scheduler*) kill -KILL "${p#/proc/}"; exit 0;; esac; done; exit 1' || true
stopped() { [ "$(docker inspect -f '{{.State.Running}}' "$run-server")" = false ]; }
wait_for 45 stopped
test "$(docker inspect -f '{{.State.ExitCode}}' "$run-server")" = 1
echo "All checks passed."
