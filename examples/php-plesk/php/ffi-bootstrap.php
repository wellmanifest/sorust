<?php
declare(strict_types=1);

/**
 * Minimal PHP FFI bootstrap for a Sorust C ABI v1 library.
 *
 * Set SORUST_PHP_LIBRARY or pass the library path explicitly. The local PHP
 * process must allow FFI (ffi.enable=preload or a dedicated FPM pool).
 */

final class SorustKernel
{
    private FFI $ffi;

    public function __construct(string $library)
    {
        if (!extension_loaded('FFI')) {
            throw new RuntimeException('PHP FFI extension is not loaded');
        }
        if (!is_file($library) || is_link($library) || !is_readable($library)) {
            throw new RuntimeException('Native library is missing or unsafe');
        }
        $this->ffi = FFI::cdef(<<<'C'
uint32_t sorust_abi_version(void);
int32_t sorust_count_ascii_tokens_v1(const uint8_t *input, size_t length, uint64_t *output);
C, $library);
        if ($this->ffi->sorust_abi_version() !== 1) {
            throw new RuntimeException('Native ABI mismatch');
        }
    }

    public function countAsciiTokens(string $value): int
    {
        $length = strlen($value);
        $input = $length > 0 ? FFI::new("uint8_t[$length]", false, false) : null;
        if ($length > 0) {
            FFI::memcpy($input, $value, $length);
        }
        $output = FFI::new('uint64_t');
        $status = $this->ffi->sorust_count_ascii_tokens_v1(
            $input,
            $length,
            FFI::addr($output)
        );
        if ($status !== 0) {
            throw new RuntimeException('Native kernel rejected input: ' . $status);
        }
        return (int) $output->cdata;
    }
}

if (PHP_SAPI === 'cli' && realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === __FILE__) {
    $library = getenv('SORUST_PHP_LIBRARY') ?: ($argv[1] ?? '');
    $kernel = new SorustKernel($library);
    echo $kernel->countAsciiTokens("one two\tthree"), PHP_EOL;
}
