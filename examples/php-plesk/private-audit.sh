#!/usr/bin/env bash
# Read-only privacy audit for the confirmed PHP/Plesk adopter repositories.
set -euo pipefail

repos=(
  twinerd/www-twinerd-com
  lockerless/lockerless-com
  tellmesh/tellmesh-com
  personauth/personauth-com
  cotermin/cotermin-com
  heyasa/app-heyasa-com
  heyasa/www-heyasa-com
  heyasa/www-paxlet-com
  cotutorial/api
  semcod/www
  oqlos/www
  digitaltwin-run/www
  wronai/www
  fin-officer/www
)

command -v gh >/dev/null || { echo "gh is required" >&2; exit 2; }
status=0
for repo in "${repos[@]}"; do
  visibility="$(gh repo view "$repo" --json visibility -q .visibility 2>/dev/null || echo UNKNOWN)"
  if [[ "$visibility" != "PRIVATE" ]]; then
    echo "FAIL: $repo is $visibility" >&2
    status=1
  else
    echo "OK: $repo PRIVATE"
  fi
done
exit "$status"
