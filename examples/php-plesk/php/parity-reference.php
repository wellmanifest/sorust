<?php
declare(strict_types=1);

return static function (string $input): string {
    return (string)preg_replace('/(Authorization:\s*Bearer\s+)[^\s"\']+/i', '$1[REDACTED:bearer]', $input);
};
