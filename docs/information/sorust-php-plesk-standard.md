---
{
  "schema": "wellmanifest.docs/document/v2",
  "id": "sorust-php-plesk-standard",
  "kind": "information",
  "version": 1,
  "title": "Sorust dla PHP i Pleska",
  "status": "proposed",
  "owner": "wellmanifest/sorust",
  "scope": "standard",
  "updated": "2026-12-12",
  "priority": "P1",
  "evidence": [
    "docs/schemas/sorust.php-component.v1.schema.json",
    "examples/php-plesk/",
    "https://github.com/wellmanifest/sorust",
    "https://github.com/cotutorial/api/tree/main/adapters/plesk_php"
  ]
}
---

# Sorust dla PHP i Pleska

<!-- docs:section purpose -->
## Cel

Rozszerzyć standard Sorust o projekty, których kod źródłowy pozostaje w PHP,
a które działają na Plesku. Celem nie jest przepisywanie całej aplikacji:
Sorust wydziela tylko mierzalne, CPU-bound jądra Rust i dostarcza je jako
weryfikowalne binarki. PHP pozostaje warstwą HTTP, sesji i uprawnień.

<!-- docs:section profiles -->
## Profile wykonania

| Profil | Artefakt | Kiedy wybrać | Wymagania Plesk |
| --- | --- | --- | --- |
| **`ffi`** | `php-ffi-cdylib` + nagłówek C | gorące, czyste funkcje: walidacja, hashe, redakcja, parsowanie | rozszerzenie PHP `ffi`, kontrolowany `ffi.enable` w puli PHP-FPM |
| **`extension`** | `php-extension` | ten sam gorący kod ma być wywoływany bez `FFI` i bez narzutu `cdef` | dokładny PHP API/ZTS, binarka na każdą wersję PHP |
| **`worker`** | `php-worker` | I/O, SSH, Lockerless/TellMesh, Plesk XML-RPC, długie zadania | systemd lub usługa Plesk; PHP łączy się przez gniazdo Unix |

Zasady wyboru:

1. Domyślnie wybierz `worker` dla operacji I/O i wszystkiego, co dotyka
   sekretów. Proces PHP nigdy nie trzyma hasła, klucza SSH ani dzierżawy.
2. `ffi` wybierz tylko po profilowaniu, gdy funkcja jest wywoływana często i
   praca jest CPU-bound. Biblioteka jest ładowana do procesu PHP-FPM.
3. `extension` wybierz, gdy `ffi.enable` jest niedostępne, a organizacja może
   utrzymywać binarki dla każdej wersji PHP i architektury.

Nie stosuj `exec()`/`shell_exec()` na żądanie HTTP jako transportu do Pythona
ani do workera. Jeden proces na żądanie jest wolny, trudny do ograniczenia i
zwiększa ryzyko wycieku argumentów.

<!-- docs:section manifest -->
## Manifest `sorust.php-component/v1`

Każdy pakiet PHP ma jeden manifest i dokładnie jeden artefakt wykonawczy:

```json
{
  "schema": "sorust.php-component/v1",
  "abi_version": 1,
  "package": "twinerd_php",
  "platform": "linux_x86_64",
  "rustc": "1.97.1",
  "source_sha256": "<64 hex>",
  "php": {
    "mode": "ffi",
    "min_version": "8.1",
    "max_version": "8.4"
  },
  "headers": [
    {"path": "_native/twinerd_ffi.h", "sha256": "<64 hex>"}
  ],
  "artifacts": [
    {"kind": "php-ffi-cdylib", "path": "_native/libtwinerd_ffi.so", "sha256": "<64 hex>"}
  ]
}
```

Wymagania:

- `mode: extension` wymaga `php.api` (liczbowy identyfikator API) i `php.zts`.
- `mode: ffi` wymaga co najmniej jednego nagłówka C.
- `mode: worker` ma pustą listę nagłówków, a binarka leży w `_bin/`.
- Ścieżki są bezpośrednie i kanoniczne; żadnych `..`, symlinków ani
  zagnieżdżonych katalogów poza `_native/` i `_bin/`.
- Manifest jest zamknięty: nieznane pola są błędem.
- Sumy SHA-256 obejmują dokładne bajty, które trafiają na serwer.
- Schemat: [`docs/schemas/sorust.php-component.v1.schema.json`](../schemas/sorust.php-component.v1.schema.json).

Weryfikacja przed wdrożeniem:

```bash
python -m sorust.php_component build/php-component
```

Równoważne API:

```python
from sorust.php_component import verify_php_component

manifest = verify_php_component("build/php-component")
```

Przykładowy samodzielny walidator pozostaje w
[`examples/php-plesk/verify-manifest.py`](../../examples/php-plesk/verify-manifest.py),
ale wdrożenie powinno używać modułu runtime. Brak zgodności blokuje wdrożenie.

<!-- docs:section plesk -->
## Konfiguracja Pleska

### 1. Wybierz wersję PHP i pulę

Na Plesku każda domena może mieć własny handler PHP. Sprawdź dostępne wersje:

```bash
plesk bin php_handler --list
```

Ustaw dla domeny docelowej jedną wersję PHP i jedną pulę PHP-FPM. Nie mieszaj
wersji PHP w jednej puli. Dla profilu `extension` zapisz dokładny `api` i `zts`
z `php -i`; binarka dla innej wersji nie może zostać załadowana.

### 2. Zainstaluj artefakt poza katalogiem publicznym

Docelowy układ:

```text
/opt/twinerd/php/
  releases/<version>/
    _native/libtwinerd_ffi.so
    _native/twinerd_ffi.h
    sorust-artifacts.json
  current -> releases/<version>
```

Katalogi są root-owned, biblioteki `0644`, katalogi `0755`. PHP-FPM ma prawo
tylko czytać. Nie umieszczaj manifestu ani bibliotek w `httpdocs/`.
Wdrożenie jest atomowe: nowy katalog `releases/<version>`, weryfikacja sum,
potem podmiana symlinku `current`. Rollback to przywrócenie poprzedniego
symlinku.

### 3. Profil `ffi`

`FFI` jest rozszerzeniem PHP. Na Plesku sprawdź:

```bash
php -m | grep -i ffi
plesk bin php_handler --list
```

W ustawieniach PHP domeny (Plesk → Domeny → Ustawienia PHP → Dodatkowa
konfiguracja) dodaj wpis zależny od polityki hosta:

```ini
; Tylko dla dedykowanej puli tej domeny.
ffi.enable=true
; Alternatywa o węższym zakresie: preload + opcache.preload.
; ffi.enable=preload
; opcache.preload=/opt/twinerd/php/current/preload.php
```

Preferuj `preload` na współdzielonym Plesku. `ffi.enable=true` włączaj tylko w
dedykowanej puli i tylko gdy nie ma innej opcji. Po zmianie przeładuj FPM:

```bash
systemctl reload plesk-php84-fpm   # nazwa usługi zależy od wersji PHP
```

Wrapper PHP:

```php
<?php
$lib = '/opt/twinerd/php/current/_native/libtwinerd_ffi.so';
$ffi = FFI::cdef(<<<'C'
uint32_t sorust_abi_version(void);
int32_t sorust_count_ascii_tokens_v1(const uint8_t *input, size_t length, uint64_t *output);
C, $lib);
if ($ffi->sorust_abi_version() !== 1) {
    throw new RuntimeException('ABI mismatch');
}
```

Pełny przykład: [`examples/php-plesk/php/ffi-bootstrap.php`](../../examples/php-plesk/php/ffi-bootstrap.php).
Przykład budowy kompletnego pakietu z istniejącego kernela:
`cotutorial/api/adapters/plesk_php/scripts/build-native-component.py` — tworzy
`_native/`, manifest i sumy, a wynik przechodzi `python -m sorust.php_component`.
Test lokalny, który buduje jądro i wywołuje je przez PHP FFI:

```bash
bash examples/php-plesk/ffi-selftest.sh
```

### 4. Profil `extension`

Zbuduj binarkę dla dokładnego PHP API i ZTS/NTS. Manifest musi zawierać
`php.api` i `php.zts`. Instalacja:

```ini
extension=/opt/twinerd/php/current/_native/twinerd_php.so
```

Plesk ładuje rozszerzenie przy starcie PHP-FPM; błąd ABI zatrzymuje pulę.
Zawsze testuj najpierw na jednej domenie testowej i miej wersję zapasową
handlera PHP. Aktualizacja Pleska może zmienić PHP API — wtedy potrzebna jest
nowa binarka.

### 5. Profil `worker`

Worker działa poza PHP-FPM, najlepiej jako usługa systemd zarządzana przez
Plesk lub roota. PHP łączy się z gniazdem Unix:

```php
<?php
$socket = stream_socket_client('unix:///run/twinerd/native.sock', $errno, $errstr, 1.0);
```

Wymagania:

- gniazdo `0660`, właściciel root, grupa dedykowana dla domeny,
- brak dostępu z zewnątrz, brak TCP na publicznym interfejsie,
- limity czasu i rozmiaru żądania po obu stronach,
- logi bez sekretów, rotate i retencja,
- restart workera nie może przerwać idempotentnego zadania.

### 6. Prywatność repozytoriów i artefaktów

Standard Sorust jest publiczny, ale **każdy projekt-adopter PHP/Plesk jest
prywatny**. Dotyczy to także repozytoriów z konfiguracją wdrożeniową i
artefaktami binarnymi.

Wymagania:

- repozytorium GitHub: `private` przed pierwszym push kodu produkcyjnego,
- artefakty i manifesty: prywatny storage/CI artifact, nie publiczny release,
- publiczne mogą być wyłącznie: standard, schemat, przykładowy wrapper bez
  sekretów i dokumentacja,
- audyt widoczności:

```bash
gh repo view <owner>/<repo> --json visibility,isPrivate
gh repo edit <owner>/<repo> --visibility private --accept-visibility-change-consequences
```

Drugie polecenie wykonuje wyłącznie właściciel organizacji po świadomej
decyzji. Nie uruchamiaj go automatycznie w CI. Gotowy audyt tylko do odczytu:

```bash
bash examples/php-plesk/private-audit.sh
``` Potwierdzona macierz adopcji:
[`sorust-php-plesk-adoption-matrix.md`](sorust-php-plesk-adoption-matrix.md).

<!-- docs:section parity -->
## Bramka parytetu semantycznego

Profil natywny nie może zmienić zachowania PHP. Przed przełączeniem funkcji
należy uruchomić ten sam zestaw wejść przez implementację PHP i natywną oraz
porównać wynik bajt w bajt. Różnica etykiety redakcji, inny zakres wzorca albo
brak dopasowania dyskwalifikuje funkcję do czasu dodania adaptera.

Przykład z ekosystemu: `cotutorial_kernel` i `cotutorial_redact_secrets` nie są
zamienne bez adaptera — natywna funkcja używa innych etykiet
(`[REDACTED:LOCKERLESS_EXEC]` vs `[REDACTED:lockerless]`) i nie redaguje
`Authorization: Bearer ...` tak samo jak PHP. `cotutorial/api` używa adaptera
mapującego etykiety, uzupełnia Bearer i zachowuje fallback PHP; test parytetu
przechodzi dla korpusu bez sekretów.

Minimalna procedura:

```bash
php -d ffi.enable=true examples/php-plesk/php/parity-gate.php \
  --native /opt/twinerd/php/current/_native/libexample.so \
  --corpus examples/php-plesk/parity-corpus.json
```

Korpus zawiera pary `{input, expected}` wyłącznie bez sekretów. Bramka kończy
się błędem przy pierwszej różnicy.

<!-- docs:section cotutorial -->
## Scenariusz Cotutorial

Scenariusz `sorust-php-plesk-native` prowadzi od audytu do weryfikacji wdrożenia:

1. **Probe** — PHP version, `FFI`/`extension`, Plesk handler, wersja binarki,
   suma SHA-256 i widoczność repozytorium.
2. **Human gate** — właściciel zatwierdza profil (`ffi`/`extension`/`worker`),
   katalog docelowy i prywatność repozytorium.
3. **Deploy** — atomowa instalacja `releases/<version>` + `current`.
4. **Activate** — wpis `php.ini` lub `extension=` i reload FPM/workera.
5. **Verify** — test `php -r`/`php -l` lub wywołanie workera; ABI, sumy,
   brak sekretów w argumencie.
6. **Rollback** — przywrócenie poprzedniego symlinku i handlera przy błędzie.

Uruchomienie przez Cotutorial API:

```bash
curl -sS https://api.cotutorial.com/v1/tutorials/plan \
  -H 'content-type: application/json' \
  -d '{"query":"skonfiguruj Sorust PHP FFI na Plesku","template_id":"sorust-php-plesk-native"}'
```

Następnie wykonaj zwrócony plan lub otwórz go w portalu. Szablon i komendy
wzorcowe: [`examples/php-plesk/cotutorial-template.json`](../../examples/php-plesk/cotutorial-template.json).
Scenariusz nie zawiera sekretów; poświadczenia Pleska/Lockerless są przekazywane
przez Lockerless/TellMesh w krokach właściciela.

<!-- docs:section acceptance -->
## Kryteria odbioru

- [ ] Manifest `sorust.php-component/v1` przechodzi walidację schematu.
- [ ] Sumy SHA-256 wszystkich artefaktów zgadzają się z manifestem.
- [ ] Wybrany profil działa na docelowej wersji PHP i architekturze Pleska.
- [ ] `ffi.enable` jest ograniczone do dedykowanej puli lub `preload`.
- [ ] Rollback przywraca poprzednią wersję bez utraty danych klienta.
- [ ] Repozytorium i artefakty są prywatne; audyt widoczności jest zapisany.
- [ ] Test nie ujawnia hasła, klucza SSH ani wartości dzierżawy.

<!-- docs:section non-goals -->
## Poza zakresem

- Automatyczne tworzenie lub usuwanie domen Plesk.
- Przechowywanie sekretów w PHP, ini, argv lub logach.
- Gwarancja wydajności bez profilowania rzeczywistego ruchu.
- Publiczna dystrybucja binarek projektów-adopterów.
