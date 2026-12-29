FROM python:3.14-slim-bookworm AS base
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /bin/uv
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./

# --- Development: code is mounted, the server reloads ---
FROM base AS dev
RUN uv sync --frozen
COPY . .
CMD ["uv", "run", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# --- Production ---
FROM base AS prod
ENV UV_NO_DEV=1 UV_COMPILE_BYTECODE=1
RUN uv sync --frozen --no-dev
COPY . .
# DEBUG only for this build step: the running server refuses to start without its own SECRET_KEY.
RUN DEBUG=true uv run python manage.py collectstatic --noinput
# The server never runs as root. Only the upload folders are writable for it.
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --create-home --shell /usr/sbin/nologin app \
 && mkdir -p media private_media \
 && chown app:app media private_media
USER app
# uvicorn reads the number of worker processes from here. More than one needs Redis (CACHE__CACHE_TYPE=redis): sign-in
# limits and access switches are otherwise kept by each process for itself.
ENV WEB_CONCURRENCY=1
CMD ["uv", "run", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
