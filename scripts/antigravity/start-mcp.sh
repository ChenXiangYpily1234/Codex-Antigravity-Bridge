#!/bin/sh
set -eu

plugin_root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin"
export PATH

for python_bin in python3 python3.14 python3.13 python3.12 python3.11; do
    if "$python_bin" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; then
        exec "$python_bin" -B "$plugin_root/run_server.py" "$@"
    fi
done

if command -v uv >/dev/null 2>&1; then
    python_bin=$(uv python find --no-python-downloads '>=3.11' 2>/dev/null) || python_bin=''
    if [ -n "$python_bin" ]; then
        exec "$python_bin" -B "$plugin_root/run_server.py" "$@"
    fi
fi

printf '%s\n' 'Codex Orchestrator requires Python 3.11 or newer.' >&2
exit 1
