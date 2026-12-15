#!/bin/bash
set -euo pipefail
command -v steam
command -v NetworkManager
command -v setpriv
dpkg-query -W steam-installer steam-libs:i386 network-manager gamescope
