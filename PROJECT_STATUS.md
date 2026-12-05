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
- **GUI: wxPython 4.3.2 — ODOBREN** (vlasnik, 2026-12-05, posle testa na Windows 10 32-bit). PySide6 je isključen: nijedna verzija nema Windows 32-bit paket. Detalji: `docs/01-izbor-gui-frameworka.md`.
- Arhitektura: `docs/02-arhitektura.md`. Delovi su `ui` → `services` → `db`. Novac je `Decimal` u kodu, a u SQLite-u se čuva kao cele pare (`INTEGER`).

**Radni proces:** razvoj lokalno. Lokalni Git repozitorijum sa remote-om `origin` = `https://github.com/cuparac/Dnevnik-brze-poste` (slanje odobrio vlasnik 2026-12-05; push samo kad vlasnik zatraži, bez force push-a). Fazno završavanje: `AGENTS.md`, pravilo 13.

## Trenutna faza: FAZA 1 — Osnovna aplikacija

**Stanje: FAZA 1 objavljena kao `v0.1.0` i potvrđena na stvarnom Windows 10 32-bit (vlasnik: „radi na Windowsu“; dijagnostika sve OK, 177 MB). Posle toga lokalno urađena dopuna (prozori za manje ekrane, primeri brojeva kurira) — commit je lokalni, NIJE poslat na GitHub po želji vlasnika. Za kraj FAZE 1 potrebna je potvrda vlasnika.**

FAZA 0 je završena 2026-12-05: test na stvarnom Windows 10 32-bit prošao (v0.0.1: dijagnostika sve OK, 173 MB; v0.0.2 vlasnik potvrdio da radi), wxPython odobren.

Urađeno u FAZI 1 (detalji: `docs/07-rezultati-faze-1.md`):
- Firme: nova, izmena, arhiviranje/vraćanje; aktivna firma se pamti.
- Primaoci: automatsko čuvanje, predlozi dok se kuca (ime, telefon, PIB), izmena, dva telefona, ranije adrese, pošiljke primaoca. Isto ime sa drugim telefonom se ne spaja.
- Kurirske službe: nova/izmena, početci broja, oblik broja (`#` = cifra), dužina, samo cifre, aktivna. City Express: `### ###/########`, početci 688001/002/005.
- Pošiljke: unos, izmena, kopiranje, brisanje uz potvrdu (meko), vrsta primaoca, adresa, mesto, napomena; pitanje pri zatvaranju forme sa nesačuvanim unosom.
- Statusi preuzimanja i isporuke: kvačica u tabeli, grupna promena uz potvrdu, istorija (`status_change`).
- Filteri: firma, godina, od–do, kurir, preuzimanje, isporuka, plaćanje, otkup, pretraga; pregledi; poništavanje.
- Tabela: nove kolone, izbor vidljivih kolona (pamti se), kopiranje broja, meni na desni klik.
- Datum: cifre → tačke same (`05122026` → `05.12.2026.`), „Kalendar…“.
- Pretraga ne razlikuje velika/mala slova ni za č ć š ž đ (SQLite `lower` zamenjen Python verzijom).
- Migracija `0003`; nadogradnja stvarne baze sa 50.000 zapisa iz Windows testa: 0,23 s, bez gubitka podataka.
- Dopuna (lokalno): prozori se prilagođavaju ekranu (glavni prozor ne veći od ekrana, dugmad i filteri se prelamaju, forme se skroluju a dugmad ostaju vidljiva); kod kurira „Primer broja“ (pomoć u formi), Post Express mora početi sa `PE`; migracija `0004`. Izvori za oblike brojeva: `docs/07-rezultati-faze-1.md`.

## Implementirane funkcionalnosti

Sve iz FAZE 1 iznad, plus iz FAZE 0: PDF i Excel izvoz trenutnog prikaza, rezervna kopija baze u izabrani folder, režim `--dijagnostika`.

**Nije urađeno (FAZA 2–3):** fakturisanje i isplate otkupa (statusi, fakture, isplate, finansijska istorija), finansijski pregledi, statistika, uvoz iz Excel-a, izvoz primalaca, vraćanje baze iz kopije, provera statusa kod kurira. Nema prozora za vraćanje obrisanih pošiljaka.

## Testovi

- `pytest`: **113 passed** (macOS arm64, Python 3.15.2), posle dopune. Dijagnostika iz izvornog koda prošla.
- Dijagnostika iz izvornog koda i iz zapakovane macOS aplikacije: sve provere prošle (memorija na Mac-u 523 MB, ranije 470 MB).
- Zapakovana macOS aplikacija pokrenuta normalno: baza verzije `0003` napravljena.
- GitHub Actions, izdanje `v0.1.0` (run 47548405745): 106/106 na sve 4 platforme; dijagnostika prošla: Windows x86 178 MB, x64 272 MB, macOS Intel 324 MB, arm64 364 MB. Windows anotacija sada tačno prikazuje broj testova.
- Stvarni Windows 10 32-bit (0.1.0): **prošlo** — dijagnostika sve OK, 177 MB, filter/pretraga 0,47 s (`docs/rezultati/dijagnostika-windows10-32bit-v0.1.0.txt`). Dopuna još nije proverena na Windows-u (biće u sledećem izdanju).
- Prethodno: v0.0.2 na GitHub-u — sve platforme prošle; v0.0.1 na stvarnom Windows 10 32-bit — dijagnostika prošla (`docs/rezultati/dijagnostika-windows10-32bit-v0.0.1.txt`).

## Otvoreni problemi / blokeri

1. Nema blokera.
2. Izdanje: https://github.com/cuparac/Dnevnik-brze-poste/releases/tag/v0.1.0 (`main` na 6adf37f).
3. Dužina City Express broja (8 cifara posle početka) je iz primera u specifikaciji — vlasnik treba da potvrdi (menja se u Šifarnici → Kurirske službe).
3a. D Express i AKS nemaju objavljen oblik broja — bez pravila i primera dok vlasnik ne dostavi pravi broj. Post Express `PE` je sa posta.rs; dužina nije objavljena.
4. Ograničenja: sistemski font za PDF, sporiji start portable `.exe`, nepotpisani programi, redosled kolona se ne pamti, nema vraćanja obrisanih pošiljaka.
5. Odstupanje od osnovnog modela u `docs/02-arhitektura.md` (odeljak 4a): umesto tabela RecipientAddress/RecipientPhone — dva telefona i adrese iz ranijih pošiljaka; broj pošiljke u jednoj koloni u obliku kurira.

## Sledeći koraci

1. Vlasnik: pregled lokalne dopune; kada odobri — push i novo izdanje (npr. `v0.1.1`) i provera na Windows 10 32-bit (posebno na manjem monitoru).
2. Posle potvrde vlasnika: kraj FAZE 1, odobrenje FAZE 2 (finansije, fakture, isplate otkupa, statistika, uvoz/izvoz, vraćanje kopije).

## Kako nastaviti u novoj sesiji

- Okruženje: `.venv` (Python 3.15, arm64) i `build/venv-x86_64` (Rosetta). Testovi: `.venv/bin/python -m pytest -q`.
- Pokretanje: `PYTHONPATH=src .venv/bin/python -m dnevnik`. Dijagnostika: `... -m dnevnik --dijagnostika <folder>`.
- Build-ovi su u `build/` (ne čuvaju se u Git-u). Lokalni macOS build: `.venv/bin/python -m PyInstaller --noconfirm --distpath build/dist-macos-arm64 --workpath build/work-macos-arm64 packaging/DnevnikBrzePoste.spec`.
- GitHub: `origin/main` je na 6adf37f (izdanje `v0.1.0`); lokalni commit-i posle toga nisu poslati. Ranije: **izdanje `v0.0.2`** (run 47545061653: svi poslovi uspešni, macOS 75/75, Windows testovi prošli jer build skripta inače prekida build; dijagnostika x86 176 MB, x64 265 MB). Ranije: **Izdanje `v0.0.1` (pre-release) objavljeno** uz odobrenje vlasnika: https://github.com/cuparac/Dnevnik-brze-poste/releases/tag/v0.0.1 (oba Windows `.exe`, oba macOS zip-a, `pokreni-dijagnostiku.bat`, `dijagnostika-*.txt`). Build run 47540230884 — svi poslovi uspešni.
- GitHub Actions (`.github/workflows/build.yml`, `docs/06-github-build-i-verzije.md`): build za Windows x86/x64 i macOS arm64/x64 na svaki push; tag `v0.x.y` pravi pre-release. Vlasnik je 2026-12-05 tražio v0 izdanja dok projekat ne bude kompletan.

## Istorija sesija

- **2026-12-05 (1):** Pravila projekta. Tri promene specifikacije (.NET/Avalonia → PWA → Python desktop za jednog korisnika); raniji predlozi napušteni pre pisanja koda (`docs/00-dnevnik-odluka.md`). PySide6 isključen zbog Windows 32-bit.
- **2026-12-05 (2):** FAZA 0 prototip sa wxPython-om: 44 testa, macOS arm64 i x86_64 build-ovi rade, Windows skripte i protokol spremni. Ispravljeni: pad zapakovanog programa pri startu (`wx.UILocale`) i velika memorija Excel izvoza. Čeka se test na Windows 10 32-bit.
- **2026-12-05 (3):** GitHub repo i GitHub Actions build za 4 platforme; Windows kao jedan portable `.exe` (instaler uklonjen); v0 pre-release na tag. Svi build-ovi prolaze; ispravljeni Windows UI testovi i merenje memorije na Windows x64.
- **2026-12-05 (4):** Vlasnik testirao v0.0.1 na stvarnom Windows 10 32-bit: dijagnostika sve prošla (173 MB). Po njegovim primedbama u 0.0.2: datum dan.mesec.godina i City Express početci 688001/002/005. 75 testova prolazi.
- **2026-12-05 (5):** Vlasnik potvrdio 0.0.2 na Windows-u, odobrio wxPython i FAZU 1. FAZA 1 implementirana (0.1.0): firme, primaoci sa predlozima, kuriri i formati brojeva, izmena/kopija/brisanje, statusi sa istorijom, filteri, automatske tačke u datumu. 106 testova prolazi; čeka push i proveru na Windows-u.
- **2026-12-05 (6):** 0.1.0 objavljen i potvrđen na Windows 10 32-bit (177 MB). Dopuna: prozori za manje ekrane, primeri brojeva kurira (zvanični izvori), Post Express `PE`, migracija `0004`. 113 testova prolazi. Lokalni commit, bez push-a (vlasnik).
