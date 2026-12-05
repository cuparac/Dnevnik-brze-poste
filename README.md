# Dnevnik brze pošte

Desktop aplikacija za evidenciju pošiljaka kurirskih službi, za jednog korisnika na jednom računaru. Podaci se čuvaju lokalno u SQLite bazi; nema prijave, servera ni interneta.

**Stanje:** FAZA 0, tehnički prototip. Detalji su u `PROJECT_STATUS.md` i `docs/`.

## Platforme

- Windows 10 32-bit (primarna platforma)
- Windows 10/11 64-bit
- macOS Intel i Apple Silicon

## Tehnologije

Python 3.15 · wxPython 4.3 (GUI; predlog, čeka potvrdu testom na Windows 32-bit) · SQLite · SQLAlchemy 2.1 · Alembic · openpyxl · ReportLab · PyInstaller · pytest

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
