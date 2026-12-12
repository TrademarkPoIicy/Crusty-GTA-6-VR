#!/usr/bin/env bash
# Opens Crusty GTA 6 VR's launcher: choose the port and the game folder,
# install, play. Needs Python 3 with GTK 4 and libadwaita (PyGObject).
here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
if ! python3 -c 'import gi; gi.require_version("Adw", "1"); gi.require_version("Gtk", "4.0")' 2>/dev/null; then
  echo "install first: Python 3 with GTK 4 and libadwaita"
  echo "  Fedora:        sudo dnf install python3-gobject gtk4 libadwaita"
  echo "  Debian/Ubuntu: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1"
  echo "  Arch:          sudo pacman -S python-gobject gtk4 libadwaita"
  exit 1
fi
PYTHONPATH=$here/crusty${PYTHONPATH:+:$PYTHONPATH} exec python3 -m crusty_vr.app "$@"
