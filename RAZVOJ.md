# Razvoj — Dnevnik brze pošte

Uputstvo za pokretanje iz izvornog koda, testove, build za sve platforme i izdavanje nove verzije.
Za korišćenje programa pogledajte [README](README.md) i korisničko uputstvo u programu (<kbd>F1</kbd>).

## Tehnologije

| Deo | Verzija |
|---|---|
| Python | 3.15 (na Windows-u i 32-bitni) |
| GUI | wxPython 4.3.2 (wxWidgets 3.3) |
| Baza | SQLite, SQLAlchemy 2.1, migracije Alembic |
| Izveštaji | ReportLab (PDF), openpyxl (Excel) |
| Uvoz starih Excel `.xls` fajlova (artikli, primaoci) | xlrd (čist Python) |
| HTTPS sertifikati za proveru ažuriranja | certifi |
| Pakovanje | PyInstaller 6 (Windows: jedan `.exe`; macOS: `.app` u zip-u) |
| Windows instalacija | Inno Setup 6.7 (samo pri build-u; prevod `packaging/inno/SerbianLatin.isl`) |
| Testovi | pytest |

Tačne verzije su u `requirements.txt` (program) i `requirements-dev.txt` (testovi i pakovanje). Iste verzije
se koriste na svim platformama.

## Priprema okruženja

**macOS**

```bash
python3.15 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

**Windows** (Python 3.15 sa python.org, sa „py launcher“-om)

```bat
py -3.15 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
```

Za 32-bitni Windows program potreban je 32-bitni Python 3.15 („Windows installer (32-bit)“); build skripta ga
sama pronalazi (`py -3.15-32`) i pravi posebno okruženje u `build\`.

## Pokretanje i testovi

```bash
.venv/bin/python -m pytest -q                 # svi automatski testovi
PYTHONPATH=src .venv/bin/python -m dnevnik    # pokretanje programa
```

Na Windows-u: `.venv\Scripts\python -m pytest -q` i `set PYTHONPATH=src` pa `.venv\Scripts\python -m dnevnik`.

- Baza se pravi pri prvom pokretanju: Windows `%APPDATA%\DnevnikBrzePoste\`, macOS
  `~/Library/Application Support/DnevnikBrzePoste/`.
- Promenljiva okruženja `DNEVNIK_DATA_DIR` zadaje drugi folder za podatke (testovi je koriste, pa nikad ne
  diraju pravu bazu).
- Testovi interfejsa otvaraju prave wxPython prozore, pa im je potreban ekran (lokalno ili GitHub mašina).

## Tehnička provera (dijagnostika)

```bash
PYTHONPATH=src .venv/bin/python -m dnevnik --dijagnostika <folder>
```

Isto radi i zapakovan program: `DnevnikBrzePoste.exe --dijagnostika <folder>`, a za korisnike
`packaging/pokreni-dijagnostiku.bat` (stavlja se pored `.exe`). Provera pravi posebnu test bazu u zadatom
folderu, meri rad sa 50.000 pošiljaka, PDF, Excel, rezervnu kopiju, glavni prozor i pokretanje programa do
prikazanog glavnog prozora (3 puta, sa vremenom po fazama), i upisuje `dijagnostika.txt`. Korisnička baza se ne
dira. Drugi broj test pošiljaka: `--zapisa 200000` (GitHub build tako proverava i veliku bazu na Windows-u).

## Build

Svaka Windows build skripta prvo pokreće sve testove; ako neki ne prođe, build se prekida. Na macOS-u testove pokrenite
posebno. Sa `set DNEVNIK_BUILD=testovi` Windows skripta radi samo testove, a sa `set DNEVNIK_BUILD=program` samo programe
(tako ih GitHub radi istovremeno).

| Platforma | Komanda | Rezultat |
|---|---|---|
| Windows 32-bit | `packaging\build_windows_x86.bat` | `build\dist-win-x86\DnevnikBrzePoste.exe` (portable) i `build\dist-win-x86-instalacija\DnevnikBrzePoste\` |
| Windows 64-bit | `packaging\build_windows_x64.bat` | `build\dist-win-x64\DnevnikBrzePoste.exe` (portable) i `build\dist-win-x64-instalacija\DnevnikBrzePoste\` |
| Windows ARM64 (na ARM Windows-u) | `packaging\build_windows_arm64.bat` | `build\dist-win-arm64\DnevnikBrzePoste.exe` (portable) i `build\dist-win-arm64-instalacija\DnevnikBrzePoste\` |
| macOS (procesor računara) | `.venv/bin/pyinstaller --noconfirm --clean --distpath build/dist-macos-arm64 --workpath build/work-macos-arm64 packaging/DnevnikBrzePoste.spec` | `build/dist-macos-arm64/DnevnikBrzePoste.app` |
| macOS Intel na Apple Silicon-u | isto, ali iz x86_64 okruženja: `arch -x86_64 python3.15 -m venv build/venv-x86_64` | `.app` za Intel |

**Windows instalacija** (posle build-a za istu platformu; potreban je [Inno Setup 6](https://jrsoftware.org/isdl.php)):

```bat
packaging\build_installer.bat x86
```

Rezultat: `build\installer\DnevnikBrzePoste-<verzija>-windows-x86-setup.exe` (isto za `x64` i `arm64`). Build
skripta pravi program dva puta iz iste specifikacije: portable kao jedan fajl, a za instalaciju kao program u folderu
(`DNEVNIK_PAKOVANJE=folder`: `DnevnikBrzePoste.exe` + `_internal`), koji se ne raspakuje pri pokretanju. Instalacija
pre kopiranja briše stari `_internal`. Skripta instalacije je `packaging/DnevnikBrzePoste.iss`: instalacija za trenutnog korisnika bez administratorskih prava,
prečice u meniju Start i na radnoj površini, uklanjanje kroz *Aplikacije*; baza u `%APPDATA%` se ne briše. `AppId`
u skripti se nikad ne menja. Putanja do kompajlera se može zadati sa `set ISCC=C:\…\ISCC.exe`.

Windows skripte se pokreću iz korena projekta. Ako `py` launcher nije instaliran, pre pokretanja zadajte Python:
`set BASE_PYTHON=C:\Putanja\do\python.exe`.

Važno za pakovanje (`packaging/DnevnikBrzePoste.spec`): `numpy` (dolazi uz wxPython) **mora ostati isključen** —
inače ga openpyxl učita, a numpy 2.x ne radi na procesorima bez SSE4.2. Dijagnostika proverava da ga u paketu
nema.

## Automatski build na GitHub-u

`.github/workflows/build.yml` (GitHub Actions):

Build se pokreće **samo za izdanje** (tag `vX.Y.Z`) ili ručno (*Actions → Build → Run workflow*); push na
`main` ga ne pokreće, da se ne troše minuti na GitHub-u. Zato pre slanja taga lokalno prođu testovi i macOS build
sa dijagnostikom.

- **Ručno pokretanje** — testovi, build i dijagnostika za Windows x86, x64 i ARM64 i macOS arm64 i Intel; za
  Windows i instalacija, koja se na GitHub mašini stvarno instalira, pokreće (dijagnostika instaliranog programa),
  instalira ponovo preko postojeće (stari fajlovi iz `_internal` se brišu) i uklanja (proverava se da podaci u
  `%APPDATA%` ostaju); proverava se i ažuriranje sa objavljene 1.1.1 (jedan fajl) na novu instalaciju.
  Programi su u *Actions → build → Artifacts*.
- **Windows testovi** su poseban posao (`windows-testovi`), istovremeno sa pravljenjem i proverom programa. Izdanje se
  pravi samo ako prođu oba posla za sve platforme.
- **Tag `vX.Y.Z`** — isto, pa (ako sve prođe) pravi izdanje na stranici *Releases*, samo sa programima i instalacijama.
  `v0.x.y` je razvojna verzija (pre-release), od `v1.0.0` obično izdanje.
- Glavni rezultati (testovi, dijagnostika, memorija) prikazuju se kao obaveštenja u pregledu build-a.
- GitHub nema 32-bitne Windows mašine: 32-bitni program se tamo proverava kao 32-bitni proces na 64-bitnom
  Windows-u. Pre izdanja ga treba proveriti i na stvarnom Windows 10 32-bit.

## Nova verzija

1. Promenite `__version__` u `src/dnevnik/__init__.py` (npr. `1.0.1`).
2. Na vrh `IZMENE.md` dodajte odeljak `## 1.0.1 — dd.mm.gggg.` sa stavkama `- …` (kratko, za korisnike).
   Od njega se pravi početak opisa izdanja, a program ga prikazuje u „Šta je novo“
   (proba: `PYTHONPATH=src python packaging/izmene.py 1.0.1`).
3. Pokrenite testove.
4. Commit, pa push na `main` i tag iste verzije zajedno (pokreće se jedan build — za izdanje):

   ```bash
   git tag -a v1.0.1 -m "v1.0.1"
   git push origin main v1.0.1
   ```

Workflow prekida izdanje ako se tag i verzija u kodu ne slažu ili ako u `IZMENE.md` nema odeljka za tu verziju.

## Baza i migracije

Šema je u `src/dnevnik/db/models.py`. Svaka izmena šeme ide kroz Alembic migraciju u
`src/dnevnik/migrations/versions/`: novi fajl sa sledećim brojem (`0008_…py`), `revision = "0008"` i
`down_revision` = prethodna migracija. Program pri svakom otvaranju baze primenjuje migracije koje nedostaju, pa
se stare baze i rezervne kopije same nadograđuju. Uz novu migraciju upišite njenu oznaku u `HEAD_REVISION`
(`src/dnevnik/db/session.py`): kada je baza već na toj verziji, Alembic se pri pokretanju ne učitava (test
proverava da se `HEAD_REVISION` slaže sa poslednjom migracijom). Za svaku migraciju dodajte test nadogradnje
(vidi `tests/test_database.py`).

## Struktura

```
src/dnevnik/
  __main__.py      pokretanje (python -m dnevnik), --dijagnostika
  errorlog.py      dnevnik grešaka (greske.log pored baze)
  db/              modeli i otvaranje baze
  migrations/      Alembic migracije
  services/        poslovna logika (bez interfejsa): pošiljke, finansije, izveštaji, uvoz, kopije, ažuriranja…
  ui/              wxPython prozori
  resources/       ikona i korisničko uputstvo (HTML sa slikama)
tests/             pytest (servisi, interfejs, pakovanje)
packaging/         PyInstaller spec, Windows build skripte, Inno Setup instalacija, ikone, dijagnostika, snimci
.github/           GitHub build i slike za README
```

## Pomoćne skripte

- `packaging/snimci_uputstva.py` — snimci ekrana za korisničko uputstvo sa izmišljenim test podacima (samo
  macOS); `--samo-readme` pravi i dodatne snimke za README u `.github/slike/`.
- `packaging/make_icons.py` — pravi `.ico`, `.icns` i ikonu prozora iz `packaging/icons/izvor-ikone.png` (samo kad
  se ikona promeni).
- `packaging/postanski_brojevi.py` — pravi `src/dnevnik/resources/postanski_brojevi.csv` (predlozi za „Mesto“) iz
  PDF spiska pošta Pošte Srbije; traži `pip install pypdf` (nije zavisnost programa). Pokreće se samo kad Pošta
  objavi novi spisak.
- `packaging/izmene.py` — opis izmena za GitHub izdanje iz `IZMENE.md`.

## Pravila koda

- Podaci korisnika se nikad ne šalju na server; mrežne veze su samo provera ažuriranja (javni GitHub API
  izdanja — pri pokretanju, ako nije isključena, i na klik), otvaranje stranica kurira u pregledaču i, samo na zahtev
  korisnika, upit za status kod City Express-a ili Post Express-a (šalje se broj pošiljke i pristup koji je korisnik
  upisao; `services/cityexpress_api.py`, `services/postexpress_api.py`). Post Express još nije isprobano sa pravim
  nalogom.
- Bez lažnih podataka u programu — test podaci samo u testovima i skriptama za snimke.
- Sve promene moraju imati automatske testove; build se ne pravi ako testovi ne prolaze.

---

© 2026 Milan Janković. Sva prava zadržana.
