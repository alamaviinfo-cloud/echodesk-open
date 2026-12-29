# Running a server

The quick start in the [README](../README.md) is for trying things out. This page lists what a server with real data needs. It assumes you know how to run a web service. If you do not, ask someone who does before you store data about children.

On Railway most of this is set up for you: see [`RAILWAY.md`](RAILWAY.md).

EchoDesk Open is made for one organisation on its own server. The records and files stay on the server and storage you choose. If you switch on photo import, page images also go to the AI provider.

## Settings

Settings come from environment variables or a `.env` file. [`backend/.env.example`](../backend/.env.example) lists the common ones.

| Setting | Value |
|---|---|
| `DEBUG` | `false`. With `true`, the server uses a known signing key and shows error details to everyone. |
| `SECRET_KEY` | At least 50 random characters. The server refuses to start without it. |
| `DATABASE__*` | A PostgreSQL database. SQLite is only for trying things out. |
| `DOMAIN__ALLOWED_HOSTS` | The host names of the server and the web app, separated by commas. |
| `DOMAIN__TRUSTED_PROXIES` | The address of your reverse proxy. Sign-in limits count visitors by the address it passes on. |
| `EMAIL__FRONTEND_URL` | The address of the web app. Links in e-mails start with it. |
| `EMAIL__BACKEND` and the other `EMAIL__*` | `smtp` and the details of a mail server, for invitations and password resets. Without one, these messages go to the server log, and anyone who can read the log can use the links in them. |
| `UPLOADS__CLAMD_URL` | A [ClamAV](https://www.clamav.net) virus scanner. With `DEBUG=false`, uploads are refused without one. |
| `STORAGE__BACKEND` | `local` or `s3`. Files are private in both cases. |
| `AI__API_KEY` | Leave it empty unless you want photo import. |
| `CACHE__CACHE_TYPE` | Limits on sign-in attempts are kept here. The default is the memory of one process and fits a server with one worker process. With more workers (`WEB_CONCURRENCY`), set `redis` and `CACHE__REDIS_HOST`; otherwise each worker counts for itself. |
| `DJANGO_ADMIN` | Leave it off. It opens a technical admin site that has no two-factor step and no limit on sign-in attempts. An account made with `createsuperuser` can see and change everything there, and it can create other accounts. |
| `LOG__LEVEL` | `INFO`. `DEBUG` writes more about each request than a server with real data should keep. |

`docker-compose.yml` is for trying things out on one computer. For a real server, build the `prod` target of `backend/Dockerfile` and `frontend/Dockerfile`, and put both behind one web server with HTTPS: `/api/*` goes to the backend, everything else to the web app. With `DEBUG=false` the backend does not serve public pictures such as the organisation's logo itself: let the web server serve the `media` folder under `/media/`, never `private_media`. [`docker/Caddyfile`](../docker/Caddyfile) shows the split for the trial setup.

## First setup

After `migrate`, `seed_currencies` and `seed_permissions`, one command creates your organisation and invites its first owner:

```bash
uv run python manage.py create_organization --name "Example Aid" --owner-email owner@example.org
```

The owner chooses a password through the invitation link. The link arrives by e-mail, or is printed when no mail server is set up. If it gets lost or went to the wrong address, run the command with `--slug` instead of `--name` to send a new one. The earlier link then stops working.

An owner has every permission, so an organisation that already has one gets another only when you add `--add-owner` to the command.

A second organisation is refused. An umbrella organisation that hosts several can set `MULTIPLE_ORGANIZATIONS=true`. The person who runs the server then adds each one with the same command.

## Each time you install or update

```bash
uv run python manage.py migrate
uv run python manage.py seed_currencies
uv run python manage.py seed_permissions
uv run python manage.py sync_role_permissions
```

All four are safe to repeat. The last one resets the built-in roles to their standard permissions, so make your own role when you need a different one.

## The scheduler must run

```bash
uv run python manage.py run_scheduler
```

Keep this command running next to the web server. It sends waiting e-mails and reminders, reads photo drafts, and deletes what has passed its retention period. **Without it, nothing is deleted on time.**

## Backups

Back up the database and the file storage together, encrypt the copies, and practise restoring them. A backup holds the same data about children as the server does.
