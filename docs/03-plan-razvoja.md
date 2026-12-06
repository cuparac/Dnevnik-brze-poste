# 03 — Plan razvoja po fazama

Uslovi za završetak faze: `AGENTS.md`, pravilo 13. Prelazak na sledeću fazu samo uz potvrdu vlasnika.

## FAZA 0 — Tehnička provera (ZAVRŠENA 2026-12-05, wxPython odobren)

| # | Zadatak | Stanje |
|---|---|---|
| 1 | Provera Python-a, GUI frameworka i zavisnosti za Windows 32-bit | ✅ dostupnost paketa proverena (`01-izbor-gui-frameworka.md`): PySide6 ❌, wxPython ✅ |
| 2 | Mali prototip: glavni prozor (izbor firme, tabela), SQLite baza sa migracijom, unos pošiljke | ✅ urađeno, 44 automatska testa prolaze |
| 3 | Samostalni Windows 32-bit build (PyInstaller, jedan portable .exe) | ✅ GitHub Actions (`06-github-build-i-verzije.md`) |
| 4 | Test na stvarnom Windows 10 32-bit sistemu | ✅ vlasnik, v0.0.1 i v0.0.2 |
| 5 | Provera Windows 64-bit | ✅ GitHub Actions (testovi + dijagnostika) |
| 6 | Provera macOS Apple Silicon i Intel | ✅ oba build-a rade (Rosetta i GitHub Intel runner) |
| 7 | PDF i Excel izvoz | ✅ (testovi + dijagnostika) |
| 8 | Dokumentacija rezultata i ograničenja | ✅ `05-rezultati-faze-0.md`, protokol `04-protokol-testa-windows.md` |

Testovi FAZE 0 (pytest, 44): kreiranje baze i migracija, upis i čitanje pošiljke, tačnost novca, filter po firmi, 50.000 zapisa, PDF i Excel izvoz, rezervna kopija (vraćanje baze je u FAZI 2), forme i glavni prozor. Plus dijagnostika i ručni protokol na svakoj platformi (`04-protokol-testa-windows.md`).

## FAZA 1 — Osnovna aplikacija (ZAVRŠENA 2026-12-05: `v0.1.0`/`v0.1.1` potvrđeni na Windows 10 32-bit — `07-rezultati-faze-1.md`)
Glavni prozor, firme (aktivna firma, „Sve firme“, arhiviranje), primaoci sa predlozima, kurirske službe i formati brojeva, pošiljke (unos, izmena, kopiranje, brisanje uz potvrdu, automatsko čuvanje), ručni statusi sa istorijom, filteri i pretraga.

| Zadatak | Stanje |
|---|---|
| Firme: nova, izmena, arhiviranje/vraćanje, aktivna firma se pamti | ✅ |
| Primaoci: automatsko čuvanje, predlozi dok se kuca (ime, telefon, PIB), izmena, dva telefona, ranije adrese, pošiljke primaoca | ✅ (izvoz primalaca: FAZA 2, uz Excel) |
| Kurirske službe: nova, izmena, početci broja, oblik broja, dužina, samo cifre, aktivna | ✅ |
| Pošiljke: unos, izmena, kopiranje, brisanje uz potvrdu (meko), vrsta primaoca, adresa, mesto, napomena | ✅ |
| Automatsko čuvanje (u bazu odmah pri potvrdi; pitanje pri zatvaranju forme sa nesačuvanim izmenama) | ✅ |
| Ručni statusi preuzimanja i isporuke, grupna promena uz potvrdu, istorija | ✅ (fakturisanje i otkup: FAZA 2) |
| Filteri: godina, od–do, firma, kurir, preuzimanje, isporuka, plaćanje, otkup, pretraga; unapred definisani pregledi | ✅ (finansijski pregledi: FAZA 2) |
| Tabela: kvačica „Preuzeto“, izbor vidljivih kolona (pamti se), kopiranje broja, dvoklik = izmena, desni klik = meni | ✅ |
| Datum: samo cifre → tačke same | ✅ |

## FAZA 2 — Finansije i izveštaji ✅ ZAVRŠENA (2026-12-05, izdanje v0.2.2, potvrda vlasnika — `08-faza-2.md`)
Fakture, isplate otkupa, istorija finansijskih izmena, statistika, PDF, Excel izvoz i uvoz, backup i restore.

| Deo | Stanje |
|---|---|
| 2a Finansijska evidencija (fakture, isplate otkupa, delimično, statusi, istorija, filteri, pregledi) | ✅ |
| 2b Statistika (dashboard) | ✅ |
| 2c PDF i Excel (izbor kolona, zbirni pregled; uvoz sa pregledom; izvoz primalaca); ikona programa | ✅ |
| 2d Vraćanje baze iz kopije, automatska kopija, evidencija | ✅ |
| 2e Vraćanje obrisanih pošiljaka, PDF fakture/isplate za štampu, pamćenje redosleda kolona | ✅ |

## FAZA 3 — Kurirske integracije ✅ ZAVRŠENA (2026-12-06, izdanje v0.3.1, potvrda vlasnika — `09-faza-3.md`)
Okvir za adaptere; adapteri samo za zvanično dokumentovane integracije; ručna i grupna provera na zahtev.

| Deo | Stanje |
|---|---|
| 3a Zvanična stranica za praćenje (otvaranje + kopiranje broja) | ✅ (v0.3.0) |
| 3b Provera statusa kod kurira na zahtev, pošiljku po pošiljku (bez API-ja) | ✅ (v0.3.0, ispravka v0.3.1) |
| 3c–3e Adapteri (Pošta, BEX, ostali) | nisu rađeni — vlasnik: bez API-ja (moguće kasnije uz zvanični pristup) |

## FAZA 4 — Završetak (odobrena 2026-12-06; plan — `10-faza-4.md`)
Završno testiranje na svim platformama, portable programi (Windows .exe, macOS .app), korisničko uputstvo, priprema za GitHub, verzija 1.0.

| Deo | Stanje |
|---|---|
| 4a Windows ARM64 (zahtev vlasnika) | urađeno lokalno, čeka GitHub build |
| 4b Meni Pomoć: O programu (autor, prava, ikona), provera i preuzimanje ažuriranja, korisničko uputstvo | urađeno (O programu i ažuriranja u v0.4.0/0.4.1; uputstvo lokalno, 0.4.2) |
| 4c Priprema za GitHub (README, build uputstvo, provera ličnih podataka) | predlog |
| 4d Završno testiranje | predlog |
| 4e Verzija 1.0 | predlog |
