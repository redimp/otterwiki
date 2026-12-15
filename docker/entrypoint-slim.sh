#!/bin/sh
# vim:set et ts=8 sts=4 sw=4 ai fenc=utf-8:

set -e

# take care of repository dictionary
if [ ! -d ${OTTERWIKI_REPOSITORY} ]; then
    mkdir -p ${OTTERWIKI_REPOSITORY}
fi

if [ ! -d ${OTTERWIKI_REPOSITORY}/.git ]; then
    git init -b main ${OTTERWIKI_REPOSITORY}
fi

# configure git
cd ${OTTERWIKI_REPOSITORY}
git config user.name "Otterwiki Robot"
git config user.email "noreply@otterwiki"

# take care of the otterwiki settings file
if [ ! -f ${OTTERWIKI_SETTINGS} ]; then
    RANDOM_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
    echo "DEBUG = False" >> ${OTTERWIKI_SETTINGS}
    echo "REPOSITORY = '/app-data/repository'" >> ${OTTERWIKI_SETTINGS}
    echo "SECRET_KEY = '${RANDOM_SECRET_KEY}'" >> ${OTTERWIKI_SETTINGS}
    echo "SQLALCHEMY_DATABASE_URI = 'sqlite:////app-data/db.sqlite'" >> ${OTTERWIKI_SETTINGS}
fi

# install plugins found in /app-data/plugins and /plugins
for PLUGIN in /app-data/plugins/*/ /plugins/*/; do
    test -d "$PLUGIN" || continue
    echo Installing: $PLUGIN
    cd "$PLUGIN"
    # pip is not installed in the venv, bootstrap it from the bundled wheel
    if ! python -m pip --version >/dev/null 2>&1; then
        for PIP_WHEEL in /opt/pip-wheel/pip-*.whl; do
            python "$PIP_WHEEL/pip" install -q --no-index "$PIP_WHEEL" || \
                echo "Error: Installation of pip from $PIP_WHEEL failed." >&2
        done
    fi
    pip install -U . || echo "Error: Installation of plugin in $PLUGIN failed." >&2
done

# Get the absolute path of the static files from the environment variable
export USE_STATIC_PATH=${STATIC_PATH:-'/app/otterwiki/static'}
# Configure UWSGI via ENV
export UWSGI_STATIC_MAP="/static=$USE_STATIC_PATH"

exec "$@"
