#!/usr/bin/env bash
# What VR needs on top of the port's own setup: the Khronos OpenXR loader built
# for Windows (the game runs under Proton and loads it from deps/openxr).
#
#   scripts/vr-deps.sh check   [port folder] [loader folder]   say what is there; exit 1 if something is missing
#   scripts/vr-deps.sh install [port folder] [loader folder]   build what is missing
#
# The port folder defaults to this checkout.
set -euo pipefail
here=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
mode=${1:-check}
port=$(cd "${2:-$here}" && pwd)
out=$port/deps/openxr
# A third argument: the folder the port looks for the loader in, when that is not deps/openxr.
loader=${3:-$out}/openxr_loader.dll
SDK=(https://github.com/KhronosGroup/OpenXR-SDK release-1.1.49 977f6675bc0057d5a54ed290cb5c71c699b1c0ab)

missing_tools() {
  local t missing=()
  for t in git cmake ninja x86_64-w64-mingw32-g++; do
    command -v "$t" >/dev/null || missing+=("$t")
  done
  echo "${missing[*]}"
}

case "$mode" in
  check)
    if [ -f "$loader" ]; then echo "OpenXR loader: $loader"; exit 0; fi
    echo "OpenXR loader: missing ($loader)"
    exit 1
    ;;
  install)
    if [ -f "$loader" ]; then echo "OpenXR loader: already built"; exit 0; fi
    tools=$(missing_tools)
    if [ -n "$tools" ]; then
      echo "install first: $tools"
      echo "  Fedora:        sudo dnf install git cmake ninja-build mingw64-gcc-c++"
      echo "  Debian/Ubuntu: sudo apt install git cmake ninja-build g++-mingw-w64-x86-64"
      echo "  Arch:          sudo pacman -S git cmake ninja mingw-w64-gcc"
      exit 1
    fi
    mkdir -p "$out"
    src=$out/OpenXR-SDK
    if [ ! -d "$src/.git" ]; then
      echo "fetching the OpenXR SDK (${SDK[1]})"
      git -c advice.detachedHead=false clone -q --depth 1 --branch "${SDK[1]}" "${SDK[0]}" "$src"
    fi
    if [ "$(git -C "$src" rev-parse HEAD)" != "${SDK[2]}" ]; then
      echo "the OpenXR SDK in $src is not the commit expected (${SDK[2]})"
      exit 1
    fi
    cat > "$out/mingw.cmake" <<'CMAKE'
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_C_COMPILER x86_64-w64-mingw32-gcc)
set(CMAKE_CXX_COMPILER x86_64-w64-mingw32-g++)
set(CMAKE_RC_COMPILER x86_64-w64-mingw32-windres)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
CMAKE
    echo "building the OpenXR loader"
    log=$out/build.log
    if ! {
      cmake -S "$src" -B "$out/build-win" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$out/mingw.cmake" \
        -DCMAKE_BUILD_TYPE=Release -DDYNAMIC_LOADER=ON -DBUILD_TESTS=OFF -DBUILD_API_LAYERS=OFF \
        -DBUILD_CONFORMANCE_TESTS=OFF -DCMAKE_SHARED_LINKER_FLAGS="-static -static-libgcc -static-libstdc++ -s" &&
        cmake --build "$out/build-win" --target openxr_loader
    } >"$log" 2>&1; then
      tail -n 30 "$log"
      exit 1
    fi
    built=$(find "$out/build-win" -name 'libopenxr_loader.dll' -o -name 'openxr_loader.dll' | head -n 1)
    if [ -z "$built" ]; then echo "the build made no loader; see $log"; exit 1; fi
    mkdir -p "$(dirname "$loader")"
    install -m 644 "$built" "$loader"
    echo "OpenXR loader: built ($loader)"
    ;;
  *) echo "usage: vr-deps.sh [check|install] [port folder]"; exit 1 ;;
esac
