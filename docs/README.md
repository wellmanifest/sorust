# Dokumentacja Sorust

- [Standard Sorust 0.1](information/sorust-binary-standard.md) — dwa artefakty, ABI, adopcja konsumentów, dowody testów i ograniczenia.

- [Sorust dla PHP i Pleska](information/sorust-php-plesk-standard.md) — profile ffi/extension/worker, manifest `sorust.php-component/v1`, konfiguracja Pleska, prywatność i scenariusz Cotutorial.
- [Schemat PHP component v1](schemas/sorust.php-component.v1.schema.json) — zamknięty manifest artefaktu PHP.
- [Macierz adopcji PHP/Plesk](information/sorust-php-plesk-adoption-matrix.md) — potwierdzone projekty, rekomendowane profile i audyt prywatności.
- [Inwentarz adopcji Sorust](information/sorust-adoption-inventory.md) — wszystkie znalezione zastosowania standardu w `~/github`, z rozróżnieniem build/dystrybucja/ocena/narzędzia.
- [Benchmark Sorust CPU/RAM/cold-start i parytet (Atlas r6.29 S04)](analysis/atlas-r629-s04-sorust-benchmark.md) — lokalny pomiar `bytes.split()` vs Cython (call/prepared) vs Rust C ABI na `linux-x86_64` ([dane JSON](analysis/atlas-r629-s04-sorust-benchmark.json)).
