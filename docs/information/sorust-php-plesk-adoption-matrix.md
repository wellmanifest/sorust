---
{
  "schema": "wellmanifest.docs/document/v2",
  "id": "sorust-php-plesk-adoption-matrix",
  "kind": "information",
  "version": 2,
  "title": "Sorust PHP/Plesk adopter matrix",
  "status": "active",
  "owner": "wellmanifest/sorust",
  "scope": "standard",
  "updated": "2026-12-13",
  "priority": "P1",
  "evidence": [
    "docs/information/sorust-php-plesk-standard.md",
    "docs/schemas/sorust.php-component.v1.schema.json",
    "src/sorust/php_component.py",
    "src/sorust/php_parity.py",
    "src/sorust/plesk_deploy.py",
    "src/sorust/privacy_audit.py"
  ]
}
---

# Sorust PHP/Plesk adopter matrix

<!-- docs:section inventory -->
## Zakres inwentarza

Inwentarz obejmuje repozytoria, które mają pliki `.php` poza `vendor/`, commit w
ostatnich 30 dniach i ślad wdrożenia Plesk (`plesk` w kodzie lub dokumentacji).
Polecenie odtwarzające listę na hoście:

```bash
for d in /home/tom/github/*/*; do
  [ -d "$d/.git" ] || continue
  find "$d" -maxdepth 4 -name '*.php' -not -path '*/.git/*' -not -path '*/vendor/*' -print -quit | grep -q . || continue
  git -C "$d" log -1 --format='%cI' --since='30 days ago' | grep -q . || continue
  rg -q -i plesk "$d" --glob '!**/.git/**' --glob '!**/vendor/**' || continue
  printf '%s\t%s\n' "$(git -C "$d" log -1 --format=%cI)" "$d"
done | sort -r
```

W dniu `2026-12-13` wykonano pełny przegląd dyskowy oraz audyt widoczności
przez GitHub CLI (`gh repo view`) dla wszystkich **16** projektów z listy
źródłowej: **14** prywatnych repozytoriów bazowych z audytu prywatności oraz **2**
dodatkowych kandydatów wskazanych do weryfikacji (`tom-sapletta-com/maskservice-wiki`
i lokalny `onmykey/portal`). Wszystkie 15 zdalnych repozytoriów posiada
zweryfikowany ślad Plesk oraz status `PRIVATE` (`isPrivate=true`); jedynie
`onmykey/portal` pozostaje projektem lokalnym bez `.git` i bez zdalnego
repozytorium GitHub.

<!-- docs:section matrix -->
## Macierz adopcji

Poniższa macierz łączy wyniki weryfikacji Plesk, gorące ścieżki PHP, wybrany
profil wykonawczy (`worker`, `ffi`, `extension` lub `php-only`), priorytet
wdrożenia (`P1`–`P3`) oraz podział na fale (`Fala 1`–`Fala 4`).

| Repozytorium | Potwierdzenie Plesk (dowód) | Rola PHP / gorące ścieżki | Wybrany profil | Priorytet / Fala | Status (2026-12-13) | Widoczność |
| --- | --- | --- | --- | --- | --- | --- |
| `cotutorial/api` | Potwierdzony (`adapters/plesk_php/`, `api.cotutorial.com`) | Adapter Plesk PHP + `cotutorial_kernel` (redakcja sekretów, monitoring) | `worker` (AF_UNIX live) + `ffi` (ABI C v1) | P1 / Fala 1 | Wdrożone produkcyjnie (PR `#43`–`#45`, `#37`/`#38` zamknięte) | `PRIVATE` |
| `twinerd/www-twinerd-com` | Potwierdzony (`infra/sorust/`, Plesk PHP) | Brama PHP, routing v1/v2, `Scope::parseScope` | `worker` + `ffi` (`NativeBridge.php`) | P1 / Fala 1 | Scalone (PR `#44`–`#46`, `#40` zamknięte; gotowe do wdrożenia testowego) | `PRIVATE` |
| `lockerless/lockerless-com` | Potwierdzony (`infra/sorust/`, Plesk PHP) | Sejf PHP, OpenSSL, dzierżawy, `validateEntryId`, `sha256Hex` | `worker` (sekrety poza PHP-FPM) + `ffi`/`extension` | P1 / Fala 1 | Scalone (PR `#107`–`#109`, `#99` zamknięte; gotowe do wdrożenia testowego) | `PRIVATE` |
| `personauth/personauth-com` | Potwierdzony (`infra/sorust/`, Plesk PHP) | Logowanie OIDC, RFC 7636 PKCE S256 i SHA-256 | `ffi` (`NativeBridge.php`, fallback PHP) | P1 / Fala 1 | Scalone (PR `#32`–`#34`, `#29` zamknięte; gotowe do wdrożenia testowego) | `PRIVATE` |
| `tellmesh/tellmesh-com` | Potwierdzony (`deployment.json`, `infra/deploy-agent/`, 312 plików PHP) | API urządzeń, sesji tabów i zgód (`tab-sessions-store.php`, `lockerless-connection-store.php`, `llm-catalog-api.php`, `tutorials-api.php`) | `worker` (izolacja grantów/sekretów) + opcjonalnie `ffi` dla weryfikacji receipt/scope | P1 / Fala 2 | Planowane | `PRIVATE` |
| `heyasa/app-heyasa-com` | Potwierdzony (`deployment.json`, 37 plików PHP) | Orkiestracja (`subactor.php`, `willmux_api.php`, `uribus_client.php`, `personauth.php`) | `worker` (izolacja połączeń TellMesh/Lockerless/URIbus) | P1 / Fala 2 | Planowane | `PRIVATE` |
| `cotermin/cotermin-com` | Potwierdzony (Plesk PHP, 6 plików PHP) | `CoterminApp.php` — API terminala i walidacja scope | `worker` (operacje terminalowe/I/O) + `ffi` (scope/hash po profilowaniu) | P2 / Fala 2 | Planowane | `PRIVATE` |
| `tom-sapletta-com/maskservice-wiki` | Potwierdzony (`plesk/index.php` — jawny adapter Plesk/PHP) | Indeks plików, duplikaty SHA-256, podgląd PDF (obecnie wywołuje `shell_exec('git ...')`, `shell_exec('pdfinfo ...')`, `exec('pdftoppm ...')`) | `worker` (AF_UNIX zastępujący `shell_exec`/`exec` i skan SHA-256) | P2 / Fala 3 | Planowane (kandydat potwierdzony 2026-12-13) | `PRIVATE` |
| `onmykey/portal` | Potwierdzony lokalnie (`README.md`: `portal/` PHP 8.2+ na Plesku; 48 plików PHP + `device-core/` Rust) | Statyczny portal publiczny bez sekretów; planowane `ONI-008` (transport urządzeń) i `ONI-010` (Lockerless) | `php-only` obecnie; `worker` dopiero od `ONI-008`/`ONI-010` | P3 / Fala 3 | Zablokowane — brak `.git` i brak zdalnego repo GitHub `onmykey/portal` | lokalny (brak zdalnego repo) |
| `heyasa/www-heyasa-com` | Potwierdzony (Plesk PHP, 95 plików PHP, brak gorących ścieżek krypto/socket) | Witryna marketingowa / szablony PHP | `php-only` (odroczone; `ffi` tylko po profilowaniu CPU) | P3 / Fala 4 | Odroczone (bez manifestu Sorust) | `PRIVATE` |
| `heyasa/www-paxlet-com` | Potwierdzony (Plesk PHP, 22 pliki PHP, brak gorących ścieżek krypto/socket) | Witryna marketingowa / szablony PHP | `php-only` (odroczone; `ffi` tylko po profilowaniu CPU) | P3 / Fala 4 | Odroczone (bez manifestu Sorust) | `PRIVATE` |
| `semcod/www` | Potwierdzony (`index.php:72` `PLESK / CLI DAILY STATIC EXPORT MODE`, `CNAME`) | Generator WebOrg (`index.php`, 817 linii, `CACHE_TTL=86400s`, eksport statycznego `index.html`) | `php-only` (odroczone) | P3 / Fala 4 | Odroczone (audyt 2026-12-13) | `PRIVATE` |
| `oqlos/www` | Potwierdzony (`index.php:72` `PLESK / CLI DAILY STATIC EXPORT MODE`, `CNAME`) | Generator WebOrg (`index.php`, 817 linii, `CACHE_TTL=86400s`, eksport statycznego `index.html`) | `php-only` (odroczone) | P3 / Fala 4 | Odroczone (audyt 2026-12-13) | `PRIVATE` |
| `digitaltwin-run/www` | Potwierdzony (`index.php:72` `PLESK / CLI DAILY STATIC EXPORT MODE`, `index.html`, `CNAME`) | Generator WebOrg (`index.php`, 817 linii, `CACHE_TTL=86400s`, eksport statycznego `index.html`) | `php-only` (odroczone) | P3 / Fala 4 | Odroczone (audyt 2026-12-13) | `PRIVATE` |
| `wronai/www` | Potwierdzony (`index.php:72` `PLESK / CLI DAILY STATIC EXPORT MODE`, `CNAME`) | Generator WebOrg (`index.php`, 817 linii, `CACHE_TTL=86400s`, eksport statycznego `index.html`) | `php-only` (odroczone) | P3 / Fala 4 | Odroczone (audyt 2026-12-13) | `PRIVATE` |
| `fin-officer/www` | Potwierdzony (`index.php:72` `PLESK / CLI DAILY STATIC EXPORT MODE`, `CNAME`) | Generator WebOrg (`index.php`, 817 linii, `CACHE_TTL=86400s`, eksport statycznego `index.html`) | `php-only` (odroczone) | P3 / Fala 4 | Odroczone (audyt 2026-12-13) | `PRIVATE` |

Profil jest wyborem inżynierskim opartym na danych. Nie wolno przepisywać I/O
na `ffi` ani uruchamiać `ffi` dla pojedynczych krótkich wywołań bez `opcache.preload`
i pomiaru PHP-FPM.

<!-- docs:section dependencies -->
## Priorytety, fale i zależności

### Wspólna infrastruktura platformowa (scalone w `wellmanifest/sorust`)

Każdy projekt z Fali 1–3 korzysta ze standardowych modułów dostarczonych w
`wellmanifest/sorust`:

- `sorust.php_component` (`ticket-028`) — walidator zamkniętego manifestu `sorust.php-component/v1` i sum SHA-256.
- `sorust.php_parity` + `.github/workflows/php-parity.yml` (PR `#33`–`#34`) — bramka parytetu `native`/`worker`/`fallback` w CI.
- `sorust.plesk_deploy` + `infra/plesk/deploy-php-component.sh` (PR `#35`–`#36`) — atomowy deployment `releases/<version>` + `current`, test ABI C v1 i rollback.
- `sorust.privacy_audit` + `infra/audit/private-audit.sh` + `.github/workflows/privacy-audit.yml` (PR `#37`–`#38`) — cykliczny i bramkowy audyt widoczności repozytoriów.

### Kolejność fal i zależności między projektami

1. **Fala 1 (P1 — rdzeń ekosystemu, kod i CI scalone)**:
   - `cotutorial/api` działa produkcyjnie na `api.cotutorial.com` (`cotutorial-native-worker.service`).
   - `twinerd/www-twinerd-com` (`#40` zamknięte), `lockerless/lockerless-com` (`#99` zamknięte) i `personauth/personauth-com` (`#29` zamknięte, PR `#32`–`#34` scalone) mają scalone jądra, mostki `NativeBridge.php`, skrypty `infra/sorust/deploy-test-domain.sh` i są gotowe do uruchomienia na domenach testowych Pleska.
2. **Fala 2 (P1–P2 — usługi koordynacji, połączeń i terminala)**:
   - `tellmesh/tellmesh-com` i `heyasa/app-heyasa-com` (`P1`): zależą od wzorca workera z `lockerless-com` (izolacja grantów, połączeń TellMesh/URIbus poza PHP-FPM) oraz profilowania gorących ścieżek store/API; nie blokują Fali 1.
   - `cotermin/cotermin-com` (`P2`): zależy od profilowania `CoterminApp.php` w celu rozdzielenia I/O terminala (`worker`) od czystej walidacji scope (`ffi`).
3. **Fala 3 (P2–P3 — adaptery narzędziowe i lokalne portale)**:
   - `tom-sapletta-com/maskservice-wiki` (`P2`): zależy od zastąpienia synchronicznych wywołań `shell_exec`/`exec` w `plesk/index.php` przez usługę `worker` na gnieździe Unix.
   - `onmykey/portal` (`P3`): twarda zależność właścicielska — utworzenie repozytorium `.git` oraz prywatnego zdalnego repozytorium GitHub `onmykey/portal` przed jakąkolwiek pracą Sorust; profil `worker` wymagany dopiero po rozpoczęciu `ONI-008` / `ONI-010`.
4. **Fala 4 (P3 — witryny statyczne i marketingowe WebOrg)**:
   - `heyasa/www-heyasa-com`, `heyasa/www-paxlet-com`, `semcod/www`, `oqlos/www`, `digitaltwin-run/www`, `wronai/www`, `fin-officer/www`: brak natywnych operacji krypto/socket lub generacja statycznego `index.html` co 24h (`CACHE_TTL=86400s`). Pozostają na profilu `php-only` bez manifestu Sorust do czasu wykrycia rzeczywistego wąskiego gardła CPU w PHP-FPM.

<!-- docs:section criteria -->
## Kryteria pomiaru, wdrożenia i rollbacku

### Pomiary bazowe z hosta (2026-12-13)

Pomiary CLI na `2000` iteracji bez `opcache.preload` pokazują stały narzut
inicjalizacji FFI przy krótkich pojedynczych wywołaniach oraz bardzo niskie
opóźnienie żywego workera AF_UNIX:

- `twinerd/www-twinerd-com`: `Scope::parseScope` (`2000` iteracji) — PHP `2.01 ms` vs FFI `2.859 ms` (237 przypadków parytetu `PASS`).
- `lockerless/lockerless-com`: `validateEntryId` (`2000` iteracji) — PHP `0.764 ms` vs FFI `2.94 ms`; `sha256Hex` — PHP `0.525 ms` vs FFI `5.084 ms` (223 przypadki parytetu `PASS`).
- `personauth/personauth-com`: `verifyPkceS256` (`2000` iteracji) — PHP `3.652 ms` vs FFI `6.883 ms`; `sha256Hex` — PHP `0.827 ms` vs FFI `5.505 ms` (257 przypadków parytetu `PASS`).
- `cotutorial/api` (`api.cotutorial.com` produkcja): `GET /health/native-worker?strict=1` -> `HTTP 200`, `abi_version=1`, `socket_reachable=true`, `latency_ms=0.74`.

Wniosek architektoniczny: `worker` ma pierwszeństwo tam, gdzie liczy się
izolacja sekretów i utrzymanie ciepłego stanu poza PHP-FPM, natomiast `ffi` i
`extension` muszą wykazać zysk w realnych warunkach PHP-FPM z `opcache.preload`
albo na partiach danych (batch).

### Bramki dopuszczenia do wdrożenia

1. **Bramka wspólna (wszystkie profile natywne)**:
   - `python -m sorust.php_component` zwraca exit `0` dla paczki `sorust.php-component/v1`.
   - `sorust.php_parity` osiąga `100%` zgodności bajt w bajt między `native`, `worker` i `fallback`.
   - `infra/audit/private-audit.sh` potwierdza `PRIVATE` (`isPrivate=true`) i `0` alertów.
2. **Bramka dla profilu `worker`**:
   - Zero sekretów, haseł, kluczy SSH oraz brak `shell_exec`/`exec` w procesie PHP-FPM.
   - Endpoint zdrowia odpowiada `HTTP 200`, `abi_version == 1`, `socket_reachable == true`, a `p95` ping po gnieździe AF_UNIX wynosi `< 5 ms`.
3. **Bramka dla profili `ffi` / `extension`**:
   - Profilowanie PHP-FPM potwierdza udział docelowych funkcji `>= 5%` czasu CPU puli.
   - Test porównawczy w PHP-FPM z `ffi.enable=preload` + `opcache.preload` (lub `extension=`) wykazuje przyspieszenie `p95 >= 15%` albo redukcję CPU puli `>= 20%` na realistycznym wsadzie przed przełączeniem flagi z fallbacku PHP.

### Kryteria natychmiastowego rollbacku

Wdrożenie na Plesku przez `infra/plesk/deploy-php-component.sh` musi przejść w
rollback (`current -> poprzedni release` + `systemctl reload` puli FPM) lub
przełączyć flagę na fallback PHP w każdym z poniższych przypadków:

- niezgodność SHA-256 artefaktu lub `sorust_abi_version() !== 1` (blokuje aktywację przed podmianą `current`),
- brak `HTTP 200` z endpointu `/health` albo `socket_reachable=false` w ciągu `60 s` po przeładowaniu usługi,
- wzrost błędów HTTP `5xx` o `> +0.5 p.p.` lub regresja czasu `p95` o `> +15%` utrzymująca się przez `5` kolejnych minut względem wyniku bazowego PHP,
- jakikolwiek alert `PUBLIC_EXPOSURE` z `privacy_audit` lub wykrycie wzorca sekretu w logach/odpowiedziach (natychmiastowe wstrzymanie publikacji i eskalacja do właściciela).

<!-- docs:section privacy -->
## Wymóg prywatności

Każdy projekt-adopter PHP/Plesk MUST być repozytorium prywatnym. Publiczne mogą
być wyłącznie standard Sorust, schematy i przykłady bez sekretów. Artefakty
binarne, manifesty wdrożeniowe i konfiguracja Pleska pozostają prywatne.

Audyt:

```bash
for repo in twinerd/www-twinerd-com lockerless/lockerless-com tellmesh/tellmesh-com \
            personauth/personauth-com cotermin/cotermin-com heyasa/app-heyasa-com \
            heyasa/www-heyasa-com heyasa/www-paxlet-com cotutorial/api \
            semcod/www oqlos/www digitaltwin-run/www wronai/www fin-officer/www; do
  gh repo view "$repo" --json visibility,isPrivate -q '.visibility+" private="+(.isPrivate|tostring)'
done
```

Wynik audytu na `2026-12-13`: wszystkie **14** powyższych repozytoriów oraz
kandydat `tom-sapletta-com/maskservice-wiki` mają status `PRIVATE`,
`isPrivate=true` (potwierdzone także automatycznie przez
`infra/audit/private-audit.sh` i workflow `.github/workflows/privacy-audit.yml`).
Lokalny projekt `onmykey/portal` nie posiada zdalnego repozytorium GitHub i nie
może rozpocząć adopcji CI/Sorust bez utworzenia prywatnego repozytorium przez
właściciela. Zmiana widoczności na publiczną wymaga świadomej decyzji
właściciela i nie może być wykonana przez CI.

<!-- docs:section next -->
## Następne kroki dla każdego repozytorium

1. Uruchomić profilowanie PHP-FPM (Fala 2–3) i oddzielić operacje z sekretami/I/O (`worker`) od czystych jąder CPU-bound (`ffi`/`extension`).
2. Dodać manifest `sorust.php-component/v1` i zweryfikować go przez `python -m sorust.php_component`.
3. Podpiąć korpus parytetu (`python -m sorust.php_parity`) oraz workflow `.github/workflows/php-parity.yml`.
4. Wdrożyć paczkę na jednej domenie testowej Pleska za pomocą `infra/plesk/deploy-php-component.sh` (atomowy symlink `current` i przetestowany rollback).
5. Zapisać w prywatnym dowodzie wynik pomiaru `p95`/CPU, test ABI C v1 oraz wynik audytu `infra/audit/private-audit.sh`.
