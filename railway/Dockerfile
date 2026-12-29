# syntax=docker/dockerfile:1
# The server for platforms where one disk belongs to one service, such as Railway: web server (Caddy), API and scheduler
# in one container, because all three need the uploaded files. The web app runs as a second service.
#
#   docker build -t echodesk-open-api backend
#   docker build -t echodesk-open-server railway

ARG API_IMAGE=echodesk-open-api

FROM caddy:2-alpine AS caddy

FROM ${API_IMAGE}
# The start script needs root to hand the mounted disk to the app user. The programs themselves never run as root.
USER root
# `cp` leaves out the file capability of the original, which would stop a user without privileges from starting it.
RUN --mount=type=bind,from=caddy,source=/usr/bin/caddy,target=/tmp/caddy cp /tmp/caddy /usr/local/bin/caddy
COPY Caddyfile /etc/caddy/Caddyfile
COPY --chmod=755 start.sh /usr/local/bin/start-server
# Uploaded files live on the disk mounted at /data.
RUN rm -rf media private_media \
 && ln -s /data/media media \
 && ln -s /data/private_media private_media
ENV PORT=8080
EXPOSE 8080
CMD ["start-server"]
