#!/usr/bin/env bash
# Puts Crusty GTA 6 VR in the app menu and on the desktop (for this user).
#   --no-desktop   app menu only        --uninstall   takes both out
set -euo pipefail
here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
apps=${XDG_DATA_HOME:-$HOME/.local/share}/applications
entry=$apps/crusty-gta6-vr.desktop
desktop=${CRUSTY_DESKTOP:-$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")}
icon=$desktop/crusty-gta6-vr.desktop
if [ "${1:-}" = --uninstall ]; then rm -f "$entry" "$icon"; echo "removed $entry and $icon"; exit 0; fi
mkdir -p "$apps"
cat > "$entry" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Crusty GTA 6 VR
Comment=Set up and play GTA 6 in a VR headset
Exec="$here/crusty.sh"
Icon=$here/crusty/icon.svg
Terminal=false
Categories=Game;
StartupWMClass=io.github.crusty_gta6_vr.Launcher
DESKTOP
echo "Crusty GTA 6 VR is in the app menu."
if [ "${1:-}" != --no-desktop ] && [ -d "$desktop" ]; then
  install -m 755 "$entry" "$icon"
  # Marked as trusted so the desktop starts it instead of asking.
  gio set "$icon" metadata::trusted true 2>/dev/null || true
  echo "Its icon is on the desktop ($icon)."
fi
echo "Or start it with: $here/crusty.sh"
