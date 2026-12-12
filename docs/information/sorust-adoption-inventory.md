---
{
  "schema": "wellmanifest.docs/document/v2",
  "id": "sorust-adoption-inventory",
  "kind": "information",
  "version": 1,
  "title": "Sorust adoption inventory across ~/github",
  "status": "verified-local",
  "owner": "wellmanifest/sorust",
  "scope": "workspace",
  "updated": "2026-12-12",
  "priority": "P1",
  "evidence": [
    "wellmanifest/sorust",
    "cotutorial/cotutorial/pyproject.toml",
    "cotutorial/get-cotutorial-com/public/releases/manifest.json",
    "wellmanifest/cammesh/standards/standards.lock.json",
    "wellmanifest/wellman/src/wellman/sorust_pack_checker.py"
  ]
}
---

# Sorust adoption inventory across `~/github`

<!-- docs:section method -->
## Metoda

Przeszukano `~/github/*/*` (bez `.git`, `.venv`, `site-packages`, `target`,
`node_modules`) pod kątem:

- `build-backend = "sorust.backend"` / `sorust.rust_backend`,
- `[tool.sorust]`,
- `sorust-artifacts.json` i schematów `sorust.artifacts/*`,
- importów `sorust`, zależności `sorust[...]`,
- `wellmanifest/sorust` w rejestrach i dokumentacji,
- crate'ów `sorust-kernel` / `cotutorial-kernel`.

Traktowanie trafienia w katalog standardów (`standard-packs.json`) oraz
dokumentację jako **nie jest adopcją**. Adopcja oznacza użycie w budowaniu,
dystrybucji albo bramie jakości.

<!-- docs:section classification -->
## Klasyfikacja

| Klasa | Projekt | Dowód | Status |
| --- | --- | --- | --- |
| HOME / referencja | `wellmanifest/sorust` | `pyproject.toml`, `crates/sorust-kernel`, `src/sorust`, `src/sorust/php_component.py` | źródło standardu |
| Produkcyjny adopter | `cotutorial/cotutorial` | `build-backend = "sorust.backend"`, `[tool.sorust]`, `crates/cotutorial-kernel` | aktywny |
| Dystrybucja | `cotutorial/get-cotutorial-com` | `public/releases/manifest.json` zawiera `sorust-0.1.0-cp313-...whl` i SHA-256 | aktywna |
| Dokumentacja | `cotutorial/docs` | `docs/architecture/sorust-binary-architecture.md` | opis, nie build |
| Adopter FFI | `cotutorial/api` | `adapters/plesk_php/lib/native.php`, `config.php`, `scripts/build-native-component.py`, `cotutorial_kernel` | aktywny: pakiet `sorust.php-component/v1`, fallback PHP i test parytetu |
| Ocena / brama | `wellmanifest/cammesh` | `python/src/cammesh_reference/sorust_gate.py`, `standards/standards.lock.json` | `SOURCE_REVIEWED_NOT_ADOPTED`, decyzja `DO_NOT_ADOPT` na przypiętym `a03cc1f` |
| Narzędzie standardu | `wellmanifest/wellman` | `src/wellman/sorust_pack_checker.py`, routing w `src/wellman/adoption.py` | checker, nie konsument |
| Kopia / artefakt | `paxlet-com/CamMesh_projekty_gotowe_do_publikacji` | kopia drzewa CamMesh | nie jest żywym adopterem |
| Dowody / szkice | `wellmanifest/.recovery/sorust`, `wellmanifest/.planfile` | checkpointy i drafty | nie jest adopcją |
| PHP/Plesk | projekty z `sorust-php-plesk-adoption-matrix.md` | brak `[tool.sorust]` | planowane, nie wdrożone |

<!-- docs:section detail -->
## Szczegóły

### `cotutorial/cotutorial`

- `pyproject.toml`: `requires = ["sorust[build]==0.1.0", ...]`, `build-backend = "sorust.backend"`.
- `[tool.sorust]`: `cotutorial._compiled`, `crates/cotutorial-kernel`, `cotutorial_kernel`, ABI 1, zasoby.
- `crates/cotutorial-kernel`: `crate-type = ["cdylib"]`, ABI C v1.
- Runtime: `src/cotutorial/__init__.py` weryfikuje `sorust-artifacts.json` i SHA-256.
- To jedyny znaleziony projekt źródłowy, który realnie buduje się przez Sorust.

### `cotutorial/get-cotutorial-com`

- Publikuje wheel `sorust-0.1.0-cp313-cp313-linux_x86_64.whl` razem z `cotutorial`.
- Instalator testuje obecność wheela Sorust dla zgodnego interpretera.
- To adopter dystrybucji, nie buduje własnego modułu przez backend Sorust.

### `wellmanifest/cammesh`

- Posiada `sorust_gate.py` i pełny audyt standardów (`standards.lock.json`).
- Przypięty commit `a03cc1fc1e2e71c4735b215e0efc9dcacaffaccf`.
- `license_review = PENDING`, top-level `SOURCE_REVIEWED_NOT_ADOPTED`.
- Testy oczekują `DO_NOT_ADOPT` przy braku zatwierdzonej licencji, bez blokowania wydania bazowego.
- Nie ma katalogu `packaging/sorust-spike/` ani manifestu artefaktu — brak realnego builda.

### `wellmanifest/wellman`

- `sorust_pack_checker.py` sprawdza `[tool.sorust]`, ABI, `sorust-artifacts.json`,
  sumy oraz manifesty `sorust.php-component/v1` dla PHP/Plesk.
- `adoption.py` automatycznie kieruje projekt z `[tool.sorust]` albo
  `sorust-artifacts.json` PHP do standardu `wellmanifest/sorust`.
- To narzędzie egzekwujące standard, nie jego konsument.

### `wellmanifest/sorust`

- HOME standardu, źródło `sorust.backend`, `sorust.rust_backend`, ABI C v1, manifestów i testów.
- Rozszerzenie PHP/Plesk z tego worktree jest planem, nie adopcją w innych projektach.

<!-- docs:section non-adopters -->
## Fałszywe trafienia

- `wellmanifest/STANDARDS.md`, `.planfile`, `standard-packs.json` i `repos.manifest` wymieniają Sorust jako standard, ale nie budują nim.
- `wellmanifest/.recovery/sorust` i `paxlet-com/artifacts` to checkpointy, dowody i kopie wydań.
- `uri-pot`, `wellmanifest/project` i `cotutorial/docs` zawierają wyłącznie odniesienia dokumentacyjne.
- Żaden projekt PHP/Plesk nie ma jeszcze `[tool.sorust]` ani manifestu `sorust.php-component/v1`.

<!-- docs:section next -->
## Wnioski

1. Realny adopter build-time: **1** (`cotutorial/cotutorial`), plus FFI w `cotutorial/api`.
2. Adopter dystrybucji: **1** (`cotutorial/get-cotutorial-com`).
3. Ocena bez adopcji: **1** (`wellmanifest/cammesh`, `DO_NOT_ADOPT`).
4. Narzędzia standardu: **2** (`wellmanifest/sorust`, `wellmanifest/wellman`).
5. PHP/Plesk: **0** wdrożonych; lista planowanych w
   [`sorust-php-plesk-adoption-matrix.md`](sorust-php-plesk-adoption-matrix.md).

`wellman` ma checker i routing dla `sorust.php-component/v1`
(`ticket-175`/`ticket-176`), a Sorust ma runtime
`python -m sorust.php_component` (`ticket-028`). Następny krok: uruchomić
`wellman check` w projektach PHP/Plesk po potwierdzeniu profilu.
