# PROJECT_STATUS.md — Dnevnik brze pošte

_Poslednje ažuriranje: 2026-12-05_

## Opis projekta

Jednostavna, stabilna desktop aplikacija za **jednog korisnika na jednom računaru**: evidencija pošiljaka, primalaca (sa predlozima), više firmi, više kurirskih službi, statusa sa istorijom, finansija (poštarina, otkupi, isplate, fakture), filteri, statistika, PDF i Excel, backup i restore. Svi podaci su u lokalnoj SQLite bazi. Nema naloga, prijave, servera ni sinhronizacije.

## Platforme

1. **Windows 10 32-bit — primarna i obavezna** (Windows 11 ne postoji u 32-bitnoj verziji).
2. Windows 10/11 64-bit.
3. Windows na ARM procesoru (ARM64) — dodato u FAZI 4 na zahtev vlasnika.
4. macOS Intel i Apple Silicon.

Android i iOS nisu deo projekta.

## Tehnologije

(Od 0.4.1 i `certifi` — lista korenskih sertifikata za proveru ažuriranja, odluka vlasnika 2026-12-06.)

- Python **3.15**, SQLite, SQLAlchemy **2.1.10**, Alembic **1.20.1**, openpyxl **3.1.5**, ReportLab **5.1.3**, PyInstaller **6.22.3**, pytest **9.2.0** (verzije su fiksirane u `requirements*.txt`).
- **GUI: wxPython 4.3.2 — ODOBREN** (vlasnik, 2026-12-05, posle testa na Windows 10 32-bit). PySide6 je isključen: nijedna verzija nema Windows 32-bit paket. Detalji: `docs/01-izbor-gui-frameworka.md`.
- Arhitektura: `docs/02-arhitektura.md`. Delovi su `ui` → `services` → `db`. Novac je `Decimal` u kodu, a u SQLite-u se čuva kao cele pare (`INTEGER`).

**Radni proces:** razvoj lokalno. Lokalni Git repozitorijum sa remote-om `origin` = `https://github.com/cuparac/Dnevnik-brze-poste` (slanje odobrio vlasnik 2026-12-05; push samo kad vlasnik zatraži, bez force push-a). Fazno završavanje: `AGENTS.md`, pravilo 13.

## Trenutna faza: FAZA 4 — Završetak (odobrena 2026-12-06; plan u `docs/10-faza-4.md`)

**FAZA 4:** dodata platforma **Windows ARM64** (zahtev vlasnika): `packaging/build_windows_arm64.bat`, posao `windows (arm64)` na GitHub-u (`windows-11-arm`), dijagnostika prepoznaje ARM64; objavljeno u `v0.4.0` — GitHub build prošao na pravom ARM64 Windows-u. **4b (deo), urađeno lokalno:** meni **Pomoć** — „O programu“ (ikona, verzija, platforma, autor Milan Janković, „© 2026 Milan Janković. Sva prava zadržana.“, putanje baze i kopija) i „Proveri ažuriranja…“ (samo na klik, javni GitHub API izdanja; na Windows-u preuzimanje sa proverom SHA-256 i pokretanje nove verzije posle zatvaranja stare; macOS otvara stranicu izdanja). **4b uputstvo (lokalno, 0.4.2):** korisničko uputstvo (HTML, 19 poglavlja, 6 snimaka sa test podacima), Pomoć → Korisničko uputstvo (F1). Ostalo: 4c priprema za GitHub, 4d završno testiranje, 4e verzija 1.0.

### FAZA 3

**FAZA 3 završena 2026-12-06** uz potvrdu vlasnika: 3a i 3b objavljeni u `v0.3.0`, ispravka `v0.3.1` (clipboard u prozoru provere); provera na Windows 10 32-bit (virtuelna mašina): sva 4 koraka prošla. Adapteri 3c–3e nisu rađeni — vlasnik je odlučio da program ostaje bez API-ja; mogu se dodati kasnije ako vlasnik dobije zvanični pristup.

**FAZA 3:** istraživanje i plan u `docs/09-faza-3.md`. Zvanična javna dokumentacija: Pošta Srbije / Post Express (WSP WebAPI, praćenje jedne i grupe pošiljaka; pristup posle registracije na `b2b@posta.rs`) i delimično BEX (`ShipmentHistory`; ugovor + ključ sa `api@bex.rs`). City Express, D Express, AKS: dokumentacija samo na zahtev. Vlasnik nema API pristup ni kod jednog kurira. **Urađeno (v0.3.0/v0.3.1): 3a** — polje „Stranica za praćenje“ u kurirskim službama (migracija `0007` upisuje zvanične adrese), „Otvori stranicu za praćenje“ kopira broj i otvara stranicu; **3b** — prozor „Provera statusa kod kurira…“ za označene pošiljke, pošiljku po pošiljku, ručni upis statusa sa izvorom u istoriji. Bez servisa treće strane i bez automatskog čitanja stranica (pravilo 16). 3c–3e (adapteri) čekaju API pristup. Servisi treće strane provereni 2026-12-06 — **vlasnik odlučio da program ostaje bez API-ja**.

### Prethodno

**FAZA 1 završena** (izdanja `v0.1.0` i `v0.1.1`). **FAZA 2 završena 2026-12-05** uz potvrdu vlasnika: delovi 2a–2e objavljeni u `v0.2.0`; ispravke posle provere vlasnika: `v0.2.1` (numpy isključen iz paketa — 0.2.0 se nije pokretao na procesoru bez SSE4.2) i `v0.2.2` (prevlačenje zaglavlja kolone). Provera na Windows 10 32-bit (virtuelna mašina bez SSE4.1/SSE4.2): svih 11 koraka prošlo, dijagnostika 179 MB. Izveštaj: kraj `docs/08-faza-2.md`.

FAZA 2 po delovima:
- **2a ✅** Fakture kurira za poštarinu i isplate otkupa: jedna faktura/isplata za više pošiljaka (ista firma i kurir), delimično fakturisanje i delimične isplate, statusi „Fakturisanje“ i „Isplata otkupa“ (računaju se iz stavki), istorija finansijskih izmena, spiskovi sa izmenom i brisanjem, kolone, filteri, pregledi „Nisu fakturisane“ i „Otkupi nisu isplaćeni“, zbirovi u statusnoj traci. Migracija `0005`.
- **2b ✅** Statistika: 9 zbirnih vrednosti, prikaz po kuriru, firmi, godini, mesecu i statusima; klik na vrednost ili dvoklik na red prikazuje te pošiljke u glavnoj tabeli.
- **2c ✅** PDF i Excel sa izborom kolona i zbirnim finansijskim pregledom; uvoz pošiljaka iz Excel-a (prepoznavanje kolona, pregled svakog reda, duplikati, izmena postojećih samo uz izbor, sve-ili-ništa); šablon za uvoz; izvoz primalaca. Ikona programa (Windows .ico, macOS .icns, ikona prozora) iz slike vlasnika.
- **2d ✅** Rezervne kopije: ručna, automatska pri zatvaranju (podrazumevano uključena, poslednjih 7), vraćanje baze iz kopije (provera fajla, kopija trenutne baze pre zamene, nadogradnja starijih kopija), evidencija. Migracija `0006`.
- **2e ✅** Dopune po zahtevu vlasnika: prozor „Obrisane pošiljke“ (vraćanje, upis u istoriju), faktura i isplata otkupa kao PDF za štampu, pamćenje redosleda kolona (i u izveštajima). City Express 8 cifara posle početka — potvrđeno.

FAZA 1 (detalji: `docs/07-rezultati-faze-1.md`): firme, primaoci sa predlozima, kurirske službe i formati brojeva (sa primerima; Post Express `PE`), pošiljke (unos, izmena, kopija, brisanje), statusi preuzimanja i isporuke sa istorijom, filteri i pregledi, datum sa automatskim tačkama, prozori prilagođeni manjim ekranima.

## Implementirane funkcionalnosti

Sve iz FAZE 1 i FAZE 2 iznad, plus iz FAZE 0: PDF i Excel izvoz trenutnog prikaza, rezervna kopija baze u izabrani folder, režim `--dijagnostika`.

FAZA 3: stranica za praćenje i provera statusa (ručni upis). FAZA 4: Windows ARM64, meni Pomoć (O programu, provera i preuzimanje ažuriranja).

FAZA 4: i korisničko uputstvo (F1), svetli/tamni izgled (Datoteka → Izgled; Windows probno).

**Nije urađeno (FAZA 4):** priprema za GitHub (4c, moderan README), završno testiranje, verzija 1.0.

## Testovi

- **Vlasnik, v0.2.1 na Windows 10 32-bit (virtuelna mašina, procesor bez SSE4.1/SSE4.2):** program se pokreće; koraci 1–8, 10 i 11 rade; dijagnostika sve provere prošle, 179 MB (`docs/rezultati/dijagnostika-windows10-32bit-v0.2.1.txt`). **Korak 9: zaglavlje kolone nije htelo da se pomeri** — greška u programu (pritisak na zaglavlje je trošilo sortiranje), ispravljeno u **v0.2.2** (objavljeno).
- GitHub Actions, izdanje `v0.2.2` (run 47576952449): 163/163 na sve 4 platforme — test prevlačenja zaglavlja pravim događajima miša prošao i na Windows x86 i x64; dijagnostika prošla svuda (Windows x86 178 MB, x64 271 MB, macOS Intel 320 MB, arm64 350 MB).
- GitHub Actions, izdanje `v0.2.1` (run 47573148377): 162/162 na sve 4 platforme; dijagnostika prošla svuda, uključujući „Paket bez numpy“: Windows x86 (32-bitni proces) 178 MB, x64 271 MB, macOS Intel 321 MB, arm64 349 MB.
- Dijagnostika vlasnika sa v0.2.0 (Windows 10 32-bit): jedina greška pad numpy-ja; ostalo prošlo, 175 MB. Nova virtuelna mašina (procesor bez SSE4.2); vremena se ne porede sa testovima na ranijim mašinama.
- **Vlasnik, v0.3.0 na Windows 10 32-bit (VM):** koraci 1, 2 i 4 prošli; korak 3 — greška „OpenClipboard Failed“ u prozoru provere (broj se kopirao dvaput zaredom). Ispravka 0.3.1 lokalno: jedno kopiranje, ponovni pokušaji, bez prozora sa greškom; `pytest` **176 passed**, lokalni build i dijagnostika prošli. Dijagnostika vlasnika prošla (`docs/rezultati/dijagnostika-windows10-32bit-v0.3.0.txt`).
- GitHub Actions, izdanje `v0.3.1` (run 47582974764): 176/176 na sve 4 platforme; dijagnostika prošla svuda (Windows x86 179 MB, x64 272 MB, macOS Intel 322 MB, arm64 348 MB).
- GitHub Actions, izdanje `v0.3.0` (run 47580313014): 173/173 na sve 4 platforme; dijagnostika prošla svuda (Windows x86 178 MB, x64 271 MB, macOS Intel 323 MB, arm64 350 MB).
- Svetli/tamni izgled (0.4.2): `pytest` **214 passed**; na Mac-u proveren tamni izgled i promena odmah; GitHub build `v0.4.2` (run 47589822077) prošao na svih 5 platformi: 214 passed svuda, dijagnostika „SVE PROVERE SU PROŠLE“, na Windows x86/x64/ARM64 glavni prozor sa 50.000 redova otvoren u tamnom izgledu („tamni izgled: uključen“), uputstvo i 6 slika u paketu; izdanje sadrži samo 5 programa.
- FAZA 4b uputstvo (0.4.2): `pytest` **209 passed**; svaka putanja menija iz uputstva postoji u programu (test); lokalni macOS build — uputstvo i slike u paketu, dijagnostika prošla.
- **Vlasnik, v0.4.1 na Windows 10 32-bit (VM): „Proveri ažuriranja“ radi.** GitHub izdanje `v0.4.1`: svi poslovi uspešni (izdanje je napravljeno), dijagnostika prošla na svih 5 platformi — Windows x86 183 MB, x64 277 MB, ARM64 279 MB, macOS arm64 350 MB, Intel 324 MB; HTTPS: 428 sertifikata (sistem + certifi) na Windows-u. Broj testova po platformi nije pročitan (GitHub API ograničenje upita), build skripte prekidaju build ako test padne.
- **Vlasnik, v0.4.0 na Windows 10 32-bit (VM):** „Proveri ažuriranja“ — greška sertifikata (Windows nije imao koren GitHub-a). Ispravka **0.4.1** lokalno: lista sertifikata `certifi` uz program, jasnija poruka; `pytest` **203 passed**; veza sa GitHub-om samo sa tom listom proverena; lokalni macOS build i dijagnostika prošli.
- GitHub Actions, izdanje `v0.4.0` (run 47585743415): svih 5 platformi uspešno — macOS 202/202, Windows x86/x64/ARM64 201 prošao + 1 preskočen (test samo za macOS); dijagnostika prošla svuda (Windows x86 182 MB, x64 277 MB, **ARM64 270 MB**, macOS Intel 326 MB, arm64 350 MB); korak HTTPS: 410 sistemskih sertifikata na Windows-u. Provera ažuriranja prepoznaje ARM64 fajl izdanja.
- FAZA 4b deo (0.4.0, O programu i ažuriranja): `pytest` **202 passed**; stvarna provera prema GitHub API-ju i stvarno preuzimanje fajla iz v0.3.1 sa SHA-256; lokalni macOS build — dijagnostika prošla, i bez Python sertifikata (sistemski sertifikati macOS-a). „Preuzmi i pokreni“ se stvarno proverava tek kad posle v0.4.0 bude objavljena novija verzija.
- FAZA 4a (0.4.0, ARM64): `pytest` **178 passed**; ARM64 build još nije pokrenut (GitHub).
- FAZA 3a/3b (0.3.0): `pytest` **173 passed**; lokalni macOS build — dijagnostika zapakovanog programa prošla (492 MB); nadogradnja kopije stvarne baze sa 50.000 zapisa 0006 → 0007: 0,01 s, integritet u redu.
- Ispravka 0.2.1: `pytest` **162 passed**; lokalni macOS build bez numpy-ja, dijagnostika zapakovanog programa prošla (492 MB).
- `pytest`: **156 passed** (macOS arm64, Python 3.15.2), posle dela 2e. Ranije posle 2d: 146. Vraćanje stvarne Windows kopije (50.000 zapisa, šema 0003): 0,13 s. Lokalni macOS build sa ikonom: dijagnostika prošla (497 MB). Dijagnostika iz izvornog koda prošla (Mac 556 MB).
- Nadogradnja kopije stvarne baze sa 50.000 zapisa (0003 → 0005): 0,11 s, integritet u redu.
- GitHub Actions, izdanje `v0.2.0` (run 47555041624): 156/156 na sve 4 platforme; dijagnostika prošla: Windows x86 (32-bitni proces) 180 MB, x64 275 MB, macOS Intel 331 MB, arm64 359 MB.
- GitHub Actions, izdanje `v0.1.1` (run 47550727840): 113/113 na sve 4 platforme; dijagnostika: Windows x86 177 MB, x64 271 MB, macOS Intel 322 MB, arm64 352 MB.
- Dijagnostika iz izvornog koda i iz zapakovane macOS aplikacije: sve provere prošle (memorija na Mac-u 523 MB, ranije 470 MB).
- Zapakovana macOS aplikacija pokrenuta normalno: baza verzije `0003` napravljena.
- GitHub Actions, izdanje `v0.1.0` (run 47548405745): 106/106 na sve 4 platforme; dijagnostika prošla: Windows x86 178 MB, x64 272 MB, macOS Intel 324 MB, arm64 364 MB. Windows anotacija sada tačno prikazuje broj testova.
- Napomena: vlasnik 32-bitne testove radi na virtuelnim mašinama koje se menjaju (naziv korisnika „Test“ ne znači istu mašinu); vremena između testova nisu uporediva.
- Stvarni Windows 10 32-bit (0.1.0): **prošlo** — dijagnostika sve OK, 177 MB, filter/pretraga 0,47 s (`docs/rezultati/dijagnostika-windows10-32bit-v0.1.0.txt`). `v0.1.1` i deo 2a još nisu provereni na stvarnom 32-bitnom sistemu.
- Prethodno: v0.0.2 na GitHub-u — sve platforme prošle; v0.0.1 na stvarnom Windows 10 32-bit — dijagnostika prošla (`docs/rezultati/dijagnostika-windows10-32bit-v0.0.1.txt`).

## Otvoreni problemi / blokeri

1. Nema blokera. v0.2.0 se nije pokretao na procesorima bez SSE4.2 — ispravljeno u v0.2.1 i potvrđeno kod vlasnika. Prevlačenje kolona nije radilo — ispravljeno u v0.2.2 i potvrđeno kod vlasnika.
2. Poslednje izdanje: https://github.com/cuparac/Dnevnik-brze-poste/releases/tag/v0.4.5 (tag na b4b1840). GitHub API bez ključa: 60 upita na sat po javnoj IP adresi — Mac i virtuelna mašina vlasnika dele adresu, pa praćenje build-a ne sme da troši upite (provera na 3 min ili preko stranice izdanja). GitHub upozorava da je Node.js 20 u akcijama zastareo (samo upozorenje; build radi).
3. City Express: 8 cifara posle početka — vlasnik potvrdio (2026-12-05).
3a. D Express i AKS nemaju objavljen oblik broja — bez pravila i primera dok vlasnik ne dostavi pravi broj. Post Express `PE` je sa posta.rs; dužina nije objavljena.
4. Ograničenja: sistemski font za PDF, sporiji start portable `.exe`, nepotpisani programi (odluka vlasnika 2026-12-06: za sada bez sertifikata, proveriti kasnije — `docs/10-faza-4.md`).
5. Odstupanje od osnovnog modela u `docs/02-arhitektura.md` (odeljak 4a): umesto tabela RecipientAddress/RecipientPhone — dva telefona i adrese iz ranijih pošiljaka; broj pošiljke u jednoj koloni u obliku kurira.

## Sledeći koraci

1. ✅ `v0.4.0` objavljena (ARM64 + meni Pomoć), build prošao na svih 5 platformi.
1a. ✅ `v0.4.1` objavljena; vlasnik potvrdio da provera ažuriranja radi. „Preuzmi i pokreni“ se proverava kad izađe sledeća verzija.
2. Vlasnik na Windows 10 32-bit: „O programu“ i „Proveri ažuriranja“ (na v0.4.0 treba da javi da je najnovija). Stvarno „Preuzmi i pokreni“ — kad se objavi sledeća verzija.
2a. Od sledećeg izdanja u release idu samo programi (urađeno lokalno u `build.yml`). Za v1: instalacije za Windows (4e, alat uz odobrenje vlasnika).
3. ✅ `v0.4.2` objavljena; vlasnik potvrdio prelaz 0.4.1 → 0.4.2, F1/uputstvo i tamni izgled.
3c. ✅ `v0.4.4` objavljena 2026-12-06 — GitHub build (run 47595225747) prošao na svih 5 platformi, 238 passed svuda, dijagnostika prošla. Vlasnik potvrdio na Windows-u 2026-12-06 („sve radi“): prelaz 0.4.3 → 0.4.4 sa novim prozorom preuzimanja i brisanjem stare verzije, kućice, strane, klik/strelice čuvaju oznake, pamćenje prozora. Sadrži: klik i strelice uz kućice ne poništavaju oznake, pamćenje prozora. Prelaz 0.4.3 → 0.4.4 je prva stvarna provera novog prozora preuzimanja i brisanja stare verzije.
3b. ✅ `v0.4.3` objavljena 2026-12-06 — GitHub build (run 47593469004) prošao na svih 5 platformi, 230 passed svuda, dijagnostika prošla, izdanje sadrži samo 5 programa. Sadrži: prozor napretka stalne širine, nova verzija briše staru, kućice za označavanje i prikaz po stranama (meni Prikaz). Stvarna provera brisanja tek na prelazu 0.4.3 → sledeća.
3a. Pamćenje širine kolona — ✅ `v0.4.5` objavljena 2026-12-06 — GitHub build (run 47596524940) prošao na svih 5 platformi, 242 passed svuda, dijagnostika prošla. Vlasnik da proba širinu kolona. Digitalni potpis: za sada ne.
3d. Posle v1.0 (odluka vlasnika): Linux kao dodatna platforma — predlog u `docs/10-faza-4.md`, pre početka potvrda vlasnika.
4. 4c (u toku, lokalno): urađeni novi README, RAZVOJ.md, provera ličnih podataka (i Git istorije), `.gitignore`. Čeka se potvrda vlasnika za uklanjanje internih fajlova (`AGENTS.md`, `PROJECT_STATUS.md`, `docs/`) iz javnog repozitorijuma. Zatim 4d, 4e.

## Kako nastaviti u novoj sesiji

- Okruženje: `.venv` (Python 3.15, arm64) i `build/venv-x86_64` (Rosetta). Testovi: `.venv/bin/python -m pytest -q`.
- Pokretanje: `PYTHONPATH=src .venv/bin/python -m dnevnik`. Dijagnostika: `... -m dnevnik --dijagnostika <folder>`.
- Build-ovi su u `build/` (ne čuvaju se u Git-u). Lokalni macOS build: `.venv/bin/python -m PyInstaller --noconfirm --distpath build/dist-macos-arm64 --workpath build/work-macos-arm64 packaging/DnevnikBrzePoste.spec`.
- GitHub: izdanje `v0.4.0` na 907a52a (lokalno posle toga commit-ovi sa statusom/planom 4c); ranije `v0.3.1` na cf577a7 ( ranije `v0.3.0` na 162b075; ranije `v0.2.2` na 5e31ae8; ranije `v0.2.1` na 5096cdf, `v0.2.0` na 38d034a). `gh` nije instaliran — build se prati preko GitHub API-ja (curl). Praćenje build-a: GitHub API za run po SHA i tagu. Ranije: **izdanje `v0.0.2`** (run 47545061653: svi poslovi uspešni, macOS 75/75, Windows testovi prošli jer build skripta inače prekida build; dijagnostika x86 176 MB, x64 265 MB). Ranije: **Izdanje `v0.0.1` (pre-release) objavljeno** uz odobrenje vlasnika: https://github.com/cuparac/Dnevnik-brze-poste/releases/tag/v0.0.1 (oba Windows `.exe`, oba macOS zip-a, `pokreni-dijagnostiku.bat`, `dijagnostika-*.txt`). Build run 47540230884 — svi poslovi uspešni.
- GitHub Actions (`.github/workflows/build.yml`, `docs/06-github-build-i-verzije.md`): build za Windows x86/x64 i macOS arm64/x64 na svaki push; tag `v0.x.y` pravi pre-release. Vlasnik je 2026-12-05 tražio v0 izdanja dok projekat ne bude kompletan.

## Istorija sesija

- **2026-12-05 (1):** Pravila projekta. Tri promene specifikacije (.NET/Avalonia → PWA → Python desktop za jednog korisnika); raniji predlozi napušteni pre pisanja koda (`docs/00-dnevnik-odluka.md`). PySide6 isključen zbog Windows 32-bit.
- **2026-12-05 (2):** FAZA 0 prototip sa wxPython-om: 44 testa, macOS arm64 i x86_64 build-ovi rade, Windows skripte i protokol spremni. Ispravljeni: pad zapakovanog programa pri startu (`wx.UILocale`) i velika memorija Excel izvoza. Čeka se test na Windows 10 32-bit.
- **2026-12-05 (3):** GitHub repo i GitHub Actions build za 4 platforme; Windows kao jedan portable `.exe` (instaler uklonjen); v0 pre-release na tag. Svi build-ovi prolaze; ispravljeni Windows UI testovi i merenje memorije na Windows x64.
- **2026-12-05 (4):** Vlasnik testirao v0.0.1 na stvarnom Windows 10 32-bit: dijagnostika sve prošla (173 MB). Po njegovim primedbama u 0.0.2: datum dan.mesec.godina i City Express početci 688001/002/005. 75 testova prolazi.
- **2026-12-05 (5):** Vlasnik potvrdio 0.0.2 na Windows-u, odobrio wxPython i FAZU 1. FAZA 1 implementirana (0.1.0): firme, primaoci sa predlozima, kuriri i formati brojeva, izmena/kopija/brisanje, statusi sa istorijom, filteri, automatske tačke u datumu. 106 testova prolazi; čeka push i proveru na Windows-u.
- **2026-12-05 (6):** 0.1.0 objavljen i potvrđen na Windows 10 32-bit (177 MB). Dopuna: prozori za manje ekrane, primeri brojeva kurira (zvanični izvori), Post Express `PE`, migracija `0004`. 113 testova prolazi. Lokalni commit, bez push-a (vlasnik).
- **2026-12-05 (7):** v0.1.1 poslat i tagovan (GitHub: 113/113, sve 4 platforme). FAZA 1 zatvorena, FAZA 2 odobrena. Deo 2a: fakture, isplate otkupa, statusi, istorija finansija, migracija `0005`. 122 testa prolaze. Lokalni commit.
- **2026-12-05 (8):** Deo 2b: statistika (zbirne vrednosti, raspodele, klik otvara filtriranu listu). 126 testova prolaze. Lokalni commit.
- **2026-12-05 (9):** Deo 2c: PDF/Excel sa izborom kolona i finansijskim pregledom, uvoz iz Excel-a sa pregledom, šablon, izvoz primalaca; ikona programa. 139 testova prolaze. Lokalni commit.
- **2026-12-05 (10):** Deo 2d: rezervne kopije (ručna, automatska, vraćanje, evidencija), migracija `0006`. FAZA 2 urađena lokalno; 146 testova prolaze. Lokalni commit; čeka se odobrenje za push i `v0.2.0`.
- **2026-12-05 (11):** Po zahtevu vlasnika pre izdanja (2e): vraćanje obrisanih pošiljaka, PDF fakture/isplate za štampu, pamćenje redosleda kolona; City Express 8 cifara potvrđeno. 156 testova prolaze. Lokalni commit; čeka se odobrenje za push i `v0.2.0`.
- **2026-12-05 (12):** Vlasnik odobrio slanje: verzija 0.2.0 poslata i tagovana; GitHub build 156/156 na sve 4 platforme (Windows x86 180 MB). Čeka se provera na Windows 10 32-bit i potvrda kraja FAZE 2.
- **2026-12-05 (13):** Vlasnik prijavio pad v0.2.0 pri pokretanju na Windows 10 32-bit (numpy 2.x traži SSE4.2). Ispravka 0.2.1: numpy isključen iz paketa, provera u dijagnostici, podaci o sistemu pre učitavanja biblioteka, 6 testova; 162 testa prolaze, lokalni build proveren. Vlasnik odobrio slanje: `v0.2.1` poslata i tagovana; GitHub build 162/162 na sve 4 platforme, dijagnostika x86 178 MB. Čeka se provera na vlasnikovoj virtuelnoj mašini (Windows 10 32-bit bez SSE4.2).
- **2026-12-05 (14):** Vlasnik proverio v0.2.1 na Windows 10 32-bit (VM, bez SSE4.1/4.2): pokreće se, svi koraci osim 9 rade, dijagnostika prošla (179 MB). Korak 9: kolona nije htela da se pomeri.
- **2026-12-05 (15):** Uzrok koraka 9: obrađen pritisak na zaglavlje (sortiranje) sprečavao je wx Grid da započne prevlačenje. Ispravka 0.2.2: sortiranje pri puštanju dugmeta ako kolona nije premeštena; testovi sa pravim događajima miša (pada na starom kodu). 163 testa prolaze. Vlasnik odobrio slanje: `v0.2.2` poslata i tagovana; GitHub build 163/163 na sve 4 platforme (test prevlačenja prošao i na Windows-u). Čeka se provera koraka 9 kod vlasnika.
- **2026-12-05 (16):** Vlasnik potvrdio da korak 9 radi na v0.2.2 — **FAZA 2 završena**. FAZA 3 čeka odobrenje.
- **2026-12-05 (17):** Vlasnik odobrio FAZU 3. Istraživanje zvaničnih integracija kurira i plan (`docs/09-faza-3.md`); kod još nije pisan. Za stvarnu proveru statusa potrebni su vlasnikovi pristupni podaci kod kurira.
- **2026-12-05 (18):** Vlasnik nema API pristup; odobrio 3a i 3b. Urađeno: zvanične stranice za praćenje (migracija `0007`), otvaranje stranice sa kopiranjem broja, prozor „Provera statusa kod kurira“; 10 novih testova, 173 prolaze; lokalni build i dijagnostika prošli. Verzija 0.3.0, lokalni commit; čeka se odobrenje za push.
- **2026-12-06 (19):** Provereni besplatni API servisi treće strane (17TRACK, Ship24, AfterShip, TrackingMore, Track123) — nijedan trajno besplatan, nijedan ne pokriva D Express i AKS. Vlasnik: ostaje bez API-ja.
- **2026-12-06 (20):** Vlasnik odobrio slanje: `v0.3.0` poslata i tagovana; GitHub build 173/173 na sve 4 platforme, dijagnostika x86 178 MB. Čeka se provera 3a/3b na Windows 10 32-bit.
- **2026-12-06 (21):** Vlasnik: v0.3.0 koraci 1, 2, 4 prošli, korak 3 greška clipboard-a. Uzrok: dvostruko kopiranje; ispravka 0.3.1 (jedno kopiranje, ponovni pokušaji, bez prozora sa greškom), 3 nova testa, 176 prolaze. Lokalni commit; čeka se odobrenje za push.
- **2026-12-06 (22):** Vlasnik odobrio slanje: `v0.3.1` poslata i tagovana; GitHub build 176/176 na sve 4 platforme, dijagnostika x86 179 MB. Čeka se ponovljena provera koraka 3.
- **2026-12-06 (23):** Vlasnik potvrdio da na v0.3.1 sve radi (korak 3 bez greške) — **FAZA 3 završena** (3a, 3b; bez API-ja). FAZA 4 čeka odobrenje.
- **2026-12-06 (24):** Vlasnik odobrio FAZU 4 i tražio Windows ARM64. Provereni ARM64 paketi svih biblioteka; ARM64 build skripta, GitHub posao, dijagnostika; 2 testa, 178 prolaze. Plan FAZE 4 (`docs/10-faza-4.md`). Verzija 0.4.0, lokalni commit; čeka se odobrenje za push.
- **2026-12-06 (25):** Vlasnik tražio ažuriranja u 4b i prozor „O programu“ (autor Milan Janković, „Sva prava zadržana“, ikona). Urađeno: meni Pomoć, „O programu“, provera ažuriranja preko javnog GitHub API-ja (samo na klik), preuzimanje sa SHA-256 i pokretanje nove verzije posle zatvaranja stare (Windows), sistemski sertifikati na macOS-u, korak dijagnostike; 24 testa, 202 prolaze; stvarna provera i preuzimanje prema GitHub-u. Lokalni commit; čeka se odobrenje za push.
- **2026-12-06 (26):** Vlasnik odobrio slanje: `v0.4.0` poslata i tagovana; GitHub build uspešan na 5 platformi (prvi Windows ARM64: testovi i dijagnostika prošli, 270 MB). Vlasnik dodao zahtev za 4c: moderan README. Čeka se provera v0.4.0 kod vlasnika.
- **2026-12-06 (27):** Vlasnik: na v0.4.0 „Proveri ažuriranja“ — CERTIFICATE_VERIFY_FAILED. Uzrok: Windows 10 nema korene GitHub-a unapred, Python ih ne preuzima. Vlasnik izabrao mogućnost 1: `certifi` uz program; tačna poruka; korak dijagnostike; 203 testa prolaze; verzija 0.4.1, lokalni commit; čeka se odobrenje za push.
- **2026-12-06 (28):** Vlasnik odobrio slanje `v0.4.1` (build u toku). Dopuna vlasnika: izdanje bez nepotrebnih fajlova (urađeno lokalno: objavljuju se samo programi, link na dijagnostiku u opisu; test) i instalacije za Windows od v1 (zapisano u 4e).
- **2026-12-06 (29):** Vlasnik potvrdio: na v0.4.1 provera ažuriranja radi. Izdanje v0.4.1 uspešno, dijagnostika prošla na 5 platformi. Praćenje build-a potrošilo GitHub API ograničenje (60/sat po IP) — ubuduće ređe.
- **2026-12-06 (30):** Vlasnik odobrio uputstvo. Urađeno: korisničko uputstvo (HTML, 19 poglavlja, snimci sa test podacima, skripta za snimke), Pomoć → Korisničko uputstvo (F1), korak dijagnostike, 6 testova (209 prolaze; putanje menija iz uputstva proverene testom). Verzija 0.4.2, lokalni commit; čeka se odobrenje za push.
- **2026-12-06 (31):** Vlasnik tražio svetli/tamni izgled pre slanja. Urađeno: Datoteka → Izgled (Sistemski/Svetli/Tamni), Windows probni tamni izgled (od sledećeg pokretanja, podrazumevano svetao), macOS odmah; boje prilagođene; dijagnostika na Windows-u u tamnom izgledu; obaveštenja GitHub build-a prošireni; 5 testova (214 prolaze); uputstvo dopunjeno. Lokalni commit; čeka se odobrenje za push v0.4.2.
- **2026-12-06 (32):** Vlasnik odobrio slanje: `v0.4.2` poslata i tagovana; GitHub build prošao na svih 5 platformi, izdanje sadrži samo programe. Dopuna za 4c: interni fajlovi da se sklone sa GitHub-a — zapisan predlog (ostaju lokalno; istorija ostaje bez force push-a).
- **2026-12-06 (33):** Zapisano za sledeće: pamćenje širine kolona; digitalni potpis — mogućnosti (Microsoft Store/MSIX, OV sertifikat; Azure Artifact Signing nedostupan za Srbiju) u `docs/10-faza-4.md`, čeka se odluka vlasnika.
- **2026-12-06 (34):** Vlasnik potvrdio v0.4.2 (ažuriranje, uputstvo, tamni izgled); potpis — za sada bez sertifikata (poznato ograničenje). Urađeno 0.4.3: sopstveni prozor napretka stalne širine, nova verzija briše staru (`--obrisi-staru`, čeka da se stara zatvori); 8 testova (221 prolaze); uputstvo dopunjeno. Lokalni commit; čeka se odobrenje za push.
- **2026-12-06 (35):** Vlasnik odobrio kućice. Urađeno: Prikaz → Kućice za označavanje (podrazumevano isključeno, pamti se), kolona „Sve“ uvek prva, klik/razmak menja jedan red, naslov „Sve“ sve/ništa, štikliranje = označavanje; 5 testova (226 prolaze); uputstvo dopunjeno. Lokalni commit; čeka se odobrenje za push 0.4.3.
- **2026-12-06 (36):** Vlasnik tražio strane kao opciju. Urađeno: Prikaz → Prikaz po stranama (podrazumevano isključeno, pamti se), strana = koliko staje u tabelu (prati veličinu prozora), dugmad Prva/Prethodna/Sledeća/Poslednja, Rb. se nastavlja, izvoz uvek sve pošiljke prikaza; 4 testa (230 prolaze); uputstvo dopunjeno. Lokalni commit; čeka se odobrenje za push 0.4.3.
- **2026-12-06 (37):** Vlasnik odobrio slanje: `v0.4.3` poslata i tagovana (main 0c1d90d); GitHub build prošao na svih 5 platformi (230 passed). Vlasnik da proba kućice, strane i prelaz 0.4.2 → 0.4.3.
- **2026-12-06 (38):** Prijava vlasnika na v0.4.3: klik pored kućica poništavao je štiklirane pošiljke. Ispravljeno lokalno: uz kućice i 2+ oznake običan klik samo pomera kursor (kućice, „Sve“, Ctrl/Shift menjaju oznake); provereno pravim događajem klika; 2 testa (232 prolaze); uputstvo dopunjeno. Nije poslato.
- **2026-12-06 (39):** Vlasnik: strelice ne smeju da poništavaju oznake; program da pamti prozor (i uvećanje). Urađeno lokalno (0.4.4): strelice/PgUp/PgDn/Home/End uz kućice i 2+ oznake pomeraju samo kursor; veličina, položaj i uvećanje prozora se čuvaju u bazi pri zatvaranju i vraćaju pri pokretanju (van ekrana → sredina); provereno pravim događajima; 6 testova (238 prolaze); uputstvo dopunjeno. Nije poslato.
- **2026-12-06 (40):** Vlasnik odobrio slanje: `v0.4.4` poslata i tagovana (main 00a8f10); GitHub build prošao na svih 5 platformi (238 passed).
- **2026-12-06 (41):** Vlasnik: README obavezno navodi podržane operativne sisteme. Urađeno: tabela u README (Windows 10 32-bit, Windows 10/11 x64, Windows 11 ARM64, macOS Apple Silicon i Intel; fajl i način provere; najmanje verzije macOS-a izmerene iz biblioteka — 10.15 Intel / 11 Apple Silicon, nije stvarno provereno ispod macOS 15; Linux nije podržan); zastareli redovi u README ispravljeni; zahtev zapisan za 4c. Lokalni commit.
- **2026-12-06 (42):** Vlasnik potvrdio v0.4.4 na Windows-u: sve radi (ažuriranje sa brisanjem stare verzije, prozor preuzimanja, kućice, strane, oznake, pamćenje prozora). Sledeće: pamćenje širine kolona, pa 4c.
- **2026-12-06 (43):** Urađeno lokalno (0.4.5): pamćenje širine kolona (i skrivenih), „Podrazumevana širina kolona“ u meniju zaglavlja; provereno pravim prevlačenjem ivice; 4 testa (242 prolaze); uputstvo dopunjeno; ograničenje uklonjeno. Nije poslato. Sledeće: 4c.
- **2026-12-06 (44):** Vlasnik odobrio slanje: `v0.4.5` poslata i tagovana (main b4b1840); GitHub build prošao na svih 5 platformi (242 passed).
- **2026-12-06 (45):** Vlasnik: u README bez „primarna platforma“ (uklonjeno; interno pravilo 15 ostaje). Pitanje: Linux — provereno: wxPython za Linux nema gotove pakete za 4.3/Python 3.15 (extras.wxpython.org: najnovije 4.2.5, do cp314, samo x86_64, Ubuntu 24.04); odluka vlasnika: Linux kao mogućnost posle v1.0 (zapisano u `docs/10-faza-4.md`).
- **2026-12-06 (46):** Vlasnik potvrdio v0.4.5 i pokrenuo 4c. Urađeno lokalno: novi README (moderan, podržani sistemi, snimci, preuzimanje, prvo pokretanje, podaci, ažuriranja, česta pitanja), RAZVOJ.md, snimci za README (`.github/slike/`), provera ličnih/osetljivih podataka u fajlovima i istoriji (čisto; e-mail vlasnika samo kao autor commit-a), `.gitignore` (slike u korenu), `pyproject.toml`, uklonjene reference na interne dokumente; test linkova (243 prolaze). Čeka se potvrda spiska internih fajlova za uklanjanje iz repozitorijuma.
