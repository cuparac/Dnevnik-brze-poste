# AGENTS.md — Trajna pravila projekta „Dnevnik brze pošte“

Ova pravila važe za svaku sesiju i svakog agenta koji radi na projektu.

## Pravila

1. **Jezik:** Koristi srpski jezik za dokumentaciju i za komunikaciju sa vlasnikom projekta.
2. **Pre izmena:** Pre bilo kakve izmene pročitaj `AGENTS.md` i `PROJECT_STATUS.md`.
3. **Arhitektura i tehnologije:** Poštuj dogovorenu arhitekturu i tehnologije (zapisane u `PROJECT_STATUS.md`).
4. **Promena arhitekture:** Ne menjaj arhitekturu bez prethodnog obrazloženja i saglasnosti vlasnika projekta.
5. **Bez izmišljanja:** Ne izmišljaj funkcionalnosti koje nisu implementirane — ni u kodu, ni u dokumentaciji, ni u izveštajima.
6. **Bez praznih kontrola:** Ne ostavljaj dugmad i kontrole bez funkcionalnosti.
7. **Bez lažnih podataka:** Ne koristi lažne podatke kao zamenu za stvarnu bazu u produkcionom kodu (test podaci su dozvoljeni samo u testovima i seed/fixture fajlovima).
8. **Status posle faze:** Nakon svake završene faze ažuriraj `PROJECT_STATUS.md`.
9. **Testiranje:** Sve promene moraju biti testirane. Rezultat testiranja se navodi iskreno, uključujući neuspele testove.
10. **Blokeri:** Ako postoji problem koji blokira razvoj, prvo ga prijavi i predloži rešenje, pa tek onda nastavi.
11. **Samo lokalni rad:** Razvoj se obavlja isključivo lokalno, u postojećem folderu projekta. Git trenutno nije obavezan (odluka vlasnika iz konačne specifikacije, 2026-12-05). U folderu postoji lokalni Git repozitorijum. **Vlasnik je 2026-12-05 izričito odobrio slanje u svoj repo `https://github.com/cuparac/Dnevnik-brze-poste`** (remote `origin`). Slanje (`git push`) u taj repo radi se samo kada ga vlasnik zatraži ili odobri za konkretne promene; bez force push-a. Zabranjeno je dodavanje drugih remote-a i slanje projekta na bilo koji drugi server.
12. **Priprema za GitHub na kraju:** Projekat se vodi tako da se kasnije lako postavi na GitHub. Po završetku razvoja pripremi `README.md`, `.gitignore` i uputstvo za instalaciju, pokretanje i build, i proveri da u projektu nema ličnih ni osetljivih podataka. Samo postavljanje na GitHub radi vlasnik projekta ili se radi uz njegovo izričito odobrenje.
13. **Fazno završavanje:** Sledeća faza ne počinje dok prethodna nema: uspešan build, prolazne odgovarajuće automatske testove, nijednu kritičnu grešku, stvarno proverene nove funkcionalnosti, ažuriranu dokumentaciju i ažuriran `PROJECT_STATUS.md`. Neuspešan build ili test se nikad ne prikazuje kao uspešan; testovi se ne preskaču; TODO komentari i lažne implementacije nisu zamena za funkcionalnost. Na kraju faze ide izveštaj (šta je urađeno, rezultati testova, problemi, šta sledi), a za prelazak na sledeću fazu potrebna je potvrda vlasnika.
14. **Konačna specifikacija (2026-12-05):** jednostavna desktop aplikacija za **jednog korisnika na jednom računaru**. Nema naloga, prijave, lozinke, uloga, servera, cloud-a, PostgreSQL-a ni sinhronizacije. Python 3, SQLite, SQLAlchemy 2.x, Alembic, PyInstaller, pytest, openpyxl, ReportLab. Više firmi ostaje podržano. Nema nepotrebnih slojeva, servisa u pozadini ni zavisnosti.
15. **Windows 32-bit je primarna platforma:** Sve tehnološke odluke se donose prvenstveno prema Windows 32-bit kompatibilnosti; Windows 64-bit i macOS (Intel i Apple Silicon) su dodatne platforme. Windows 32-bit kompatibilnost se nikad ne žrtvuje radi lepšeg interfejsa ili lakšeg razvoja. Kompatibilnost se potvrđuje **stvarnim pokretanjem** na 32-bitnom Windows-u, ne samo uspešnim build-om. GUI framework se konačno bira tek posle uspešnog testa prototipa na stvarnom 32-bitnom sistemu i odobrenja vlasnika (vidi `docs/01-izbor-gui-frameworka.md`).
16. **Kurirske integracije:** Provera statusa samo na zahtev korisnika i samo preko zvanične, dokumentovane integracije. Bez lažnih API integracija, izmišljenih adresa i zaobilaženja zaštita.

## Kraj sesije

Na kraju svake sesije ažuriraj `PROJECT_STATUS.md` tako da sledeća sesija može da nastavi rad bez ponovnog analiziranja celog projekta: šta je urađeno, trenutno stanje, otvoreni problemi i sledeći koraci.
