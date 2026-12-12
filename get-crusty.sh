#!/usr/bin/env bash
# Crusty GTA 6 VR in one line (Linux):
#
#   curl -fsSL https://raw.githubusercontent.com/TrademarkPoIicy/Crusty-GTA-6-VR/main/get-crusty.sh | bash
#
# Downloads the code into a Crusty-GTA-6-VR folder inside the folder you run
# it from (or updates the one already there), installs what the launcher and
# the VR build need from your distribution's packages (asks for your password
# through sudo; --no-packages skips it), puts the launcher in the app menu and
# on the desktop, and opens it. Options go after `bash -s --`:
#   --dir <path>     the folder to put it in      --no-packages   install no packages
#   --no-open        do not open the launcher     --no-desktop    no desktop icon
set -euo pipefail
repo=${CRUSTY_REPO:-https://github.com/TrademarkPoIicy/Crusty-GTA-6-VR}
dir=$PWD/Crusty-GTA-6-VR
packages=1 open=1 desktop=()
while (( $# )); do
  case "$1" in
    --dir) dir=${2:?--dir needs a path}; shift ;;
    --no-packages) packages=0 ;;
    --no-open) open=0 ;;
    --no-desktop) desktop=(--no-desktop) ;;
    *) echo "unknown option: $1"; exit 1 ;;
  esac
  shift
done
if (( EUID == 0 )); then echo "run this as your normal user, not with sudo"; exit 1; fi
[ "$(uname -s)" = Linux ] || { echo "Crusty GTA 6 VR is for Linux only"; exit 1; }

if (( packages )); then
  . /etc/os-release 2>/dev/null || true
  case " ${ID:-} ${ID_LIKE:-} " in
    *" fedora "*) cmd=(sudo dnf install -y git python3-gobject gtk4 libadwaita cmake ninja-build mingw64-gcc-c++) ;;
    *" debian "* | *" ubuntu "*) cmd=(sudo apt-get install -y git python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 cmake ninja-build g++-mingw-w64-x86-64) ;;
    *" arch "*) cmd=(sudo pacman -S --needed --noconfirm git python-gobject gtk4 libadwaita cmake ninja mingw-w64-gcc) ;;
    *) cmd=() ;;
  esac
  have=1
  for tool in git cmake ninja x86_64-w64-mingw32-g++; do command -v "$tool" >/dev/null || have=0; done
  python3 -c 'import gi; gi.require_version("Adw", "1"); gi.require_version("Gtk", "4.0")' 2>/dev/null || have=0
  if (( have )); then
    echo "Packages: all there."
  elif [ ${#cmd[@]} -eq 0 ] || [ -e /run/ostree-booted ]; then
    echo "Packages: this system's package manager is not one this script uses (or the system is image-based)."
    echo "Install by hand: git, Python 3 with GTK 4 and libadwaita, cmake, ninja, the mingw-w64 C++ compiler."
  else
    echo "Packages: ${cmd[*]}"
    "${cmd[@]}" </dev/tty
  fi
fi
command -v git >/dev/null || { echo "git is needed to download the code"; exit 1; }

if [ -d "$dir/.git" ]; then
  echo "Updating $dir"
  git -C "$dir" pull -q --ff-only
else
  echo "Downloading into $dir"
  git clone -q "$repo" "$dir"
fi
"$dir/install-crusty.sh" "${desktop[@]}"
echo
echo "Next, in the launcher: choose the port and your game folder, press Install, then Play."
if (( open )); then (setsid "$dir/crusty.sh" >/dev/null 2>&1 &); fi
