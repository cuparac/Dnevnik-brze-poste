# 03 — Plan razvoja po fazama

Uslovi za završetak faze: `AGENTS.md`, pravilo 13. Prelazak na sledeću fazu samo uz potvrdu vlasnika.

## FAZA 0 — Tehnička provera (u toku — čeka test na Windows 10 32-bit)

| # | Zadatak | Stanje |
|---|---|---|
| 1 | Provera Python-a, GUI frameworka i zavisnosti za Windows 32-bit | ✅ dostupnost paketa proverena (`01-izbor-gui-frameworka.md`): PySide6 ❌, wxPython ✅ |
| 2 | Mali prototip: glavni prozor (izbor firme, tabela), SQLite baza sa migracijom, unos pošiljke | ✅ urađeno, 44 automatska testa prolaze |
| 3 | Samostalni Windows 32-bit build (PyInstaller, jedan portable .exe) | ⏳ skripta spremna; build radi GitHub Actions (`06-github-build-i-verzije.md`) |
| 4 | Test na stvarnom Windows 10 32-bit sistemu | ⏳ zahteva 32-bitni Windows |
| 5 | Provera Windows 64-bit | ⏳ skripta spremna; zahteva Windows računar |
| 6 | Provera macOS Apple Silicon i Intel | ✅ oba build-a rade (Intel preko Rosetta-e) |
| 7 | PDF i Excel izvoz | ✅ (testovi + dijagnostika) |
| 8 | Dokumentacija rezultata i ograničenja | ✅ `05-rezultati-faze-0.md`, protokol `04-protokol-testa-windows.md` |

Testovi FAZE 0 (pytest, 44): kreiranje baze i migracija, upis i čitanje pošiljke, tačnost novca, filter po firmi, 50.000 zapisa, PDF i Excel izvoz, rezervna kopija (vraćanje baze je u FAZI 2), forme i glavni prozor. Plus dijagnostika i ručni protokol na svakoj platformi (`04-protokol-testa-windows.md`).

## FAZA 1 — Osnovna aplikacija
Glavni prozor, firme (aktivna firma, „Sve firme“, arhiviranje), primaoci sa predlozima, kurirske službe i formati brojeva, pošiljke (unos, izmena, kopiranje, brisanje uz potvrdu, automatsko čuvanje), ručni statusi sa istorijom, filteri i pretraga.

## FAZA 2 — Finansije i izveštaji
Fakture, isplate otkupa, istorija finansijskih izmena, statistika, PDF, Excel izvoz i uvoz, backup i restore.

## FAZA 3 — Kurirske integracije
Okvir za adaptere; adapteri samo za zvanično dokumentovane integracije; ručna i grupna provera na zahtev.

## FAZA 4 — Završetak
Završno testiranje na svim platformama, portable programi (Windows .exe, macOS .app), korisničko uputstvo, priprema za GitHub, verzija 1.0.
