# Dnevnik brze pošte

Desktop aplikacija za evidenciju pošiljaka kurirskih službi, za jednog korisnika na jednom računaru. Podaci se čuvaju lokalno u SQLite bazi; nema prijave, servera ni interneta.

**Stanje:** FAZA 4 (završne dorade pred verziju 1.0); poslednje izdanje je na stranici
[Releases](https://github.com/cuparac/Dnevnik-brze-poste/releases). Detalji su u `PROJECT_STATUS.md` i `docs/`.

Šta program sada radi: firme (aktivna firma, „Sve firme“, arhiviranje), baza primalaca sa predlozima dok se kuca, kurirske službe sa pravilima za broj pošiljke (City Express `688 001/12345678`), unos/izmena/kopiranje/brisanje pošiljaka, ručni statusi preuzimanja i isporuke sa istorijom, filteri i pretraga, fakture kurira za poštarinu i isplate otkupa (i delimično) sa statusima i istorijom finansija, PDF i Excel izvoz prikaza, rezervna kopija baze. statistika sa klikom na podatak koji otvara filtriranu listu. PDF i Excel izveštaji sa izborom kolona i zbirnim finansijskim pregledom, uvoz pošiljaka iz Excel-a sa pregledom pre upisa, izvoz primalaca. Rezervne kopije: ručna, automatska pri zatvaranju, vraćanje baze iz kopije uz automatsku kopiju trenutne baze, evidencija. Vraćanje obrisanih pošiljaka, faktura i isplata otkupa kao PDF za štampu, pamćenje redosleda kolona. Stranica za praćenje kod kurira i provera statusa pošiljku po pošiljku (ručni upis). Svetli ili tamni izgled (Datoteka → Izgled). Meni Pomoć: korisničko uputstvo (F1), „O programu“ i „Proveri ažuriranja…“ (samo na klik; na Windows-u preuzimanje nove verzije sa proverom SHA-256 i pokretanje posle zatvaranja stare).

Autor: Milan Janković. © 2026 Milan Janković. Sva prava zadržana.

## Podržani operativni sistemi

| Operativni sistem | Procesor | Fajl u izdanju | Provereno |
|---|---|---|---|
| **Windows 10, 32-bit** (primarna platforma) | x86 (32-bit) | `DnevnikBrzePoste-<verzija>-windows-x86.exe` | stvarno pokretanje na Windows 10 32-bit (22H2) + automatski test na svakom izdanju |
| **Windows 10 i 11, 64-bit** | x64 (Intel, AMD) | `DnevnikBrzePoste-<verzija>-windows-x64.exe` | automatski test na svakom izdanju (Windows Server 2025) |
| **Windows 11 na ARM procesoru** | ARM64 | `DnevnikBrzePoste-<verzija>-windows-arm64.exe` | automatski test na svakom izdanju (Windows 11 ARM) |
| **macOS, Apple Silicon** (M1 i noviji) | arm64 | `DnevnikBrzePoste-<verzija>-macos-arm64.zip` | razvojni Mac + automatski test na svakom izdanju (macOS 15) |
| **macOS, Intel** | x86_64 | `DnevnikBrzePoste-<verzija>-macos-x64.zip` | automatski test na svakom izdanju (macOS 15) |

- **Windows:** potreban je Windows 10 ili noviji. Windows 7 i 8.1 nisu podržani (Python 3.15 na njima ne radi).
  Windows 11 postoji samo u 64-bitnoj verziji (x64 ili ARM64). 32-bitni program radi i na 64-bitnom Windows-u, ali
  je za njega bolji 64-bitni program.
- **macOS:** prema tehničkim zahtevima ugrađenih biblioteka, najmanje macOS 10.15 (Intel) odnosno macOS 11 (Apple
  Silicon). Na verzijama starijim od macOS 15 program nije stvarno proveren.
- **Linux** nije podržan.
- „Automatski test“ znači: na GitHub-u se za svako izdanje pokreću svi automatski testovi i tehnička provera
  zapakovanog programa (glavni prozor sa 50.000 pošiljaka, PDF, Excel, rezervna kopija).
- Programi nisu digitalno potpisani, pa Windows (SmartScreen) i macOS upozoravaju pri preuzimanju i prvom
  pokretanju.

## Tehnologije

Python 3.15 · wxPython 4.3 (GUI; potvrđen na Windows 10 32-bit) · SQLite · SQLAlchemy 2.1 · Alembic · openpyxl · ReportLab · PyInstaller · pytest

## Razvoj (macOS)

```bash
python3.15 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python -m dnevnik
```

Baza se pravi automatski pri prvom pokretanju:
- Windows: `%APPDATA%\DnevnikBrzePoste\dnevnik.sqlite3`
- macOS: `~/Library/Application Support/DnevnikBrzePoste/dnevnik.sqlite3`

Promenljiva `DNEVNIK_DATA_DIR` zadaje drugi folder (za testove).

## Build

- **macOS:** `.venv/bin/pyinstaller --noconfirm --clean --distpath build/dist-macos-arm64 --workpath build/work-macos-arm64 packaging/DnevnikBrzePoste.spec`
- **macOS Intel** (na Apple Silicon, preko Rosetta-e): isto, ali sa x86_64 okruženjem (`arch -x86_64 python3.15 -m venv build/venv-x86_64`).
- **Windows 32-bit:** `packaging\build_windows_x86.bat` (32-bitni Python 3.15) → jedan portable `DnevnikBrzePoste.exe`, bez instalacije.
- **Windows 64-bit:** `packaging\build_windows_x64.bat`.
- **Windows ARM64:** `packaging\build_windows_arm64.bat` (ARM64 Python 3.15, na Windows-u sa ARM procesorom).

Postupak testiranja na Windows-u: `docs/04-protokol-testa-windows.md`.

**Automatski build na GitHub-u:** svaki push na `main` pravi programe za sve platforme (Actions → Artifacts), a tag `v0.x.y` pravi razvojno izdanje (pre-release) na stranici *Releases*. Detalji: `docs/06-github-build-i-verzije.md`.

## Tehnička provera (dijagnostika)

`DnevnikBrzePoste --dijagnostika <folder>` (ili `python -m dnevnik --dijagnostika <folder>`) pravi posebnu test bazu u tom folderu. Meri rad sa 50.000 zapisa, PDF, Excel, backup i glavni prozor, pa upisuje `dijagnostika.txt`. Korisnička baza se ne dira.

## Struktura

```
src/dnevnik/   db/ (modeli, sesija), migrations/ (Alembic), services/ (poslovna logika), ui/ (wxPython)
tests/         pytest
packaging/     PyInstaller spec, Windows build skripte, pokreni-dijagnostiku.bat
docs/          arhitektura, odluke, plan, protokol testa, rezultati
```
