#!/bin/bash
set -euo pipefail
for executable in heroic lspci curl python3 xz; do command -v "$executable"; done
dpkg-query -W heroic
closure=$(ldd /opt/Heroic/heroic)
if grep -q 'not found' <<< "$closure"; then printf '%s\n' "$closure" >&2; exit 1; fi
for helper in gogdl legendary nile; do
    gosu retro "/opt/Heroic/resources/app.asar.unpacked/build/bin/x64/linux/$helper" --version
done
