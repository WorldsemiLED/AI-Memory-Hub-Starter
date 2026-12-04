#!/usr/bin/env sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
if ! command -v python3 >/dev/null 2>&1 || ! python3 -c 'import sys; raise SystemExit(sys.version_info < (3, 10))'; then
    printf '%s\n' '请先安装 Python 3.10+ / Install Python 3.10+ first' 'https://www.python.org/downloads/' >&2
    exit 1
fi
if ! command -v gh >/dev/null 2>&1; then
    printf '%s\n' '请先安装 GitHub CLI / Install GitHub CLI first' 'https://cli.github.com/' >&2
    exit 1
fi
exec python3 "$here/hub.py" setup "$@"
