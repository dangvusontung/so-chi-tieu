#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
if [[ ! -e .venv ]]; then
    uv --offline --no-cache venv --no-python-downloads --python '>=3.10' .venv
fi
source .venv/bin/activate
args=(server.py)
if [[ "${1:-}" == test ]]; then
    shift
    args=(-m unittest discover -s tests -v)
fi
exec uv --offline --no-cache run --no-project --active --python "$VIRTUAL_ENV/bin/python" python -B "${args[@]}" "$@"
