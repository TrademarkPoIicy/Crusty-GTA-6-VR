#!/usr/bin/env bash
# For whoever develops the VR mode: writes a port's VR change (vr/patches/<id>.patch)
# from a checkout of that port that has the VR mode in it, as everything that
# checkout's HEAD has on top of the commit vr/ports.json names for the port.
#
#   tools/make-patch.sh <port id> <checkout with VR>
set -euo pipefail
here=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
id=${1:?a port id from vr/ports.json}
dev=$(cd "${2:?the checkout with the VR mode}" && pwd)
commit=$(python3 -c 'import json,sys; print(next(p["commit"] for p in json.load(open(sys.argv[1]))["ports"] if p["id"]==sys.argv[2]))' "$here/vr/ports.json" "$id")
[ -n "$commit" ] || { echo "vr/ports.json names no commit for $id"; exit 1; }
[ -z "$(git -C "$dev" status --porcelain)" ] || { echo "$dev has uncommitted changes: commit them first"; exit 1; }
# Without the pages and tools that live in this repository, not in the port.
git -C "$dev" diff --binary "$commit" HEAD -- . ':!README.md' ':!TODO.md' ':!.gitignore' ':!crusty' ':!crusty.sh' \
  ':!install-crusty.sh' ':!get-crusty.sh' ':!scripts/vr-port.sh' ':!scripts/vr-deps.sh' ':!docs/VR-NOTES.md' \
  > "$here/vr/patches/$id.patch"
echo "vr/patches/$id.patch: $(grep -c '^diff --git' "$here/vr/patches/$id.patch") files, from $(git -C "$dev" rev-parse --short HEAD)"
