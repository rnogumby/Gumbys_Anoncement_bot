#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v brew >/dev/null 2>&1; then
    brew install python
    PYTHON=python3
else
    echo "Python 3.10 or newer is required." >&2
    echo "Install Homebrew, then run: brew install python" >&2
    exit 1
fi

if ! "$PYTHON" -c 'import sys; raise SystemExit(sys.version_info < (3, 10))'; then
    echo "Python 3.10 or newer is required." >&2
    exit 1
fi

exec "$PYTHON" "$SCRIPT_DIR/installer.py" "$@"
