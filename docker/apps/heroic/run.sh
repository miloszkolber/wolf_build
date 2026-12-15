#!/bin/bash
set -euo pipefail
height=${GAMESCOPE_HEIGHT:-1080}
[[ $height =~ ^[0-9]+$ ]] || exit 1
# Hosts may deny Electron's zygote namespace. The container is the isolation boundary.
heroic_args=(
    --console --fullscreen --no-sandbox
    --ozone-platform=x11
    --enable-features=UseOzonePlatform,WaylandWindowDecorations
)
# Scale the launcher UI for the TV; games keep the session render size.
if (( 10#$height >= 2160 )); then
    heroic_args+=(--force-device-scale-factor=2)
elif (( 10#$height >= 1440 )); then
    heroic_args+=(--force-device-scale-factor=1.5)
fi
python3 -I "$(dirname "$0")/settings.py"
exec heroic "${heroic_args[@]}"
