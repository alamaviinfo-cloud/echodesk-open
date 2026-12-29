# syntax=docker/dockerfile:1
# The server for platforms where one disk belongs to one service, such as Railway: web server (Caddy), API and scheduler
# in one container, because all three need the uploaded files. The web app runs as a second service.
#
#   docker build -t echodesk-open-api backend
#   docker build -t echodesk-open-server railway

ARG API_IMAGE=echodesk-open-api

FROM caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0 AS caddy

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
# Names this version of the code: the start script resets the built-in roles only when it changes.
RUN find api apps config core -name '*.py' -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64 >/etc/echodesk-build
# The settings of the database and of e-mail also read a plain PORT, so their own ports are named here.
ENV PORT=8080 DATABASE__PORT=5432 EMAIL__PORT=587
EXPOSE 8080
CMD ["start-server"]
