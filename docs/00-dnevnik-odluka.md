# 00 — Dnevnik odluka

| Datum | Odluka | Napomena |
|---|---|---|
| 2026-12-05 | Pravila projekta, samo lokalni rad, bez GitHub-a | `AGENTS.md` |
| 2026-12-05 | Master prompt: C#/.NET 10 + Avalonia | Napušteno pre pisanja koda. Avalonia 12 vodi Windows x86 samo kao Tier 3. |
| 2026-12-05 | Promena na PWA (Django + React) | Napušteno pre pisanja koda. Vlasnik traži klasičnu Windows aplikaciju, bez web pregledača. |
| 2026-12-05 | **Konačna specifikacija:** desktop, jedan korisnik, lokalni SQLite, bez naloga, servera i sinhronizacije; Python + SQLAlchemy + Alembic + PyInstaller + pytest + openpyxl + ReportLab; Android i iOS nisu deo projekta | `AGENTS.md`, pravila 14–16 |
| 2026-12-05 | **Windows 32-bit je primarna platforma**; GUI framework se bira prema njoj, tek posle testa na stvarnom 32-bitnom sistemu | `AGENTS.md`, pravilo 15 |
| 2026-12-05 | Git nije obavezan | Lokalni repozitorijum postoji (bez commit-a, bez remote-a); ne koristi se kao uslov faze |
| 2026-12-05 | **Windows: bez instalacije — jedan portable `.exe`** (Inno Setup instaler uklonjen); baza ostaje u `%APPDATA%\DnevnikBrzePoste` | Vlasnik; `docs/06-github-build-i-verzije.md` |
| 2026-12-05 | GitHub Actions pravi programe za sve platforme; v0 izdanja (pre-release) do kompletnog projekta | Vlasnik |
| 2026-12-05 | **Test na stvarnom Windows 10 32-bit prošao** (v0.0.1, 173 MB) | `docs/05-rezultati-faze-0.md` |
| 2026-12-05 | Datum se svuda unosi i prikazuje kao dan.mesec.godina, nezavisno od podešavanja sistema | Vlasnik |
| 2026-12-05 | City Express broj pošiljke počinje sa 688001, 688002 ili 688005; početci se čuvaju u bazi uz kurira | Vlasnik |
| 2026-12-05 | PySide6 isključen: nijedna verzija nema Windows 32-bit paket. **Predlog: wxPython 4.3.2 + Python 3.15**, rezerva Tkinter | `docs/01-izbor-gui-frameworka.md`; čeka test prototipa i odobrenje |
| 2026-12-05 | **wxPython 4.3.2 + Python 3.15 odobreni kao konačna tehnologija; FAZA 0 završena; odobren početak FAZE 1** | Vlasnik, posle provere v0.0.2 na Windows 10 32-bit |
| 2026-12-05 | Datum: korisnik može da kuca samo cifre, program sam dodaje tačke (05122026 → 05.12.2026.) | Vlasnik |
| 2026-12-05 | Prozori menjaju veličinu i prilagođavaju se ekranu (nema fiksnih veličina); duge forme se skroluju | Vlasnik pitao zbog manjih monitora; `docs/07-rezultati-faze-1.md` |
| 2026-12-05 | Kod kurira se upisuje **primer broja** (samo pomoć pri unosu). Pravila se uvode samo ako ih kurir zvanično objavljuje: Post Express mora početi sa `PE`; za BEX, D Express i AKS nema objavljenog pravila | Vlasnik tražio oblike brojeva; izvori u `docs/07-rezultati-faze-1.md` |
| 2026-12-05 | **FAZA 1 završena** (v0.1.0 i v0.1.1 na GitHub-u, potvrda na Windows 10 32-bit); **odobren početak FAZE 2** | Vlasnik |
| 2026-12-05 | Finansije: statusi fakturisanja i isplate otkupa se računaju iz faktura i isplata (nisu ručni); faktura/isplata je za jednu firmu i jednog kurira; pošiljka na fakturi/isplati se ne briše i iznosi joj se ne smanjuju ispod pokrivenog | `docs/08-faza-2.md` |
| 2026-12-05 | Automatska rezervna kopija pri zatvaranju programa je podrazumevano uključena (folder `rezervne-kopije` pored baze, poslednjih 7); menja se u prozoru „Rezervne kopije“ | Zaštita podataka; bez servisa u pozadini |
| 2026-12-05 | Ikona programa iz slike vlasnika (`packaging/icons/izvor-ikone.png`) | Vlasnik |
| 2026-12-05 | City Express: posle početka 688001/688002/688005 dolazi **8 cifara** (potvrda pravila koje je već bilo u programu) | Vlasnik |
| 2026-12-06 | README bez oznake „primarna platforma“ (interno pravilo 15 ostaje). Linux: mogućnost za posle v1.0, ne pre | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | Pamćenje širine kolona (i skrivenih) uz „Podrazumevana širina kolona“ u meniju zaglavlja | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | Uz kućice i 2+ oznake klik i strelice ne poništavaju oznake; program pamti veličinu, položaj i uvećanje prozora (u bazi, važi i posle ažuriranja) | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | Prikaz po stranama kao opcija (Prikaz → Prikaz po stranama, podrazumevano isključeno); strana = koliko staje u tabelu; oznake po strani; izvoz i zbirovi za ceo prikaz | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | Kućice za označavanje kao opcija: Prikaz → Kućice za označavanje (podrazumevano isključeno), štikliranje = označavanje reda | Vlasnik odobrio predlog; `docs/10-faza-4.md` |
| 2026-12-06 | Digitalni potpis: za sada bez sertifikata, ostaje u poznatim ograničenjima (proveriti kasnije). Ažuriranje: nova verzija briše staru; prozor napretka stalne širine (0.4.3) | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | Sledeće: pamćenje širine kolona; digitalni potpis — mogućnosti zapisane, odluka vlasnika (trošak/nalog) | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | 4c: interni fajlovi (AGENTS.md, PROJECT_STATUS.md, docs/) se uklanjaju iz javnog repozitorijuma i ostaju lokalno; spisak potvrđuje vlasnik | Vlasnik (predlog); `docs/10-faza-4.md` |
| 2026-12-06 | Svetli/tamni izgled (Datoteka → Izgled); na Windows-u probna podrška wxWidgets-a, podrazumevano svetao | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | Izdanja: samo programi (bez `dijagnostika-*.txt` i `pokreni-dijagnostiku.bat`); od v1 i instalacije za Windows (4e) | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | Ispravka 0.4.1: uz program lista korenskih sertifikata (`certifi`), jer Windows 10 nema sve korene unapred (greška sertifikata kod vlasnika na v0.4.0) | Vlasnik (mogućnost 1); `docs/10-faza-4.md` |
| 2026-12-06 | 4c: `README.md` treba da bude moderan i što bolji (značke, snimci ekrana, tabela preuzimanja, česta pitanja) | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | 4b dopuna: „O programu“ sa ikonom, autor **Milan Janković**, „Sva prava zadržana“; podrška za ažuriranja — provera samo na klik preko javnog GitHub API-ja izdanja, preuzimanje sa proverom SHA-256, pokretanje nove verzije posle zatvaranja stare | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | **Odobren početak FAZE 4**; dodaje se **Windows ARM64** kao platforma (zahtev vlasnika): build na GitHub-ovom ARM64 Windows-u | Vlasnik; `docs/10-faza-4.md` |
| 2026-12-06 | **FAZA 3 završena** (v0.3.1: 3a i 3b provereni na Windows 10 32-bit); adapteri 3c–3e nisu rađeni (bez API-ja); FAZA 4 čeka odobrenje | Vlasnik |
| 2026-12-06 | Provereni besplatni API servisi treće strane (17TRACK: jednokratno 200 brojeva, bez D Express-a i AKS-a; Ship24: 10 mesečno); **vlasnik odlučio: ostaje bez API-ja**, pravilo 16 se ne menja | Vlasnik; `docs/09-faza-3.md` |
| 2026-12-05 | FAZA 3 bez API-ja (vlasnik nema pristup): 3a zvanična stranica za praćenje + kopiranje broja, 3b provera statusa pošiljku po pošiljku uz ručni upis; bez servisa treće strane i bez automatskog čitanja stranica; adapteri čekaju pristup | Vlasnik; pravilo 16; `docs/09-faza-3.md` |
| 2026-12-05 | **Odobren početak FAZE 3**; istraživanje: zvanična javna dokumentacija postoji za Poštu Srbije (WSP WebAPI) i delimično za BEX; za sve je potreban nalog/ugovor vlasnika; City Express, D Express i AKS bez javne dokumentacije | Vlasnik; `docs/09-faza-3.md` |
| 2026-12-05 | **FAZA 2 završena** (v0.2.2: provera na Windows 10 32-bit, svih 11 koraka); FAZA 3 čeka odobrenje | Vlasnik |
| 2026-12-05 | numpy se isključuje iz paketa (nije potreban; numpy 2.x traži SSE4.2 i rušio je v0.2.0 na starijem procesoru); dijagnostika proverava da ga nema | Prijava vlasnika; `docs/08-faza-2.md` (ispravka 0.2.1) |
| 2026-12-05 | Pre izdanja v0.2.0 dodati: vraćanje obrisanih pošiljaka (bez trajnog brisanja), PDF fakture i isplate za štampu, pamćenje redosleda kolona | Vlasnik; `docs/08-faza-2.md` (2e) |
