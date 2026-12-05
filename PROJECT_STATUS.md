# PROJECT_STATUS.md — Dnevnik brze pošte

_Poslednje ažuriranje: 2026-12-05_

## Opis projekta

Jednostavna, stabilna desktop aplikacija za **jednog korisnika na jednom računaru**: evidencija pošiljaka, primalaca (sa predlozima), više firmi, više kurirskih službi, statusa sa istorijom, finansija (poštarina, otkupi, isplate, fakture), filteri, statistika, PDF i Excel, backup i restore. Svi podaci su u lokalnoj SQLite bazi. Nema naloga, prijave, servera ni sinhronizacije.

## Platforme

1. **Windows 10 32-bit — primarna i obavezna** (Windows 11 ne postoji u 32-bitnoj verziji).
2. Windows 10/11 64-bit.
3. macOS Intel i Apple Silicon.

Android i iOS nisu deo projekta.

## Tehnologije

- Python **3.15**, SQLite, SQLAlchemy **2.1.10**, Alembic **1.20.1**, openpyxl **3.1.5**, ReportLab **5.1.3**, PyInstaller **6.22.3**, pytest **9.2.0** (verzije su fiksirane u `requirements*.txt`).
- **GUI: wxPython 4.3.2 — PREDLOG.** Konačni izbor čeka uspešan test na stvarnom Windows 10 32-bit sistemu i odobrenje vlasnika. PySide6 je isključen: nijedna verzija nema Windows 32-bit paket. Rezerva je Tkinter. Detalji: `docs/01-izbor-gui-frameworka.md`.
- Arhitektura: `docs/02-arhitektura.md`. Delovi su `ui` → `services` → `db`. Novac je `Decimal` u kodu, a u SQLite-u se čuva kao cele pare (`INTEGER`).

**Radni proces:** razvoj lokalno. Lokalni Git repozitorijum sa remote-om `origin` = `https://github.com/cuparac/Dnevnik-brze-poste` (slanje odobrio vlasnik 2026-12-05; push samo kad vlasnik zatraži, bez force push-a). Fazno završavanje: `AGENTS.md`, pravilo 13.

## Trenutna faza: FAZA 0 — Tehnička provera

**Stanje: build i testovi prolaze na sve 4 platforme (GitHub Actions); 32-bitni program radi kao 32-bitni proces na 64-bitnom Windows-u. Stvarni Windows 10 32-bit računar NIJE testiran — čeka test vlasnika.**

Završeno:
- Provera 32-bitnih Windows paketa za sve zavisnosti, uključujući stvarno razrešavanje preko `pip download --platform win32 --python-version 3.15` (sve uspešno).
- Prototip (`src/dnevnik/`): glavni prozor sa izborom firme („Sve firme“) i godine, pretragom, virtuelnom tabelom (sortiranje, promena širine i redosleda kolona), forme „Nova firma“ i „Nova pošiljka“ (validacija, Enter za sledeće polje, logika ko plaća poštarinu), SQLite baza sa Alembic migracijom pri prvom pokretanju, PDF i Excel izvoz, rezervna kopija sa proverom integriteta, režim `--dijagnostika`.
- 44 automatska testa (pytest): svi prolaze na macOS arm64 i x86_64.
- PyInstaller build-ovi: macOS arm64 i x86_64 (Rosetta). Oba zapakovana programa prolaze dijagnostiku i normalno startuju.
- GitHub Actions build (run 47539113090, commit 524560c): Windows x86, Windows x64, macOS arm64 i macOS Intel (stvarni Intel runner) — svuda 44/44 testa i dijagnostika zapakovanog programa prošla. Windows x86: proces 32-bitni, vrh memorije 176 MB.
- Windows: `packaging/build_windows_x86.bat`, `build_windows_x64.bat` (pokreću testove pa build) prave **jedan portable `.exe`, bez instalacije** (odluka vlasnika); uz njega ide `packaging/pokreni-dijagnostiku.bat`.
- Dokumentacija: `docs/04-protokol-testa-windows.md` (šta vlasnik testira) i `docs/05-rezultati-faze-0.md` (rezultati, ispravljeni problemi, ograničenja). `README.md` napisan.

Nije urađeno (ne može sa Mac-a):
- **Test na stvarnom Windows 10 32-bit računaru.** Windows build radi GitHub Actions (vidi rezultat poslednjeg build-a u `docs/06-github-build-i-verzije.md` i na GitHub-u).

## Implementirane funkcionalnosti (prototip, nije puna aplikacija)

Unos firme, unos pošiljke, pregled sa filterom po firmi i godini i pretragom, sortiranje, zbirovi (poštarina pošiljaoca i otkup odvojeno), PDF i Excel izvoz trenutnog prikaza, rezervna kopija baze u izabrani folder.

**Nije u prototipu:** izmena, brisanje i kopiranje pošiljke, primaoci sa predlozima, formati brojeva kurira, statusi sa istorijom, finansije, uvoz iz Excel-a, vraćanje baze iz kopije, statistika. Sve to je FAZA 1–3.

## Testovi

- `pytest`: **44 passed** (macOS arm64, Python 3.15.2; isto i u x86_64 okruženju).
- Dijagnostika zapakovanog programa: sve provere prošle (macOS arm64 i x86_64).
- GitHub Actions: 44/44 i dijagnostika prošla na Windows x86 (32-bitni proces na 64-bitnom Windows Server-u), Windows x64, macOS arm64 i macOS Intel.
- Prvi CI pokušaj: 4 UI testa padala na Windows-u (modalni dijalozi). Ispravljeno: forme imaju `save()`, testovi ga zovu direktno.
- Ispravljeno posle toga: dijagnostika na Windows x64 prikazivala „0 MB“ memorije (ctypes bez zadatih tipova za 64-bitni HANDLE). Potvrđeno na GitHub-u: Windows x64 sada 265 MB, x86 175 MB.
- Stvarni Windows 10 32-bit: nije testirano.

## Otvoreni problemi / blokeri

1. **Test na Windows 10 32-bit (blokira kraj FAZE 0):** vlasnik pravi build na Windows računaru i testira ga po `docs/04-protokol-testa-windows.md`, pa šalje `dijagnostika.txt`, snimak prozora i popunjenu tabelu provera.
2. Memorija: dijagnostika ima vrh oko 470 MB na macOS-u. Aplikacija sa 50.000 zapisa troši oko 315 MB, od čega je oko 164 MB osnovna potrošnja wxPython-a na macOS-u. Stvarni broj za 32-bitni Windows daje dijagnostika (granica procesa je 2 GB).
3. Ograničenja iz `docs/05-rezultati-faze-0.md`: sistemski font za PDF, sporiji start portable `.exe`, nepotpisani programi.

## Sledeći koraci

1. Vlasnik (potvrdio 2026-12-05 da ima i Windows računar za build i stvarni Windows 10 32-bit računar): Windows build i test po protokolu (32-bit obavezno, 64-bit poželjno). Najlakše: preuzeti `DnevnikBrzePoste-…-windows-x86.exe` i `pokreni-dijagnostiku.bat` sa GitHub-a (https://github.com/cuparac/Dnevnik-brze-poste/releases/tag/v0.0.1). Ručni build: skripte primaju `BASE_PYTHON` ako `py` launcher ne postoji.
2. Ako test prođe: konačni predlog wxPython-a, izveštaj o kraju FAZE 0 i zahtev za odobrenje FAZE 1.
3. Ako ne prođe: analiza `dijagnostika.txt`/grešaka; ispravka ili prelazak na Tkinter (menja se samo `ui`) i novi test.
4. FAZA 1 (posle odobrenja): po `docs/03-plan-razvoja.md`.

## Kako nastaviti u novoj sesiji

- Okruženje: `.venv` (Python 3.15, arm64) i `build/venv-x86_64` (Rosetta). Testovi: `.venv/bin/python -m pytest -q`.
- Pokretanje: `PYTHONPATH=src .venv/bin/python -m dnevnik`. Dijagnostika: `... -m dnevnik --dijagnostika <folder>`.
- Build-ovi su u `build/` (ne čuvaju se u Git-u).
- GitHub: `main` u `cuparac/Dnevnik-brze-poste` je na bd5208a. **Izdanje `v0.0.1` (pre-release) objavljeno** uz odobrenje vlasnika: https://github.com/cuparac/Dnevnik-brze-poste/releases/tag/v0.0.1 (oba Windows `.exe`, oba macOS zip-a, `pokreni-dijagnostiku.bat`, `dijagnostika-*.txt`). Build run 47540230884 — svi poslovi uspešni.
- GitHub Actions (`.github/workflows/build.yml`, `docs/06-github-build-i-verzije.md`): build za Windows x86/x64 i macOS arm64/x64 na svaki push; tag `v0.x.y` pravi pre-release. Vlasnik je 2026-12-05 tražio v0 izdanja dok projekat ne bude kompletan.

## Istorija sesija

- **2026-12-05 (1):** Pravila projekta. Tri promene specifikacije (.NET/Avalonia → PWA → Python desktop za jednog korisnika); raniji predlozi napušteni pre pisanja koda (`docs/00-dnevnik-odluka.md`). PySide6 isključen zbog Windows 32-bit.
- **2026-12-05 (2):** FAZA 0 prototip sa wxPython-om: 44 testa, macOS arm64 i x86_64 build-ovi rade, Windows skripte i protokol spremni. Ispravljeni: pad zapakovanog programa pri startu (`wx.UILocale`) i velika memorija Excel izvoza. Čeka se test na Windows 10 32-bit.
- **2026-12-05 (3):** GitHub repo i GitHub Actions build za 4 platforme; Windows kao jedan portable `.exe` (instaler uklonjen); v0 pre-release na tag. Svi build-ovi prolaze; ispravljeni Windows UI testovi i merenje memorije na Windows x64.
