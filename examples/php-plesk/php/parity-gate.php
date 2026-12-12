<?php
declare(strict_types=1);

/**
 * Compare a C-ABI redaction function with a PHP reference or expected corpus.
 *
 * Corpus: JSON array of {"input": "...", "expected": "..."} objects, or plain
 * strings when --reference is used. No secrets belong in the corpus.
 */

$options = getopt('', ['native:', 'corpus:', 'reference:', 'function::']);
$native = $options['native'] ?? '';
$corpusPath = $options['corpus'] ?? '';
$referencePath = $options['reference'] ?? '';
$function = $options['function'] ?? 'cotutorial_redact_secrets_v1';
if ($native === '' || $corpusPath === '' || !extension_loaded('FFI')) {
    fwrite(STDERR, "usage: parity-gate.php --native LIB --corpus FILE [--reference FILE] [--function NAME]\n");
    exit(2);
}
$reference = null;
if ($referencePath !== '') {
    $reference = require $referencePath;
    if (!is_callable($reference)) {
        fwrite(STDERR, "reference file must return a callable\n");
        exit(2);
    }
}
$ffi = FFI::cdef(<<<C
uint32_t cotutorial_kernel_abi_version(void);
int32_t {$function}(const uint8_t *input, size_t input_len, uint8_t *out_buf, size_t out_cap, size_t *out_len);
C, $native);
$corpus = json_decode((string)file_get_contents($corpusPath), true);
if (!is_array($corpus)) {
    fwrite(STDERR, "corpus must be a JSON array\n");
    exit(2);
}
$failures = 0;
foreach ($corpus as $entry) {
    $input = is_array($entry) ? (string)($entry['input'] ?? '') : (string)$entry;
    $expected = is_array($entry) ? (string)($entry['expected'] ?? '') : ($reference ? $reference($input) : null);
    if ($expected === null) {
        fwrite(STDERR, "missing expected value and no reference callable\n");
        exit(2);
    }
    $length = strlen($input);
    $buffer = $length > 0 ? FFI::new("uint8_t[$length]", false, false) : null;
    if ($length > 0) {
        FFI::memcpy($buffer, $input, $length);
    }
    $capacity = max(64, $length * 4 + 64);
    $output = FFI::new("uint8_t[$capacity]", false, false);
    $outputLength = FFI::new('size_t');
    $status = $ffi->{$function}($buffer, $length, $output, $capacity, FFI::addr($outputLength));
    $actual = $status === 0 ? FFI::string($output, $outputLength->cdata) : "ERROR:$status";
    if ($actual !== $expected) {
        fwrite(STDERR, "MISMATCH input=" . json_encode($input) . " expected=" . json_encode($expected) . " actual=" . json_encode($actual) . "\n");
        $failures++;
    }
}
if ($failures > 0) {
    exit(1);
}
echo "OK: parity corpus passed\n";
