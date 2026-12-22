#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Home Butler requires Python 3.9+ on macOS/Linux. No files installed." >&2
  exit 2
fi
exec python3 -I -S -B manage.py "$@"
