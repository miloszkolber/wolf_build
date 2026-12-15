#!/bin/bash
set -euo pipefail
if [ -z "${RUN_GAMESCOPE:-}" ]; then
    trap 'swaymsg exit >/dev/null 2>&1 || true' EXIT
fi
case "$APP_KIND" in
    steam|heroic) bash "$(dirname "$0")/$APP_KIND/run.sh" ;;
    *) echo 'Unsupported application' >&2; exit 1 ;;
esac
