#!/usr/bin/env bash
# Gets a port and puts the VR mode into it.
#
#   scripts/vr-port.sh fetch <port id>     download the port into ports/<id>, at the commit vr/ports.json names
#   scripts/vr-port.sh check <folder>      would a VR change fit this checkout? exit 0 yes (or already in), 2 no
#   scripts/vr-port.sh apply <folder>      put it in (nothing is changed when none fits)
#
# A port downloaded by `fetch` gets its own change (vr/patches/<id>.patch), and
# gets it again, on clean files, when that change is newer than the one in it.
# Any other checkout gets the first change that merges into it without a conflict.
set -euo pipefail
here=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
mode=${1:-}
field() { python3 -c 'import json,sys; print(next((p[sys.argv[3]] for p in json.load(open(sys.argv[1]))["ports"] if p["id"]==sys.argv[2]), ""))' "$here/vr/ports.json" "$1" "$2"; }
sum() { sha256sum "$1" | cut -d' ' -f1; }

case "$mode" in
  fetch)
    id=${2:?a port id from vr/ports.json}
    url=$(field "$id" url) commit=$(field "$id" commit)
    [ -n "$url" ] && [ -n "$commit" ] || { echo "$id: nothing to download (no address or commit in vr/ports.json)"; exit 2; }
    to=$here/ports/$id
    mkdir -p "$to"
    [ -d "$to/.git" ] || git -C "$to" init -q
    if ! git -C "$to" cat-file -e "$commit^{commit}" 2>/dev/null; then
      echo "downloading $url ($commit)"
      git -C "$to" fetch -q --depth 1 "$url" "$commit"
    fi
    git -C "$to" rev-parse -q --verify HEAD >/dev/null || git -C "$to" -c advice.detachedHead=false checkout -q "$commit"
    echo "port: $to"
    ;;
  check | apply)
    port=$(cd "${2:?the folder of the port}" && pwd)
    git -C "$port" rev-parse --git-dir >/dev/null 2>&1 || { echo "$port is not a git checkout"; exit 2; }
    [ -f "$port/run.sh" ] || [ -f "$port/linux/run.sh" ] || { echo "$port has no run.sh: not a port of the game"; exit 2; }
    mark=$(git -C "$port" rev-parse --absolute-git-dir)/crusty-vr
    if [ "$(dirname "$port")" = "$here/ports" ]; then
      # One of ours: exactly the commit the change is made for.
      id=$(basename "$port")
      patch=$here/vr/patches/$id.patch
      [ -f "$patch" ] || { echo "VR: there is no VR change for $id yet"; exit 2; }
      if [ -f "$mark" ] && [ "$(cat "$mark")" = "$(sum "$patch")" ]; then echo "VR: in this port, up to date"; exit 0; fi
      if [ "$mode" = check ]; then echo "VR: the change for $id will be put in"; exit 0; fi
      # Back to the port's own files first (what git ignores stays: builds, caches, saves, run.conf).
      git -C "$port" reset -q --hard "$(field "$id" commit)"
      git -C "$port" clean -q -fd
      git -C "$port" apply "$patch"
      sum "$patch" > "$mark"
      echo "VR: put into $port"
      exit 0
    fi
    if grep -qs '_VR=' "$port/run.sh" "$port/linux/run.sh"; then echo "VR: already in this port"; exit 0; fi
    # Tried in a scratch copy of the port's files: git says a merge "applies"
    # even when it leaves conflicts, so those are counted there.
    trial=$(mktemp -d)
    trap 'git -C "$port" worktree remove --force "$trial" 2>/dev/null; rm -rf "$trial"' EXIT
    said=""
    for patch in "$here"/vr/patches/*.patch; do
      git -C "$port" worktree remove --force "$trial" 2>/dev/null || true
      git -C "$port" worktree add -q --detach "$trial" HEAD
      errors=$(git -C "$trial" apply --3way "$patch" 2>&1) || true
      unfit=$( { git -C "$trial" diff --name-only --diff-filter=U
        printf '%s\n' "$errors" | { grep '^error: .*: ' || true; } | { grep -v 'patch failed' || true; } | cut -d: -f2 | sed 's/^ *//'; } | sort -u)
      if [ -z "$unfit" ]; then
        if [ "$mode" = apply ]; then
          git -C "$port" apply --3way "$patch"
          echo "VR: the change made for $(basename "$patch" .patch) is put into $port (not committed there)"
        else
          echo "VR: the change made for $(basename "$patch" .patch) fits this port"
        fi
        exit 0
      fi
      said+="The change made for $(basename "$patch" .patch) does not fit. These files differ too much or are not there:"$'\n'
      said+=$(printf '%s\n' "$unfit" | sed 's/^/  /')$'\n'
    done
    printf 'VR: no VR change fits this port.\n%s' "$said"
    exit 2
    ;;
  *) echo "usage: vr-port.sh fetch <port id> | check <folder> | apply <folder>"; exit 1 ;;
esac
