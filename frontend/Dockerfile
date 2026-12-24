# syntax=docker/dockerfile:1
# EchoDesk web app (Nuxt 4), production image: Bun installs and builds on Node 24, the runtime is plain Node 24
# serving Nitro's node-server output (.output/server/index.mjs).
#
#   docker build -t echodesk-web .
#
# Same origin: the browser calls /api/v1 (runtimeConfig.public.apiBase) on this host; the reverse proxy sends /api/* to
# the API and everything else to this container. Server-side rendering never calls the API (no session on the server),
# so no internal API address is needed.

FROM oven/bun:1.3.14 AS bun

FROM node:24-bookworm-slim AS build
COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun
WORKDIR /app
ENV NUXT_TELEMETRY_DISABLED=1 CI=true

# Dependencies first (cached while package.json / bun.lock stay the same). The repo's postinstall
# (`nuxt prepare`) needs the sources, so it runs after they are copied.
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile --ignore-scripts

COPY . .
RUN bun run postinstall

# Product name: read by nuxt.config.ts at build time; empty = the i18n `common.appName`.
ARG NUXT_PUBLIC_APP_NAME=""
ARG NUXT_PUBLIC_APP_SHORT_NAME=""
ENV NUXT_PUBLIC_APP_NAME=${NUXT_PUBLIC_APP_NAME} NUXT_PUBLIC_APP_SHORT_NAME=${NUXT_PUBLIC_APP_SHORT_NAME}
# The build needs more memory than Node's default heap.
RUN NODE_OPTIONS=--max-old-space-size=6144 bun run build

FROM node:24-bookworm-slim AS runtime
ENV NODE_ENV=production NUXT_TELEMETRY_DISABLED=1 HOST=0.0.0.0 PORT=3000
WORKDIR /app
COPY --from=build --chown=node:node /app/.output ./.output
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --start-interval=2s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:3000/manifest.webmanifest').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
# Nitro handles SIGTERM itself and closes the server.
CMD ["node", ".output/server/index.mjs"]
