#
# compile stage
#
FROM alpine:3.25 AS compile-stage
# platform for namespacing the pip cache: emulated 32-bit arm platforms all
# report armv7l, wheels built for armel/armhf would poison each others cache
ARG TARGETPLATFORM
# install python environment and the build dependencies for the wheels that
# are not available for musl on every platform
RUN apk upgrade --no-cache && \
    apk add --no-cache python3 python3-dev \
    zlib-dev jpeg-dev gcc musl-dev libxml2-dev libxslt-dev yaml-dev
# prepare environment
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
# upgrade pip and install requirements not in otterwiki
RUN --mount=type=cache,target=/root/.cache,id=pip-$TARGETPLATFORM \
    pip install -U pip wheel
# copy src files
COPY pyproject.toml MANIFEST.in README.md LICENSE /src/
WORKDIR /src

# install requirements
RUN --mount=type=cache,target=/root/.cache,id=pip-$TARGETPLATFORM \
    python -c 'import tomllib; print("\n".join(tomllib.load(open("./pyproject.toml", "rb"))["project"]["dependencies"]));' > requirements.txt && \
    pip install -r requirements.txt

# copy otterwiki source
COPY otterwiki /src/otterwiki

# install the otterwiki
RUN pip install .
# copy of the venv without the packaging tools (pip, setuptools, wheel) which
# are not needed at runtime. The entrypoint restores pip via ensurepip when it
# has plugins to install.
RUN cp -a /opt/venv /opt/venv-runtime && \
    /opt/venv/bin/pip --python /opt/venv-runtime/bin/python uninstall -y pip setuptools wheel
#
# test stage
#
FROM compile-stage AS test-stage
ARG TARGETPLATFORM
# install git (not needed for compiling)
RUN apk add --no-cache git
# copy the tests
COPY tests /src/tests
# install the dev environment
RUN --mount=type=cache,target=/root/.cache,id=pip-$TARGETPLATFORM \
    pip install '.[dev]'
RUN --mount=type=cache,target=/root/.cache,id=pip-$TARGETPLATFORM \
    tox
# configure tox as default command when the test-stage is executed
CMD ["tox"]
#
# production stage
#
FROM alpine:3.25
LABEL maintainer="Ralph Thesen <mail@redimp.de>"
LABEL org.opencontainers.image.source="https://github.com/redimp/otterwiki"
# version of An Otter Wiki, passed via the Makefile
ARG VERSION
LABEL org.opencontainers.image.version=$VERSION
# arg for marking dev images
ARG GIT_TAG
ENV GIT_TAG=$GIT_TAG
ENV PUID=33
ENV PGID=33
# environment variables (I'm not sure if anyone ever would modify this)
ENV FLASK_APP=otterwiki.server
ENV OTTERWIKI_SETTINGS=/app-data/settings.cfg
ENV OTTERWIKI_REPOSITORY=/app-data/repository
# install nginx, supervisord, uWSGI and python. bash and shadow (usermod,
# groupmod) are used by the entrypoint.
RUN apk upgrade --no-cache && \
    apk add --no-cache \
    bash shadow nginx supervisor git openssh-client \
    python3 uwsgi uwsgi-python3 mailcap \
    zlib libjpeg-turbo libxml2 libxslt yaml
# unify debian and alpine user and groups: www-data with uid/gid 33, which
# runs nginx and uWSGI and owns /app-data
RUN delgroup www-data && \
    addgroup -S -g 33 www-data && \
    adduser -S -D -H -u 33 -s /sbin/nologin -h /app-data -G www-data www-data && \
    sed -i 's/^user nginx;/user www-data;/' /etc/nginx/nginx.conf && \
    sed -i 's#include /etc/nginx/http.d/\*.conf;#include /etc/nginx/sites-enabled/*;#' /etc/nginx/nginx.conf && \
    rm -f /etc/nginx/http.d/default.conf && \
    mkdir -p /etc/nginx/sites-enabled /etc/supervisor/conf.d /run/nginx && \
    chown -R www-data:www-data /var/lib/nginx /run/nginx && \
    ln -sf /dev/stdout /var/log/nginx/access.log && \
    ln -sf /dev/stderr /var/log/nginx/error.log
# main supervisord config, debian ships one that includes conf.d
COPY <<EOF /etc/supervisor/supervisord.conf
[unix_http_server]
file=/run/supervisord.sock
chmod=0700

[supervisord]
logfile=/dev/null
logfile_maxbytes=0
pidfile=/run/supervisord.pid

[rpcinterface:supervisor]
supervisor.rpcinterface_factory = supervisor.rpcinterface:make_main_rpcinterface

[supervisorctl]
serverurl=unix:///run/supervisord.sock

[include]
files = /etc/supervisor/conf.d/*.conf
EOF
# copy virtual environment
COPY --from=compile-stage /opt/venv-runtime /opt/venv
# Make sure we use the virtualenv:
ENV PATH="/opt/venv/bin:$PATH"
# create directories
RUN mkdir -p /app-data /app/otterwiki
VOLUME /app-data
RUN chown -R www-data:www-data /app-data
# copy static files for nginx
COPY otterwiki/static /app/otterwiki/static
# copy supervisord configs (nginx is configured in the entrypoint.sh)
COPY docker/uwsgi.ini /app/uwsgi.ini
COPY docker/supervisord.conf /etc/supervisor/conf.d/
COPY --chmod=0755 docker/stop-supervisor.sh /etc/supervisor/
# Copy the entrypoint that will generate Nginx additional configs
COPY --chmod=0755 ./docker/entrypoint.sh /entrypoint.sh
# nginx (configured in the entrypoint) listens on both 80 and 8080
EXPOSE 80 8080
# configure a healthcheck
HEALTHCHECK --interval=5m --timeout=3s --retries=3  --start-period=30s --start-interval=5s \
    CMD ["/opt/venv/bin/python", "-c", "import urllib.request as u; u.urlopen(u.Request('http://localhost:8080/-/healthz', headers={'User-Agent': 'docker-healthcheck'}), timeout=3)"]
# configure the entrypoint
ENTRYPOINT ["/entrypoint.sh"]
# and the default command: supervisor which takes care of nginx and uWSGI
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/supervisord.conf"]

# vim:set et ts=8 sts=4 sw=4 ai fenc=utf-8:
