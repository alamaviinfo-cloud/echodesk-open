# Railway template

The files behind the "Deploy on Railway" template. If you only want to install EchoDesk Open there, read [`docs/RAILWAY.md`](../docs/RAILWAY.md).

A Railway disk belongs to one service, but the API, the scheduler and the web server all need the uploaded files. They therefore run in one container here.

| File | What it does |
|---|---|
| `Dockerfile` | Adds the web server and the start script to the image of `backend/Dockerfile` |
| `Caddyfile` | `/api/*` to the API, `/media/*` from the public folder, everything else to the web app |
| `start.sh` | Prepares the disk and the database, creates the organisation on the first start, runs the three programs |
| `smoke-test.sh` | Starts everything with Docker and checks a new installation |

`.github/workflows/images.yml` builds and checks both images, and publishes them for a version tag on `main`.

## Services

| Service | Source | Disk | Health check | Public |
|---|---|---|---|---|
| EchoDesk | `echodesk-open-server`, from this repository's packages | `/data` | `/api/v1/health` | yes, port 8080 |
| Web | `echodesk-open-web`, from this repository's packages | none | `/manifest.webmanifest` | no |
| Postgres | Railway's PostgreSQL | set by Railway | none | no |
| ClamAV | `clamav/clamav:stable` | `/var/lib/clamav` | none | no |

Set the restart policy of EchoDesk to "Always" where the plan allows it.

Do not run the server image without a proxy that overwrites `X-Real-IP`, as Railway's does. Otherwise each visitor chooses the address that sign-in limits count.

EchoDesk runs as one replica. A second one could not share its disk.

## Variables

**EchoDesk**

| Variable | Value | Description |
|---|---|---|
| `ORGANIZATION_NAME` | asked | Name of your organisation. Used once, on the first start. |
| `OWNER_EMAIL` | asked | E-mail address of the first owner. The invitation link appears in the deploy log. |
| `ORGANIZATION_LANGUAGE` | `en` | Language of the organisation: `en`, `tr` or `ar`. Used once. |
| `APP_DOMAIN` | `${{RAILWAY_PUBLIC_DOMAIN}}` | Address of the app without `https://`. Change it when you add your own domain. |
| `SECRET_KEY` | `${{secret(64)}}` | Signs sessions and links. Keep it secret and do not change it. |
| `DEBUG` | `false` | Never `true` on a server that others can reach. |
| `PORT` | `8080` | Port of the web server. |
| `RAILWAY_DEPLOYMENT_DRAINING_SECONDS` | `30` | Time for running jobs to finish when a new version takes over. |
| `WEB_UPSTREAM` | `${{Web.RAILWAY_PRIVATE_DOMAIN}}:3000` | Private address of the web app. |
| `DATABASE__TYPE` | `postgres` | Kind of database. |
| `DATABASE__HOST` | `${{Postgres.PGHOST}}` | Private address of the database. |
| `DATABASE__PORT` | `${{Postgres.PGPORT}}` | Port of the database. |
| `DATABASE__NAME` | `${{Postgres.PGDATABASE}}` | Name of the database. |
| `DATABASE__USER` | `${{Postgres.PGUSER}}` | User of the database. |
| `DATABASE__PASSWORD` | `${{Postgres.PGPASSWORD}}` | Password of the database. |
| `DOMAIN__ALLOWED_HOSTS` | `${{APP_DOMAIN}}` | Host name the server answers to. |
| `DOMAIN__TRUSTED_PROXIES` | `127.0.0.1/32` | Only the web server in the same container. |
| `EMAIL__FRONTEND_URL` | `https://${{APP_DOMAIN}}` | Start of the links in e-mails. |
| `MEDIA_BASE_URL` | `https://${{APP_DOMAIN}}` | Start of the links to files. |
| `UPLOADS__CLAMD_URL` | `tcp://${{ClamAV.RAILWAY_PRIVATE_DOMAIN}}:3310` | Virus scanner. Uploads are refused without it. |
| `EMAIL__BACKEND` | `console` | `smtp` sends e-mail (Railway allows it from the Pro plan). `console` writes messages to the log. |
| `EMAIL__PORT` | `587` | Port of your mail server. |
| `EMAIL__HOST`, `EMAIL__USERNAME`, `EMAIL__PASSWORD`, `EMAIL__FROM_ADDRESS` | optional | Your mail server, when `EMAIL__BACKEND` is `smtp`. |
| `AI__API_KEY` | optional | A Claude API key switches photo import on. Page images then go to that provider. |

**Web**: `HOST` = `::` (listens on the private network), `PORT` = `3000`.

## Check it

```bash
docker build --target prod -t echodesk-open-api backend
docker build -t echodesk-open-server railway
docker build -t echodesk-open-web frontend
railway/smoke-test.sh echodesk-open-server echodesk-open-web
```
