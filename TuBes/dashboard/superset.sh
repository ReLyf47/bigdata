#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

export FLASK_APP=superset
export SUPERSET_CONFIG_PATH="$PWD/superset_config.py"
export SUPERSET_HOME="$PWD/runtime"

case "${1:-}" in
    init)
        .venv/bin/superset db upgrade
        .venv/bin/superset fab create-admin
        .venv/bin/superset init
        exec .venv/bin/python provision.py
        ;;
    provision)
        exec .venv/bin/python provision.py
        ;;
    reset-password)
        shift
        exec .venv/bin/superset fab reset-password "$@"
        ;;
    serve)
        exec .venv/bin/superset run --host 127.0.0.1 --port "${SUPERSET_PORT:-8088}" --with-threads
        ;;
    *)
        printf 'Pemakaian: bash superset.sh {init|provision|reset-password|serve}\n' >&2
        exit 2
        ;;
esac
