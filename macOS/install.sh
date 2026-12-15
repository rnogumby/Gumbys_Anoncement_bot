#!/bin/sh

set -eu

INSTALLER_URL="https://github.com/rnogumby/Gumbys_Anoncement_bot/raw/refs/heads/main/macOS/installer.py"
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LOCAL_INSTALLER="$SCRIPT_DIR/installer.py"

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

if [ -f "$LOCAL_INSTALLER" ]; then
    INSTALLER="$LOCAL_INSTALLER"
else
    TEMP_INSTALLER=$(mktemp)
    trap 'rm -f "$TEMP_INSTALLER"' EXIT
    "$PYTHON" -c \
        'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' \
        "$INSTALLER_URL" "$TEMP_INSTALLER"
    INSTALLER="$TEMP_INSTALLER"
fi

exec "$PYTHON" "$INSTALLER" "$@"
