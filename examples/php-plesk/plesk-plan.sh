#!/usr/bin/env bash
# Plan a Sorust PHP/Plesk deployment. This script never edits php.ini or reloads Plesk.
set -euo pipefail

manifest=""
package_dir=""
target="/opt/twinerd/php"

while (($#)); do
  case "$1" in
    --manifest) manifest="$2"; shift 2 ;;
    --package-dir) package_dir="$2"; shift 2 ;;
    --target) target="$2"; shift 2 ;;
    *) echo "usage: $0 --manifest FILE --package-dir DIR [--target DIR]" >&2; exit 2 ;;
  esac
done

if [[ -z "$manifest" || -z "$package_dir" ]]; then
  echo "manifest and package-dir are required" >&2
  exit 2
fi

python3 "$(dirname "$0")/verify-manifest.py" "$package_dir"

version="$(python3 - <<'PY' "$manifest"
import json,sys
m=json.load(open(sys.argv[1]))
print(m["platform"] + "-" + m["source_sha256"][:12])
PY
)"

cat <<EOF
DRY RUN: Sorust PHP/Plesk deployment plan
  package:      $package_dir
  target:       $target
  release:      $target/releases/$version
  current:      $target/current -> releases/$version
  artifact:     $(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["artifacts"][0]["path"])' "$manifest")
  php mode:     $(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["php"]["mode"])' "$manifest")

Steps:
  1. install -d -o root -g root -m 0755 "$target/releases/$version"
  2. copy verified _native/ or _bin/ payload and sorust-artifacts.json
  3. ln -sfn "releases/$version" "$target/current"
  4. add one of the php.ini directives for the selected mode:
       ffi:       ffi.enable=preload (or dedicated pool) + opcache.preload
       extension: extension=$target/current/<artifact>
       worker:    systemd unit with unix socket /run/twinerd/native.sock
  5. reload the exact Plesk PHP-FPM service or worker, then verify ABI.
  6. on any failure restore the previous "current" symlink.
EOF
