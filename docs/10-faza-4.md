# FAZA 4 — Završetak (plan, 2026-12-06)

Vlasnik je odobrio početak FAZE 4 (2026-12-06) i tražio da se doda **Windows ARM64** verzija.
Cilj faze (`docs/03-plan-razvoja.md`): završno testiranje na svim platformama, portable programi, korisničko
uputstvo, priprema za GitHub (pravilo 12) i verzija 1.0.

## Platforme na kraju projekta

| Platforma | Program | Provera |
|---|---|---|
| Windows 10 32-bit (primarna) | `windows-x86.exe` | GitHub (32-bitni proces) + vlasnik na Windows 10 32-bit |
| Windows 10/11 64-bit | `windows-x64.exe` | GitHub |
| **Windows na ARM procesoru (novo)** | `windows-arm64.exe` | GitHub (`windows-11-arm`, pravi ARM64 Windows) + vlasnik, ako ima ARM Windows |
| macOS Apple Silicon / Intel | `macos-arm64.zip` / `macos-x64.zip` | GitHub |

Napomena: Windows 11 na ARM procesoru pokreće i x86/x64 programe kroz emulaciju, ali ARM64 program radi direktno
(brže, manje memorije).

## 4a — Windows ARM64 (urađeno lokalno, čeka GitHub build)

- Provereno na PyPI: sve biblioteke programa imaju gotove pakete za Windows ARM64 i Python 3.15 — wxPython 4.3.2,
  SQLAlchemy 2.1.10, Pillow 13.0.0, numpy 2.5.5 (zavisnost wxPython-a pri instalaciji; u program ne ulazi),
  charset-normalizer 3.5.3, PyInstaller 6.22.3; ostale su čist Python. Nije potrebna nova zavisnost.
- `packaging/build_windows_arm64.bat`: ista skripta kao za x86/x64 (testovi pa PyInstaller); proverava da je Python
  3.15 baš ARM64 (`sysconfig.get_platform() == 'win-arm64'`). Rezultat: `build\dist-win-arm64\DnevnikBrzePoste.exe`.
- GitHub build: novi posao `windows (arm64)` na GitHub-ovom ARM64 Windows računaru (`windows-11-arm`) — testovi,
  build, dijagnostika zapakovanog programa; u izdanju fajl `DnevnikBrzePoste-<verzija>-windows-arm64.exe`.
- Dijagnostika: red „Zapakovano“ navodi za koju platformu je program napravljen (npr. `win-arm64`); na ARM64 se ne
  ispisuju SSE/AVX (x86 instrukcije), nego „ARM64 procesor“.
- Testovi (+2, ukupno 178): ispis procesora na ARM64; ARM64 skripta (Windows kraj reda, provera Python-a, putanje)
  i ARM64 posao u GitHub build-u.
- **Nije još provereno:** sam ARM64 build — biće proveren prvim GitHub build-om posle slanja.

## Predlog ostalih delova

**4b — Korisničko uputstvo.** Uputstvo na srpskom (latinica): instalacija i pokretanje, firme i kuriri, unos
pošiljke, statusi, provera statusa kod kurira, finansije (fakture, isplate otkupa), statistika, izveštaji, uvoz,
rezervne kopije i vraćanje baze, česta pitanja. U programu novi meni **Pomoć**: „Korisničko uputstvo“ (otvara
uputstvo isporučeno uz program) i „O programu“ (verzija, gde je baza, gde su automatske kopije).

**4c — Priprema za GitHub (pravilo 12).** `README.md` (opis, preuzimanje, pokretanje), uputstvo za razvoj i build
na svim platformama, pregled `.gitignore`, provera da u projektu i Git istoriji nema ličnih ni osetljivih podataka.
Prva provera (2026-12-06): u fajlovima u Git-u nema imena, telefona, adresa iz test pošiljaka vlasnika ni e-mail
adrese; baze, rezervne kopije i folder dijagnostike su u `.gitignore`.

**4d — Završno testiranje.** GitHub build na svih 5 platformi; vlasnik prolazi završnu listu provere (svi glavni
delovi programa) na Windows 10 32-bit; ARM64 ako vlasnik ima ARM Windows.

**4e — Verzija 1.0.** GitHub build sada pravi samo v0 izdanja (pre-release); za 1.0 se dozvoljava tag `v1.*` i
izdanje bez oznake „razvojna verzija“. Tag i objavu radi vlasnik ili se rade uz njegovo izričito odobrenje.

**Poznata ograničenja (ostaju, osim ako vlasnik ne odluči drugačije):** širina kolona se ne pamti; programi nisu
digitalno potpisani (Windows SmartScreen i macOS upozoravaju pri prvom pokretanju); status kod kurira se upisuje
ručno (bez API-ja, odluka vlasnika).
