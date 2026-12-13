#!/usr/bin/env bash
# Read-only privacy audit entrypoint for the 14 PHP/Plesk adopter repositories.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
matrix_path="$repo_root/docs/information/sorust-php-plesk-adoption-matrix.md"

if [[ -f "$repo_root/src/sorust/privacy_audit.py" ]]; then
  export PYTHONPATH="$repo_root/src${PYTHONPATH:+:$PYTHONPATH}"
  exec "${PYTHON:-python3}" -m sorust.privacy_audit --matrix "$matrix_path" "$@"
fi

exec bash "$repo_root/examples/php-plesk/private-audit.sh"
