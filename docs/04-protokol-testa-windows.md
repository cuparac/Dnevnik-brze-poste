# 04 — Protokol testa: Windows 32-bit (obavezno) i Windows 64-bit

Cilj: potvrditi **stvarnim pokretanjem** da program radi na Windows 10 32-bit. Build sam po sebi nije dokaz.

Windows program je **jedan portable `.exe` fajl**: nema instalacije, samo se kopira i pokrene.

## Korak 1 — Preuzimanje programa

**Uobičajeno: gotov program sa GitHub-a** (build radi GitHub, vidi `06-github-build-i-verzije.md`):
- izdanje: stranica *Releases* repoa → `DnevnikBrzePoste-<verzija>-windows-x86.exe` i `pokreni-dijagnostiku.bat`;
- ili poslednji build: *Actions → Build → poslednji uspešan → Artifacts → windows-x86* (zip; potrebna je prijava na GitHub).

**Alternativa: ručni build na Windows računaru**
1. Instalirati **Python 3.15 za Windows, 32-bit** sa python.org („Windows installer (32-bit)“).
2. Preuzeti projekat (*Code → Download ZIP* na GitHub-u) i raspakovati ga u putanju bez razmaka i zagrada, npr. `C:\DnevnikBrzePoste`.
3. U Command Prompt-u u tom folderu pokrenuti `packaging\build_windows_x86.bat` (za 64-bit: `build_windows_x64.bat`).
   - Ako komanda `py` ne postoji: pre toga `set BASE_PYTHON=C:\Putanja\do\python.exe`.
4. Skripta instalira zavisnosti, **pokreće sve automatske testove** (prekida build ako ne prođu) i pravi `build\dist-win-x86\DnevnikBrzePoste.exe`.

## Korak 2 — Test na stvarnom Windows 10 32-bit računaru

0. Potvrditi da je sistem 32-bitni: *Settings → System → About → System type: „32-bit operating system“*.
1. Kopirati `DnevnikBrzePoste-...-windows-x86.exe` i `pokreni-dijagnostiku.bat` u isti folder (npr. `C:\DnevnikBrzePoste`).
   - Program nije digitalno potpisan: Windows može prikazati „Windows protected your PC“ → *More info → Run anyway*.
2. Pokrenuti **`pokreni-dijagnostiku.bat`** dvoklikom.
   - Radi nad posebnom test bazom; prava baza se ne dira. Traje do nekoliko minuta (50.000 test zapisa, PDF, Excel, rezervna kopija, prozor).
   - Na kraju se otvara `dijagnostika.txt`. Svi rezultati su u folderu `DnevnikBrzePoste-dijagnostika` na radnoj površini.
   - Red „Windows arhitektura“ mora pokazati **„32-bitni Windows“**, a red „Python“ — **„proces je 32-bitni“**.
3. Pokrenuti sam `.exe` dvoklikom i ručno proveriti:

| # | Provera | Očekivano | Rezultat |
|---|---|---|---|
| 1 | Pokretanje | Glavni prozor se otvara bez instalacije i bez prijave (prvo pokretanje može trajati nekoliko sekundi duže) | |
| 2 | Nova firma | „Nova firma“ → naziv „Test Šabac“ → Sačuvaj; firma izabrana u polju „Firma“ | |
| 3 | Validacija | „Nova firma“ sa PIB „123“ → poruka „PIB mora imati tačno 9 cifara.“ | |
| 4 | Nova pošiljka | Primalac „Đura Jakšić“, poštarina „350,00“, otkup „1.000,00“, broj „688 001/12345678“ → red u tabeli | |
| 5 | Enter | U formi pošiljke Enter prelazi na sledeće polje | |
| 6 | Datum | Datum slanja je u srpskom formatu (ako je Windows podešen na srpski) | |
| 7 | Primalac plaća | Izbor „Primalac“ → oznaka „Poštarina (ako je poznata)“; čuvanje bez poštarine uspeva | |
| 8 | Više firmi | Druga firma + pošiljka; izbor firme menja tabelu; „Sve firme“ prikazuje sve | |
| 9 | Pretraga | Kucanje „12345678“ u pretragu filtrira tabelu | |
| 10 | Sortiranje i kolone | Klik na zaglavlje sortira; kolone se mogu razvlačiti i premeštati | |
| 11 | PDF | „PDF izveštaj“ → fajl se otvara, srpska slova ispravna, landscape, „Strana 1“ | |
| 12 | Excel | „Excel izvoz“ → otvara se u Excel-u ili LibreOffice-u, iznosi su brojevi | |
| 13 | Rezervna kopija | „Rezervna kopija“ → izabrati folder → poruka o uspehu, fajl postoji | |
| 14 | Trajnost | Zatvoriti i ponovo pokrenuti program → podaci su tu | |
| 15 | Bez instalacije | Program radi i kada se `.exe` premesti u drugi folder; podaci ostaju (baza je u `%APPDATA%\DnevnikBrzePoste`) | |

4. Poslati: `dijagnostika.txt`, `dijagnostika_prozor.png`, popunjenu tabelu i eventualne poruke o greškama (snimak ekrana).

## Korak 3 — Windows 64-bit

Isto sa `DnevnikBrzePoste-...-windows-x64.exe` na 64-bitnom Windows 10 ili 11 (dovoljni su dijagnostika i stavke 1, 4, 11, 12).

**Dodatno:** 32-bitni program (x86) treba da radi i na 64-bitnom Windows-u (dijagnostika tada pokazuje „64-bitni Windows“ i „proces je 32-bitni“). To GitHub proverava pri svakom build-u.
