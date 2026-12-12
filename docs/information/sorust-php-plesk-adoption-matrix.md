---
{
  "schema": "wellmanifest.docs/document/v2",
  "id": "sorust-php-plesk-adoption-matrix",
  "kind": "information",
  "version": 1,
  "title": "Sorust PHP/Plesk adopter matrix",
  "status": "proposed",
  "owner": "wellmanifest/sorust",
  "scope": "standard",
  "updated": "2026-12-12",
  "priority": "P1",
  "evidence": [
    "docs/information/sorust-php-plesk-standard.md",
    "docs/schemas/sorust.php-component.v1.schema.json"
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

<!-- docs:section matrix -->
## Macierz adopcji

Stan widoczności sprawdzono przez GitHub CLI dnia 2026-12-12. Wszystkie
potwierdzone repozytoria są już prywatne.

| Repozytorium | Rola PHP/Plesk | Rekomendowany profil | Widoczność |
| --- | --- | --- | --- |
| `twinerd/www-twinerd-com` | brama PHP, routing v1/v2 | `worker` + `ffi` dla walidacji i hashy | PRIVATE |
| `lockerless/lockerless-com` | sejf PHP, OpenSSL, dzierżawy | `worker` (sekrety poza PHP-FPM) + `extension` dla gorących operacji | PRIVATE |
| `tellmesh/tellmesh-com` | API urządzeń i zgód | `worker` | PRIVATE |
| `personauth/personauth-com` | logowanie/OIDC | `ffi` dla hashy i walidacji | PRIVATE |
| `cotermin/cotermin-com` | PHP API i panel | `ffi` dla scope/hash + `worker` dla zadań | PRIVATE |
| `heyasa/app-heyasa-com` | aplikacja PHP | `worker` lub `extension` | PRIVATE |
| `heyasa/www-heyasa-com` | witryna PHP | `ffi` dla walidacji i cache | PRIVATE |
| `heyasa/www-paxlet-com` | witryna PHP | `ffi` dla walidacji i cache | PRIVATE |
| `cotutorial/api` | adapter Plesk PHP + `cotutorial_kernel` | `ffi` (istniejący ABI C v1) | PRIVATE |
| `onmykey/portal` | lokalny portal Plesk | `worker` | brak zdalnego repo; sprawdzić lokalnie |

Profil jest rekomendacją. Ostateczny wybór wymaga pomiaru rzeczywistego ruchu;
nie wolno przepisywać I/O na `ffi`.

### Kandydaci po audycie widoczności

Te repozytoria mają PHP i commit w ostatnich 30 dniach; widoczność zmieniono
na prywatną 2026-12-12 decyzją właściciela. Nadal trzeba potwierdzić Plesk i
wybrać profil przed dodaniem manifestu Sorust.

| Repozytorium | Widoczność | Wymagane działanie |
| --- | --- | --- |
| `semcod/www` | PRIVATE | potwierdzić Plesk i profil |
| `oqlos/www` | PRIVATE | potwierdzić Plesk i profil |
| `digitaltwin-run/www` | PRIVATE | potwierdzić Plesk i profil |
| `wronai/www` | PRIVATE | potwierdzić Plesk i profil |
| `fin-officer/www` | PRIVATE | potwierdzić Plesk i profil |
| `tom-sapletta-com/maskservice-wiki` | PRIVATE | potwierdzić Plesk i profil |
| `onmykey/portal` | lokalny | sprawdzić zdalne repo lub przenieść do prywatnego |

Dopóki Plesk nie jest potwierdzony, nie dodawaj manifestu Sorust ani nie
uruchamiaj wdrożenia.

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

Wynik z 2026-12-12: wszystkie powyższe `PRIVATE`, `isPrivate=true`.
Zmianę na publiczne wymaga świadomej decyzji właściciela i nie może być
wykonana przez CI.

<!-- docs:section next -->
## Następne kroki dla każdego repozytorium

1. Zbadać profil ruchu i wskazać funkcje CPU-bound (bez zgadywania).
2. Dodać manifest `sorust.php-component/v1` i sumy SHA-256.
3. Zbudować artefakt w prywatnym CI dla docelowej architektury i wersji PHP.
4. Wdrożyć na jednej domenie testowej Pleska z rollbackiem `current`.
5. Zapisać wynik pomiaru, test ABI i audyt widoczności w prywatnym dowodzie.
