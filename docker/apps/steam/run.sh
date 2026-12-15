#!/bin/bash
set -euo pipefail
# Match upstream's Steam/Xwayland path, not a native Wayland client.
if [ -n "${RUN_GAMESCOPE:-}" ]; then unset WAYLAND_DISPLAY; fi
mkdir -p "$HOME/.steam/ubuntu12_32/steam-runtime"
read -r -a flags <<< "${STEAM_STARTUP_FLAGS:--bigpicture}"
exec steam "${flags[@]}"
