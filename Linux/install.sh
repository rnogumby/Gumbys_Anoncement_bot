#!/bin/sh

set -eu

INSTALLER_URL="https://raw.githubusercontent.com/rnogumby/Gumbys_Anoncement_bot/main/Linux/installer.py?raw=1"
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LOCAL_INSTALLER="$SCRIPT_DIR/installer.py"

if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v python >/dev/null 2>&1; then
    PYTHON=python
else
    if command -v apt-get >/dev/null 2>&1; then
        if [ "$(id -u)" -eq 0 ]; then
            apt-get update
            apt-get install -y python3 python3-venv
        else
            sudo apt-get update
            sudo apt-get install -y python3 python3-venv
        fi
    elif command -v dnf >/dev/null 2>&1; then
        if [ "$(id -u)" -eq 0 ]; then
            dnf install -y python3 python3-pip
        else
            sudo dnf install -y python3 python3-pip
        fi
    elif command -v yum >/dev/null 2>&1; then
        if [ "$(id -u)" -eq 0 ]; then
            yum install -y python3 python3-pip
        else
            sudo yum install -y python3 python3-pip
        fi
    elif command -v pacman >/dev/null 2>&1; then
        if [ "$(id -u)" -eq 0 ]; then
            pacman -S --noconfirm python
        else
            sudo pacman -S --noconfirm python
        fi
    elif command -v zypper >/dev/null 2>&1; then
        if [ "$(id -u)" -eq 0 ]; then
            zypper --non-interactive install python3 python3-pip
        else
            sudo zypper --non-interactive install python3 python3-pip
        fi
    else
        echo "No supported package manager found. Install Python 3.10 or newer." >&2
        exit 1
    fi
    PYTHON=python3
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
