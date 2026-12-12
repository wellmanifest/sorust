#!/usr/bin/env bash
# Build the Sorust kernel and prove the PHP FFI profile on this host.
set -euo pipefail

root="$(cd "$(dirname "$0")/../.." && pwd)"
crate="$root/crates/sorust-kernel"
php_bin="${PHP:-php}"

command -v cargo >/dev/null || { echo "cargo is required" >&2; exit 2; }
command -v "$php_bin" >/dev/null || { echo "php is required" >&2; exit 2; }
"$php_bin" -m | grep -qi '^ffi$' || { echo "PHP FFI extension is not loaded" >&2; exit 2; }

cargo build --quiet --release --manifest-path "$crate/Cargo.toml"
library="$crate/target/release/libsorust_kernel.so"
[[ -f "$library" ]] || { echo "missing $library" >&2; exit 2; }

result="$("$php_bin" -d ffi.enable=true "$root/examples/php-plesk/php/ffi-bootstrap.php" "$library")"
[[ "$result" == "3" ]] || { echo "unexpected FFI result: $result" >&2; exit 1; }
echo "OK: PHP FFI loaded $library and returned $result"
