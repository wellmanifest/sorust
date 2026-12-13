"""Deterministic native/worker/fallback parity corpus and runner for PHP."""

from __future__ import annotations

import argparse
import base64
import ctypes
import hashlib
import json
import os
from pathlib import Path
import random
import socket
import subprocess
import tempfile
import threading
from typing import Any, Iterable

from .php_component import PhpComponentError, verify_php_component

PARITY_MODES = ("native", "worker", "fallback")
_ASCII_SEPARATORS = frozenset((9, 10, 11, 12, 13, 32))

__all__ = [
    "PARITY_MODES",
    "ParityError",
    "SorustPhpWorkerServer",
    "default_token_corpus",
    "load_corpus",
    "main",
    "reference_count_ascii_tokens",
    "run_parity_suite",
    "run_php_parity",
]


class ParityError(RuntimeError):
    """Raised when parity configuration, artifacts or PHP runtime fail."""


def reference_count_ascii_tokens(data: bytes) -> int:
    """Byte-exact Python reference matching `crates/sorust-kernel`."""
    count = 0
    inside = False
    for byte in data:
        separator = byte in _ASCII_SEPARATORS
        if not separator and not inside:
            count += 1
        inside = not separator
    return count


def default_token_corpus(*, size: int = 200) -> list[dict[str, Any]]:
    """Build deterministic edge-case and seeded corpus without secrets."""
    raw_samples: list[tuple[str, bytes]] = [
        ("empty", b""),
        ("single-space", b" "),
        ("single-tab", b"\t"),
        ("single-lf", b"\n"),
        ("single-vt", b"\x0b"),
        ("single-ff", b"\x0c"),
        ("single-cr", b"\r"),
        ("all-separators", b" \t\n\x0b\x0c\r   \t\r\n "),
        ("single-char", b"a"),
        ("nul-only", b"\x00"),
        ("utf8-nbsp", b"\xc2\xa0"),
        ("high-byte", b"\xff"),
        ("mixed-nonascii", b"\x00 \xff\xc2\xa0alpha\tbeta\r\ngamma"),
        ("leading-trailing", b"  one\ttwo\nthree\r\nfour  "),
        ("dense-sep", b"x     y\t\t\tz\x0b\x0cw\r\rv"),
        ("punctuation", b"a,b;c:d/e?f=g&h+i_j-k.l"),
        ("long-4k", b" ".join(f"item{i}".encode("ascii") for i in range(600))),
    ]
    rng = random.Random(20261213)
    alphabet = b"abc012XYZ_-.,:/!\x00\xc2\xa0\xff \t\n\x0b\x0c\r"
    while len(raw_samples) < size:
        idx = len(raw_samples)
        length = rng.randint(0, 96)
        payload = bytes(alphabet[rng.randrange(len(alphabet))] for _ in range(length))
        raw_samples.append((f"seed-{idx:03d}", payload))
    cases: list[dict[str, Any]] = []
    for cid, payload in raw_samples[:size]:
        cases.append({"id": cid, "input_b64": base64.b64encode(payload).decode("ascii"), "expected": reference_count_ascii_tokens(payload)})
    return cases


def load_corpus(path: str | Path | None = None) -> list[dict[str, Any]]:
    """Load and normalize a parity corpus JSON file or return the default."""
    if path is None:
        return default_token_corpus()
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ParityError("corpus must be a non-empty JSON array")
    cases: list[dict[str, Any]] = []
    for index, item in enumerate(raw):
        if isinstance(item, str):
            payload = item.encode("utf-8")
            cid = f"case-{index:03d}"
            expected = reference_count_ascii_tokens(payload)
        elif isinstance(item, dict):
            cid = str(item.get("id") or f"case-{index:03d}")
            if isinstance(item.get("input_b64"), str):
                payload = base64.b64decode(item["input_b64"], validate=True)
            elif isinstance(item.get("input"), str):
                payload = item["input"].encode("utf-8")
            else:
                raise ParityError(f"corpus entry {index} missing input/input_b64")
            expected_raw = item.get("expected")
            expected = reference_count_ascii_tokens(payload) if expected_raw is None else int(expected_raw)
        else:
            raise ParityError(f"corpus entry {index} must be object or string")
        cases.append({"id": cid, "input_b64": base64.b64encode(payload).decode("ascii"), "expected": expected})
    return cases


class _NativeKernelBinding:
    """Thin ctypes wrapper for sorust-kernel count_ascii_tokens ABI v1."""

    def __init__(self, library: Path) -> None:
        lib = ctypes.CDLL(str(library))
        self._abi = lib.sorust_abi_version
        self._abi.argtypes = []
        self._abi.restype = ctypes.c_uint32
        self._count = lib.sorust_count_ascii_tokens_v1
        self._count.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t, ctypes.POINTER(ctypes.c_uint64)]
        self._count.restype = ctypes.c_int32

    def abi_version(self) -> int:
        return int(self._abi())

    def count_ascii_tokens(self, payload: bytes) -> int:
        output = ctypes.c_uint64(0)
        length = len(payload)
        buf = (ctypes.c_uint8 * length).from_buffer_copy(payload) if length else None
        status = int(self._count(buf, length, ctypes.byref(output)))
        if status != 0:
            raise ParityError(f"sorust_count_ascii_tokens_v1 returned error {status}")
        return int(output.value)


class SorustPhpWorkerServer:
    """AF_UNIX NDJSON worker backed by `libsorust_kernel` for parity tests."""

    def __init__(
        self,
        library: str | Path,
        socket_path: str | Path,
        *,
        drift_offset: int = 0,
        broken_response: bool = False,
        abi_override: int | None = None,
    ) -> None:
        self.library = Path(library).resolve()
        self.socket_path = Path(socket_path)
        self.drift_offset = drift_offset
        self.broken_response = broken_response
        self.abi_override = abi_override
        self._kernel = _NativeKernelBinding(self.library)
        self._sock: socket.socket | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> Path:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        if self.socket_path.exists():
            self.socket_path.unlink()
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(str(self.socket_path))
        os.chmod(self.socket_path, 0o600)
        srv.listen(32)
        srv.settimeout(0.2)
        self._sock = srv
        self._stop.clear()
        self._thread = threading.Thread(target=self._serve_loop, daemon=True)
        self._thread.start()
        return self.socket_path

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError:
                pass

    def __enter__(self) -> SorustPhpWorkerServer:
        self.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.stop()

    def _serve_loop(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle_conn, args=(conn,), daemon=True).start()

    def _handle_conn(self, conn: socket.socket) -> None:
        with conn:
            conn.settimeout(2.0)
            reader = conn.makefile("r", encoding="utf-8")
            for raw_line in reader:
                line = raw_line.strip()
                if not line:
                    continue
                if self.broken_response:
                    conn.sendall(b"{broken-json\n")
                    continue
                reply = self._dispatch(line)
                conn.sendall((json.dumps(reply) + "\n").encode("utf-8"))

    def _dispatch(self, line: str) -> dict[str, Any]:
        try:
            req = json.loads(line)
        except ValueError as error:
            return {"ok": False, "error": f"invalid JSON: {error}"}
        abi = self.abi_override if self.abi_override is not None else self._kernel.abi_version()
        op = req.get("op")
        if op == "health":
            return {"ok": True, "mode": "worker", "abi_version": abi}
        if op == "count_ascii_tokens":
            try:
                payload = base64.b64decode(req["input_b64"], validate=True)
            except (KeyError, ValueError, TypeError) as error:
                return {"ok": False, "abi_version": abi, "error": f"bad input: {error}"}
            tokens = self._kernel.count_ascii_tokens(payload) + self.drift_offset
            return {"ok": True, "mode": "worker", "abi_version": abi, "tokens": tokens}
        return {"ok": False, "abi_version": abi, "error": f"unknown op: {op}"}


_PHP_RUNNER_SCRIPT = r"""<?php
declare(strict_types=1);

function sorust_php_ref_count_ascii_tokens(string $bytes): int {
    $count = 0; $inside = false; $len = strlen($bytes);
    for ($i = 0; $i < $len; $i++) {
        $ord = ord($bytes[$i]);
        $sep = ($ord === 32) || ($ord >= 9 && $ord <= 13);
        if (!$sep && !$inside) { $count++; }
        $inside = !$sep;
    }
    return $count;
}

function sorust_worker_rpc($sock, array $req): array {
    if (@fwrite($sock, json_encode($req) . "\n") === false) { return ['ok' => false, 'error' => 'socket write failed']; }
    $line = @fgets($sock);
    if ($line === false) { return ['ok' => false, 'error' => 'socket EOF']; }
    $decoded = json_decode(trim($line), true);
    return is_array($decoded) ? $decoded : ['ok' => false, 'error' => 'invalid worker JSON'];
}

$cfg = json_decode((string)stream_get_contents(STDIN), true);
if (!is_array($cfg)) { fwrite(STDERR, "invalid config JSON\n"); exit(2); }

$mode = (string)($cfg['mode'] ?? '');
$library = (string)($cfg['library'] ?? '');
$socketPath = (string)($cfg['socket_path'] ?? '');
$cases = is_array($cfg['cases'] ?? null) ? $cfg['cases'] : [];
$total = count($cases); $passed = 0; $failed = 0; $fallbackCount = 0;
$fallbackReasons = []; $mismatches = []; $abiVersion = null; $topError = null; $ffi = null; $sock = null;

$addReason = static function (string $reason) use (&$fallbackReasons): void {
    if ($reason !== '' && !in_array($reason, $fallbackReasons, true)) { $fallbackReasons[] = $reason; }
};

$initWorker = static function (string $path) use (&$abiVersion): array {
    if ($path === '') { return [null, 'missing socket_path']; }
    $errno = 0; $errstr = '';
    $s = @stream_socket_client('unix://' . $path, $errno, $errstr, 1.0);
    if ($s === false) { return [null, 'socket unavailable: ' . ($errstr ?: (string)$errno)]; }
    stream_set_timeout($s, 2);
    $health = sorust_worker_rpc($s, ['op' => 'health']);
    if (!($health['ok'] ?? false)) { @fclose($s); return [null, (string)($health['error'] ?? 'worker health failed')]; }
    $abiVersion = isset($health['abi_version']) ? (int)$health['abi_version'] : null;
    if ($abiVersion !== 1) { @fclose($s); return [null, 'worker ABI mismatch: ' . json_encode($abiVersion)]; }
    return [$s, null];
};

if ($mode === 'native') {
    if (!extension_loaded('FFI')) { $topError = 'PHP FFI extension not loaded'; }
    elseif ($library === '' || !is_file($library) || is_link($library)) { $topError = 'native library missing or unsafe'; }
    else {
        $ffi = FFI::cdef(<<<'C'
uint32_t sorust_abi_version(void);
int32_t sorust_count_ascii_tokens_v1(const uint8_t *input, size_t length, uint64_t *output);
C, $library);
        $abiVersion = (int)$ffi->sorust_abi_version();
        if ($abiVersion !== 1) { $topError = 'native ABI mismatch: ' . $abiVersion; }
    }
} elseif ($mode === 'worker') {
    [$sock, $topError] = $initWorker($socketPath);
} elseif ($mode === 'fallback') {
    if ($socketPath !== '') { [$sock, $reason] = $initWorker($socketPath); if ($reason !== null) { $addReason($reason); } }
    else { $addReason('no worker socket configured; using PHP reference'); }
} else { $topError = 'unsupported mode: ' . $mode; }

if ($topError !== null) { $failed = $total; }
else {
    foreach ($cases as $entry) {
        $cid = (string)($entry['id'] ?? 'unknown');
        $bytes = base64_decode((string)($entry['input_b64'] ?? ''), true);
        if ($bytes === false) { $failed++; $mismatches[] = ['id' => $cid, 'reason' => 'invalid base64']; continue; }
        $expected = (int)($entry['expected'] ?? 0);
        $refCount = sorust_php_ref_count_ascii_tokens($bytes);
        $actual = null;
        if ($mode === 'native') {
            $len = strlen($bytes);
            $buf = $len > 0 ? FFI::new("uint8_t[$len]", false, false) : null;
            if ($len > 0) { FFI::memcpy($buf, $bytes, $len); }
            $out = FFI::new('uint64_t');
            $rc = (int)$ffi->sorust_count_ascii_tokens_v1($buf, $len, FFI::addr($out));
            if ($rc !== 0) { $failed++; $mismatches[] = ['id' => $cid, 'expected' => $expected, 'actual' => "ERROR:$rc", 'ref' => $refCount]; continue; }
            $actual = (int)$out->cdata;
        } elseif ($mode === 'worker') {
            $resp = sorust_worker_rpc($sock, ['op' => 'count_ascii_tokens', 'input_b64' => (string)$entry['input_b64']]);
            if (!($resp['ok'] ?? false) || (int)($resp['abi_version'] ?? 0) !== 1 || !isset($resp['tokens'])) {
                $failed++; $mismatches[] = ['id' => $cid, 'expected' => $expected, 'actual' => $resp['error'] ?? 'worker response invalid', 'ref' => $refCount]; continue;
            }
            $actual = (int)$resp['tokens'];
        } else {
            if ($sock !== null) {
                $resp = sorust_worker_rpc($sock, ['op' => 'count_ascii_tokens', 'input_b64' => (string)$entry['input_b64']]);
                if (($resp['ok'] ?? false) && (int)($resp['abi_version'] ?? 0) === 1 && isset($resp['tokens'])) { $actual = (int)$resp['tokens']; }
                else { @fclose($sock); $sock = null; $addReason((string)($resp['error'] ?? 'worker response invalid')); $fallbackCount++; $actual = $refCount; }
            } else { $fallbackCount++; $actual = $refCount; }
        }
        if ($actual !== $expected || $actual !== $refCount) {
            $failed++; $mismatches[] = ['id' => $cid, 'expected' => $expected, 'actual' => $actual, 'ref' => $refCount];
        } else { $passed++; }
    }
}
if ($sock !== null) { @fclose($sock); }

echo json_encode([
    'schema' => 'sorust.php-parity-report/v1',
    'ok' => ($topError === null && $failed === 0),
    'mode' => $mode, 'total' => $total, 'passed' => $passed, 'failed' => $failed,
    'fallback_count' => $fallbackCount, 'fallback_reasons' => $fallbackReasons,
    'abi_version' => $abiVersion, 'error' => $topError, 'mismatches' => array_slice($mismatches, 0, 20),
], JSON_UNESCAPED_SLASHES) . "\n";
"""


def _resolve_library_from_package(package_dir: Path, expected_mode: str | None = None) -> Path:
    manifest = verify_php_component(package_dir)
    if expected_mode is not None and manifest["php"]["mode"] != expected_mode:
        raise ParityError(f"package mode {manifest['php']['mode']} does not match {expected_mode}")
    return package_dir.resolve() / manifest["artifacts"][0]["path"]


def run_php_parity(
    *,
    mode: str,
    library: str | Path | None = None,
    package_dir: str | Path | None = None,
    socket_path: str | Path | None = None,
    corpus: list[dict[str, Any]] | None = None,
    php_bin: str = "php",
) -> dict[str, Any]:
    """Execute one parity mode (`native`, `worker`, or `fallback`) via PHP CLI."""
    if mode not in PARITY_MODES:
        raise ParityError(f"unsupported parity mode: {mode}")
    resolved_library: Path | None = Path(library).resolve() if library else None
    if package_dir is not None:
        pkg_mode = {"native": "ffi", "worker": "worker"}.get(mode)
        try:
            pkg_artifact = _resolve_library_from_package(Path(package_dir), expected_mode=pkg_mode)
        except PhpComponentError as error:
            raise ParityError(f"manifest verification failed: {error}") from error
        if resolved_library is None:
            resolved_library = pkg_artifact
    cases = corpus if corpus is not None else default_token_corpus()
    payload = {
        "mode": mode,
        "library": str(resolved_library) if resolved_library else "",
        "socket_path": str(socket_path) if socket_path else "",
        "cases": cases,
    }
    proc = _invoke_php_runner(php_bin, payload)
    if proc.returncode != 0:
        raise ParityError(f"PHP parity runner failed ({proc.returncode}): {proc.stderr.strip()}")
    try:
        report = json.loads(proc.stdout)
    except ValueError as error:
        raise ParityError(f"invalid PHP runner output: {error}; stdout={proc.stdout!r}") from error
    return report


def _invoke_php_runner(php_bin: str, payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    with tempfile.NamedTemporaryFile("w", suffix=".php", encoding="utf-8", delete=False) as handle:
        handle.write(_PHP_RUNNER_SCRIPT)
        script_path = Path(handle.name)
    try:
        return subprocess.run(
            [php_bin, "-d", "ffi.enable=true", str(script_path)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        script_path.unlink(missing_ok=True)


def run_parity_suite(
    *,
    library: str | Path,
    package_dir: str | Path | None = None,
    corpus: list[dict[str, Any]] | None = None,
    modes: Iterable[str] = PARITY_MODES,
    socket_path: str | Path | None = None,
    php_bin: str = "php",
) -> dict[str, Any]:
    """Run all requested parity modes and aggregate results."""
    selected = tuple(modes)
    if not selected:
        raise ParityError("at least one mode must be specified")
    cases = corpus if corpus is not None else default_token_corpus()
    lib_path = Path(library).resolve()
    corpus_digest = hashlib.sha256(json.dumps(cases, sort_keys=True).encode("utf-8")).hexdigest()
    reports: dict[str, dict[str, Any]] = {}

    for mode in selected:
        if mode == "worker" and socket_path is None:
            with tempfile.TemporaryDirectory(prefix="sorust-worker-") as tmp_dir:
                sock = Path(tmp_dir) / "native.sock"
                with SorustPhpWorkerServer(lib_path, sock):
                    reports[mode] = run_php_parity(mode="worker", library=lib_path, socket_path=sock, corpus=cases, php_bin=php_bin)
        elif mode == "fallback" and socket_path is None:
            with tempfile.TemporaryDirectory(prefix="sorust-fallback-") as tmp_dir:
                reports[mode] = run_php_parity(mode="fallback", library=lib_path, socket_path=Path(tmp_dir) / "absent.sock", corpus=cases, php_bin=php_bin)
        else:
            reports[mode] = run_php_parity(mode=mode, library=lib_path, package_dir=package_dir, socket_path=socket_path, corpus=cases, php_bin=php_bin)

    overall_ok = all(bool(item.get("ok")) for item in reports.values())
    return {
        "schema": "sorust.php-parity-report/v1",
        "ok": overall_ok,
        "modes": list(selected),
        "corpus_size": len(cases),
        "corpus_sha256": corpus_digest,
        "results": reports,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Sorust native/worker/fallback PHP parity checks")
    parser.add_argument("--library", type=Path, required=True, help="Path to libsorust_kernel shared library")
    parser.add_argument("--package-dir", type=Path, help="Optional verified sorust.php-component/v1 package directory")
    parser.add_argument("--corpus", type=Path, help="Optional JSON parity corpus file")
    parser.add_argument("--modes", default=",".join(PARITY_MODES), help="Comma-separated modes: native,worker,fallback")
    parser.add_argument("--socket-path", type=Path, help="Optional existing Unix socket for worker/fallback")
    parser.add_argument("--php", default="php", help="PHP CLI binary")
    parser.add_argument("--json", action="store_true", help="Emit full JSON report")
    args = parser.parse_args(argv)
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    try:
        cases = load_corpus(args.corpus)
        suite = run_parity_suite(library=args.library, package_dir=args.package_dir, corpus=cases, modes=modes, socket_path=args.socket_path, php_bin=args.php)
    except ParityError as error:
        print(json.dumps({"schema": "sorust.php-parity-report/v1", "ok": False, "error": str(error)}))
        return 1
    if args.json:
        print(json.dumps(suite, indent=2, sort_keys=True))
    else:
        parts = [f"{m}=ok({r['passed']}/{r['total']})" if r["ok"] else f"{m}=FAIL({r['failed']}/{r['total']})"
                 for m, r in suite["results"].items()]
        status = "OK" if suite["ok"] else "FAIL"
        print(f"{status}: corpus={suite['corpus_size']} " + " ".join(parts))
    return 0 if suite["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
