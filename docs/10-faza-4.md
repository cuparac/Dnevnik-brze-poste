# FAZA 4 — Završetak (plan, 2026-12-06)

Vlasnik je odobrio početak FAZE 4 (2026-12-06) i tražio da se doda **Windows ARM64** verzija.
Cilj faze (`docs/03-plan-razvoja.md`): završno testiranje na svim platformama, portable programi, korisničko
uputstvo, priprema za GitHub (pravilo 12) i verzija 1.0.

## Platforme na kraju projekta

| Platforma | Program | Provera |
|---|---|---|
| Windows 10 32-bit (primarna) | `windows-x86.exe` | GitHub (32-bitni proces) + vlasnik na Windows 10 32-bit |
| Windows 10/11 64-bit | `windows-x64.exe` | GitHub |
| **Windows na ARM procesoru (novo)** | `windows-arm64.exe` | GitHub (`windows-11-arm`, pravi ARM64 Windows) + vlasnik, ako ima ARM Windows |
| macOS Apple Silicon / Intel | `macos-arm64.zip` / `macos-x64.zip` | GitHub |

Napomena: Windows 11 na ARM procesoru pokreće i x86/x64 programe kroz emulaciju, ali ARM64 program radi direktno
(brže, manje memorije).

## 4a — Windows ARM64 (urađeno; GitHub build v0.4.0 prošao)

- Provereno na PyPI: sve biblioteke programa imaju gotove pakete za Windows ARM64 i Python 3.15 — wxPython 4.3.2,
  SQLAlchemy 2.1.10, Pillow 13.0.0, numpy 2.5.5 (zavisnost wxPython-a pri instalaciji; u program ne ulazi),
  charset-normalizer 3.5.3, PyInstaller 6.22.3; ostale su čist Python. Nije potrebna nova zavisnost.
- `packaging/build_windows_arm64.bat`: ista skripta kao za x86/x64 (testovi pa PyInstaller); proverava da je Python
  3.15 baš ARM64 (`sysconfig.get_platform() == 'win-arm64'`). Rezultat: `build\dist-win-arm64\DnevnikBrzePoste.exe`.
- GitHub build: novi posao `windows (arm64)` na GitHub-ovom ARM64 Windows računaru (`windows-11-arm`) — testovi,
  build, dijagnostika zapakovanog programa; u izdanju fajl `DnevnikBrzePoste-<verzija>-windows-arm64.exe`.
- Dijagnostika: red „Zapakovano“ navodi za koju platformu je program napravljen (npr. `win-arm64`); na ARM64 se ne
  ispisuju SSE/AVX (x86 instrukcije), nego „ARM64 procesor“.
- Testovi (+2, ukupno 178): ispis procesora na ARM64; ARM64 skripta (Windows kraj reda, provera Python-a, putanje)
  i ARM64 posao u GitHub build-u.
- **Provereno na GitHub-u (izdanje v0.4.0, run 47585743415):** ARM64 posao na pravom ARM64 Windows-u — 201 test
  prošao, 1 preskočen (samo za macOS); dijagnostika zapakovanog programa sve provere prošle, 270 MB, `win-arm64`,
  „ARM64 procesor“. U izdanju je `DnevnikBrzePoste-0.4.0-windows-arm64.exe` (34 MB). Na ARM Windows-u kod
  vlasnika nije provereno (ako ga nema, ostaje GitHub provera).

## 4b (deo) — Meni Pomoć: „O programu“ i ažuriranja (urađeno lokalno, 2026-12-06)

- **Meni Pomoć** (poslednji u traci menija): „Proveri ažuriranja…“ i „O programu…“. Stavka „Korisničko uputstvo“
  se dodaje kad uputstvo bude gotovo (pravilo 6 — bez praznih kontrola).
- **„O programu“** (`ui/about.py`): ikona programa (96 px, iz `resources/icon.png`), naziv, verzija, platforma
  (npr. „Windows 32-bit (x86)“, „Windows ARM64“, „macOS Apple Silicon“) i da li je zapakovan program, **„Autor:
  Milan Janković“**, **„© 2026 Milan Janković. Sva prava zadržana.“** (od 2027. godine raspon, npr. 2026–2027),
  putanja baze i foldera automatskih kopija (može se označiti i kopirati).
- **Provera ažuriranja** (`services/updates.py`, `ui/updates.py`), samo na klik:
  - pita javni GitHub API izdanja ovog projekta; šalje se samo `User-Agent: DnevnikBrzePoste/<verzija>`; uzimaju
    se objavljena izdanja (i razvojna v0), bez nacrta i bez oznaka koje nisu verzija;
  - poruke na srpskom kad nema mreže ili GitHub ograniči broj provera (60 na sat po mreži, bez ključa);
  - ako nema novije: „Imate najnoviju verziju programa“; ako ima: prozor sa verzijom, datumom i opisom izmena;
  - fajl za platformu se bira po nazivu `DnevnikBrzePoste-<verzija>-<platforma>.exe/.zip` (ne fajl dijagnostike);
    prihvataju se samo adrese `https://github.com/cuparac/Dnevnik-brze-poste/releases/download/…`.
- **Preuzmi i pokreni** (samo zapakovan Windows program; macOS i izvorni kod dobijaju „Otvori stranicu izdanja“):
  - preuzimanje uz prozor napretka koji se može prekinuti, u `.part` fajl; provera veličine i **SHA-256** otiska
    koji objavljuje GitHub; tek posle uspešne provere fajl dobija pravo ime, inače se briše;
  - čuva se pored postojećeg programa, a ako tu nema prava upisa — u folder Preuzimanja;
  - posle potvrde: uobičajeno zatvaranje (automatska kopija, zatvaranje baze), pa tek onda pokretanje novog
    `.exe` — dve verzije nikad ne rade nad bazom istovremeno; ako korisnik odustane od zatvaranja, nova verzija se
    ne pokreće; nova verzija sama nadograđuje bazu (migracije);
  - novi `.exe` se pokreće sa `PYINSTALLER_RESET_ENVIRONMENT=1` (ne nasleđuje raspakovane fajlove starog programa).
- **HTTPS na macOS-u:** zapakovan program na drugom Mac-u nema sertifikate Python-a sa python.org, pa se učitavaju
  sistemski korenski sertifikati macOS-a (ugrađeni alat `security`), bez nove biblioteke. Windows koristi svoje
  sistemske sertifikate. Novi korak dijagnostike „HTTPS sertifikati (provera ažuriranja)“ (bez mreže).
- **Provereno:** stvarna provera prema GitHub-u (izdanja v0.0.1–v0.3.1 pročitana, izabran tačan `.exe`/zip za svaku
  platformu; za ARM64 još nema fajla — biće u v0.4.0); stvarno preuzimanje malog fajla iz izdanja v0.3.1 sa proverom
  SHA-256 i odbijanje pogrešnog otiska; veza samo sa sistemskim sertifikatima macOS-a (API i preuzimanje);
  lokalni macOS build — dijagnostika prošla i sa uklonjenim Python sertifikatima (151 sistemski sertifikat);
  izgled oba prozora (snimak ekrana).
- **Testovi:** +24 (ukupno 202): servis (verzije, platforme, filtriranje izdanja, poruke grešaka, preuzimanje,
  SHA-256, veličina, prekid, tuđa adresa, folder, pokretanje, sertifikati), dijagnostika, meni Pomoć, „O programu“
  (autor, prava, ikona, putanje), tok provere, stranica izdanja, preuzimanje → zatvaranje → pokretanje (tek posle
  zatvaranja baze, uz automatsku kopiju) i odustajanje od zatvaranja.
- **Nije moguće proveriti dok ne postoji novija objavljena verzija:** stvarno „Preuzmi i pokreni“ na Windows-u.
  v0.4.0 je prva verzija sa ovom mogućnošću; proverava se kad se objavi sledeća (npr. 0.4.1): v0.4.0 tada treba da
  ponudi novu verziju, preuzme je i pokrene.

## Ispravka 0.4.1 — sertifikati za proveru ažuriranja (2026-12-06)

- **Provera vlasnika na v0.4.0 (Windows 10 32-bit, virtuelna mašina):** „Proveri ažuriranja“ je javio „Nema veze sa
  GitHub-om… CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate“.
- **Uzrok:** GitHub-ov sertifikat vodi do korenskog „USERTrust ECC Certification Authority“, a preuzimanje fajlova do
  „ISRG Root X1“. Windows 10 ne drži sve korenske sertifikate unapred — preuzima ih tek kad zatreba Windows-ovom
  povezivanju (npr. Edge). Python čita samo sertifikate koji su već na računaru, pa na novoj mašini veza ne prolazi.
  Na GitHub-ovim računarima za build ima svih 410 sertifikata, zato tamo nije primećeno. Poruka „proverite internet
  vezu“ je bila pogrešna.
- **Ispravka (odluka vlasnika — mogućnost 1):** uz program se isporučuje lista korenskih sertifikata (paket
  `certifi` 2026.11.20, Mozilla lista, bez prevedenog koda — radi i na Windows 32-bit i ARM64). Program veruje
  sertifikatima sistema **i** ovoj listi; provera sertifikata i imena servera ostaje uključena. Lista se osvežava sa
  svakom novom verzijom programa. Zamenjuje i macOS rešenje preko alata `security` iz 0.4.0.
- Kada sertifikat ne prođe, poruka sada kaže da veza postoji ali sertifikat nije mogao da se proveri (moguć pogrešan
  datum ili program koji nadzire mrežu) i daje adresu stranice izdanja.
- Dijagnostika: korak „HTTPS sertifikati“ proverava i da je lista `certifi` u programu.
- **Provereno:** veza sa GitHub API-jem i preuzimanje fajla samo sa listom `certifi` (bez ijednog sistemskog
  sertifikata, kao na toj virtuelnoj mašini); lokalni macOS build — lista je u programu, dijagnostika prošla bez
  sistemskih sertifikata; `pytest` 203 passed (testovi: lista sadrži korene za GitHub i preuzimanje, poruka za grešku
  sertifikata, dijagnostika bez liste).
- **Objavljeno u v0.4.1; vlasnik potvrdio da provera ažuriranja na Windows 10 32-bit radi.** Dijagnostika na
  GitHub-u: 428 sertifikata (sistem + certifi) na Windows-u, sve provere prošle na 5 platformi.
- Napomena za probu ažuriranja: v0.4.0 na toj mašini i dalje nema listu. Ako se pre toga u Edge-u otvori
  github.com, Windows preuzme koren i v0.4.0 može da proba „Preuzmi i pokreni“ prelaskom na 0.4.1.

## 4b (kraj) — Korisničko uputstvo (urađeno lokalno, verzija 0.4.2, 2026-12-06)

- `src/dnevnik/resources/uputstvo/index.html` — jedan HTML dokument na srpskom (latinica), sa sadržajem sa
  linkovima i 19 poglavlja: instalacija i prvo pokretanje (koji fajl za koji računar, upozorenje SmartScreen-a,
  gde su podaci), glavni prozor, firme, kurirske službe, unos pošiljke, primaoci, statusi i istorija, praćenje i
  provera statusa kod kurira, pretraga/filteri/pregledi, rad sa tabelom, fakture i isplate otkupa, statistika,
  izveštaji, uvoz iz Excel-a, brisanje i vraćanje, rezervne kopije, ažuriranja, prečice, česta pitanja. Radi bez
  interneta, može se odštampati; na dnu autor i „Sva prava zadržana“.
- 6 slika (`uputstvo/slike/`): ikona i snimci glavnog prozora, nove pošiljke, provere statusa, statistike i
  rezervnih kopija — sa **izmišljenim test podacima**, bez ličnih podataka. Snimci su sa macOS-a u svetlom
  izgledu; prave se skriptom `packaging/snimci_uputstva.py` (privremena baza, `screencapture`, smanjenje na običnu
  rezoluciju — ukupno 0,8 MB).
- Meni **Pomoć → Korisničko uputstvo** (taster **F1**) otvara uputstvo u podrazumevanom pregledaču; ako ga nema ili
  pregledač ne može da se otvori, poruka sa putanjom.
- Sadržaj je pisan iz koda (pravilo 5): navedene su samo postojeće mogućnosti. Ispravljena su tri mesta pre provere
  (Ctrl+A u tabeli nije potvrđen — izbačen; raspakivanje pri pokretanju važi za Windows; pun spisak izvora u
  istoriji).
- Dijagnostika: novi korak „Korisničko uputstvo“ (uputstvo i sve slike su u zapakovanom programu).
- **Testovi** (+6, ukupno 209): stavke menija Pomoć; otvaranje uputstva; **svaka putanja „Meni → Stavka“ iz
  uputstva postoji u meniju programa** (24+ putanje); sve slike postoje, unutrašnji linkovi vode na postojeća
  poglavlja, autor i prava navedeni; uputstvo ide u paket; korak dijagnostike.
- **Provereno:** prikaz u pregledaču; lokalni macOS build — uputstvo i slike u paketu, dijagnostika prošla.
  Na Windows-u se proverava posle GitHub build-a (dijagnostika) i kod vlasnika (F1 otvara uputstvo).

## Dopuna vlasnika (2026-12-06): svetli i tamni izgled (verzija 0.4.2, urađeno lokalno)

- **Datoteka → Izgled:** Sistemski (kao operativni sistem) / Svetli / Tamni; izbor se čuva u bazi (podešavanje
  `izgled`). Dok korisnik ne izabere: Windows svetao (kao ranije — tamni je tamo probni i uključuje se samo
  izborom), macOS prati sistem (kao ranije).
- **Windows:** wxPython 4.3 (wxWidgets 3.3) ima probnu podršku za tamni izgled (`MSWEnableDarkMode`, nezvanične
  Windows funkcije; radi na novijim Windows 10/11 — vlasnikov Windows 10 je 22H2, build 19045). Uključuje se samo
  pre otvaranja prvog prozora, pa promena važi od sledećeg pokretanja (program javlja). Sistemski prati
  podešavanje „aplikacije: tamno/svetlo“ u Windows-u. Sistemski prozori (izbor fajla, poruke) prate sam Windows.
- **macOS:** izgled se menja odmah (`SetAppearance`); osveži se i pozadina glavnog prozora.
- **Boje koje program sam zadaje** prilagođene tamnom izgledu (`ui/appearance.py`): zbirne vrednosti u statistici,
  polje sa neispravnim datumom, tekst neuspele rezervne kopije, obojeni redovi u pregledu uvoza (i boja teksta).
  Plava traka na vrhu ostaje ista u oba izgleda.
- **Dijagnostika na Windows-u** otvara glavni prozor (50.000 zapisa) u tamnom izgledu i navodi „tamni izgled:
  uključen / nije podržan“ — tako GitHub build proverava tamni izgled na x86, x64 i ARM64; svetli proveravaju
  automatski testovi. Ovaj red, sertifikati, uputstvo i svaka greška dijagnostike sada se vide i u obaveštenjima
  GitHub build-a (fajlovi dijagnostike više nisu u izdanju).
- **Testovi** (+5, ukupno 214): meni sa tri izbora; čuvanje i vraćanje izbora; primena na Windows-u (svetli ne
  uključuje ništa, tamni/sistemski uključuju odgovarajući režim, promena traži ponovno pokretanje) i na macOS-u
  (odmah; „ne može sada“ → ponovno pokretanje; neuspeh); boje u tamnom i svetlom izgledu.
- **Provereno na Mac-u:** tamni izgled pri pokretanju i promena na svetli odmah (snimci glavnog prozora i
  statistike); lokalni build i dijagnostika prošli. **Na Windows-u:** GitHub build (dijagnostika u tamnom
  izgledu) i vlasnik — kako tamni izgled zaista izgleda vidi se tek tamo.
- Uputstvo: novo poglavlje „Svetli i tamni izgled“.

## Dopuna vlasnika (2026-12-06): čišće izdanje i instalacije za v1

- **Izdanje bez nepotrebnih fajlova (urađeno lokalno, važi od sledećeg izdanja):** u izdanje na GitHub-u idu samo
  programi `DnevnikBrzePoste-<verzija>-<platforma>.exe/.zip`. Fajlovi `dijagnostika-*.txt` i
  `pokreni-dijagnostiku.bat` se više ne objavljuju: rezultati dijagnostike ostaju u GitHub Actions build-u (artefakti
  i obaveštenja), a opis izdanja ima link na `pokreni-dijagnostiku.bat` u repozitorijumu (za prijavu problema).
  Provera ažuriranja se ne menja (bira samo fajlove programa). Test: izdanje objavljuje samo programe.
- **Instalacije za Windows od verzije 1.0** — vidi 4e.

## Predlog ostalih delova

**4b — Meni Pomoć: O programu, ažuriranja, korisničko uputstvo** (dopuna vlasnika 2026-12-06; sve urađeno — odeljci iznad).
- **„O programu“** (obavezno po zahtevu vlasnika): sličica ikone programa, naziv, verzija i platforma, **autor
  Milan Janković**, **„© 2026 Milan Janković. Sva prava zadržana.“**, gde je baza i gde su automatske kopije.
- **Ažuriranja** (zahtev vlasnika): „Proveri ažuriranja…“ — samo na klik korisnika (bez provere u pozadini).
  Program pita zvanični, javni GitHub API za izdanja ovog projekta (`api.github.com/repos/cuparac/Dnevnik-brze-poste/releases`,
  bez naloga i ključa; šalje se samo naziv i verzija programa, bez ličnih podataka). Ako postoji novija verzija:
  prikaz verzije i opisa izmena; na Windows-u „Preuzmi i pokreni“ — preuzima `.exe` za istu platformu (x86, x64
  ili ARM64), proverava veličinu i SHA-256 otisak koji objavljuje GitHub, čuva ga pored postojećeg programa (ili u
  folder Preuzimanja), pa posle potvrde zatvara staru verziju (uz automatsku rezervnu kopiju) i pokreće novu.
  Baza ostaje ista i nova verzija je sama nadograđuje. Stari `.exe` ostaje (može se obrisati). Na macOS-u se otvara
  stranica izdanja (zip se raspakuje ručno).
- **Korisničko uputstvo** na srpskom (latinica): instalacija i pokretanje, firme i kuriri, unos pošiljke, statusi,
  provera statusa kod kurira, finansije, statistika, izveštaji, uvoz, rezervne kopije, ažuriranja, česta pitanja;
  u meniju Pomoć „Korisničko uputstvo“ (isporučuje se uz program). Stavka se dodaje tek kad je uputstvo gotovo.

**Ispravke posle provere v0.4.2 kod vlasnika (2026-12-06, verzija 0.4.3, lokalno):**
- Vlasnik potvrdio na Windows-u: prelaz 0.4.1 → 0.4.2 preko „Preuzmi i pokreni“, F1 otvara uputstvo u pregledaču,
  tamni izgled radi.
- *Prozor napretka* (prijava: veličina nije bila kako treba): sistemski `wx.ProgressDialog` zamenjen sopstvenim
  prozorom stalne širine (naziv fajla, traka, „x MB od y MB (z %)“, dugme „Prekini“); ostali prozori su
  onemogućeni dok traje preuzimanje.
- *Stara verzija se briše* (zahtev vlasnika): stara verzija posle zatvaranja pokreće novu sa
  `--obrisi-staru <stari .exe>`; nova u pozadini briše stari fajl čim se stara potpuno zatvori (Windows ne
  dozvoljava brisanje programa koji radi — pokušava se do 60 s). Briše se samo `.exe` iz istog foldera i nikad
  program koji radi. Ako je nova preuzeta u folder Preuzimanja (bez prava upisa pored starog), stari ostaje i
  korisnik je obavešten. Nova verzija zadržava svoj naziv fajla (sa brojem verzije).
- *Važi tek od sledećeg prelaza:* ažuriranje izvodi stara verzija, pa prelaz 0.4.2 → 0.4.3 još ima stari prozor i
  ne briše 0.4.2; nov prozor i brisanje se stvarno proveravaju na prelazu 0.4.3 → sledeća verzija.
- Testovi: +8 (ukupno 221) — prozor napretka (stalna veličina, procenat, prekid), prosleđivanje stare verzije,
  brisanje uz čekanje da se stara zatvori, odbijanje nebezbednih putanja, odustajanje posle isteka pokušaja,
  stara ostaje kad je nova u drugom folderu, argument pri pokretanju.

**Kućice za označavanje pošiljaka (vlasnik odobrio predlog 2026-12-06; 0.4.3, lokalno):**
- Novi meni **Prikaz → Kućice za označavanje** (stavka sa kvačicom, podrazumevano isključeno, izbor se pamti u
  podešavanju `kucice_za_oznacavanje`).
- Kolona „Sve“ sa kućicama, uvek prva (ispred „Rb.“, i posle prevlačenja drugih kolona i „Podrazumevanog
  redosleda“). U spisku kolona je na kraju, pa se indeksi i sačuvani redosled/sakrivene kolone ne menjaju; ne
  ulazi u sačuvani redosled, sakrivene kolone ni izvoz.
- Kućica prikazuje da li je red označen (bez posebnog stanja) — štikliranje *je* označavanje, pa sve postojeće
  radnje rade isto. Klik na kućicu menja samo taj red (ostali ostaju), razmak menja red sa kursorom, klik na naslov
  „Sve“ označava sve u prikazu ili poništava sve. Bez uključenih kućica razmak radi kao ranije.
- Provereno: pravi događaj klika na ćeliju u tabeli (macOS, snimak ekrana), 5 testova (ukupno 226): meni,
  podrazumevano, pamćenje, klik bez gubitka drugih oznaka, razmak, „Sve“/poništi, radnja nad štikliranim, kolona
  uvek prva i van sačuvanih podešavanja. Dva postojeća testa prevlačenja prilagođena (mesto 0 je kolona sa
  kućicama, skrivena). Na Windows-u se proverava posle objave.

**Ispravka posle provere v0.4.3 kod vlasnika (2026-12-06, lokalno, sledeća verzija):** uz uključene kućice i bar
dve štiklirane pošiljke običan klik na red (van kućice) više ne poništava oznake — pomera se samo kursor; klik na
„Preuzeto“ menja status tog reda i čuva oznake; uz Ctrl/Shift, sa jednom ili nijednom oznakom ili bez kućica —
kao ranije. Strelice i dalje biraju jedan red (ponašanje tabele, nije menjano). Provereno pravim događajem klika
u tabeli (tom proverom nađena i ispravljena greška: `GridEvent` nema `CmdDown`; lažni događaj u testovima sada
to oponaša). Testovi: +2 (ukupno 232).

**Potvrda vlasnika 2026-12-06 (v0.4.4 na Windows-u): sve radi** — prelaz 0.4.3 → 0.4.4 (prozor preuzimanja stalne
veličine, stara verzija obrisana), kućice, prikaz po stranama, klik i strelice čuvaju oznake, pamćenje prozora.

**Još dve ispravke (zahtev vlasnika 2026-12-06, lokalno, 0.4.4):**
- *Strelice ne poništavaju oznake:* uz kućice i 2+ oznake strelice, PgUp/PgDn i Home/End pomeraju samo kursor
  (vidljive kolone redom kao u tabeli, kolona sa kućicama se preskače); uz Shift/Ctrl, sa jednom oznakom ili bez
  kućica — ponašanje tabele kao ranije.
- *Pamćenje prozora:* pri zatvaranju se u bazu (podešavanje `prozor`: „x,y,širina,visina,uvećan“) upisuju obična
  veličina i položaj i da li je prozor bio uvećan; pri pokretanju se vraćaju (prozor koji bi bio van ekrana, npr.
  isključen drugi monitor, otvara se na sredini glavnog ekrana; veličina se smanjuje na radnu površinu).
  Podešavanje je u bazi, pa važi i posle ažuriranja. Prvi put posle prelaza na 0.4.4 važi podrazumevana veličina
  (stara verzija ne čuva zapis).
- Provereno: pravi događaj tastera kroz prozor tabele (oznake ostaju), pravo uvećanje → zatvaranje → ponovno
  otvaranje (uvećan; vraćanje iz uvećanja na sačuvanu običnu veličinu). Testovi: +6 (ukupno 238).

**Prikaz po stranama (zahtev vlasnika 2026-12-06: strane kao opcija; 0.4.3, lokalno):**
- **Prikaz → Prikaz po stranama** (stavka sa kvačicom, podrazumevano isključeno; podešavanje `prikaz_po_stranama`).
  Isključeno: kao ranije, sve pošiljke u jednoj tabeli (virtuelna tabela, pomeranje).
- Uključeno: veličina strane = broj redova koji staje u tabelu bez vertikalnog pomeranja; računa se iz visine
  tabele i menja pri promeni veličine prozora (prva pošiljka sa strane ostaje na prikazanoj strani). Traka ispod
  tabele: „« Prva“, „‹ Prethodna“, „Strana X od Y · pošiljke a–b od N“, „Sledeća ›“, „Poslednja »“ (dugmad se
  onemogućavaju na prvoj/poslednjoj strani; znakovi « ‹ › » su i u starim Windows fontovima).
- Pošiljke se i dalje učitavaju jednim upitom (filteri, sortiranje); strana je deo te liste, pa nema dodatnih
  upita pri listanju. Rb. se nastavlja (tabela ima pomak). Oznake/kućice važe za prikazanu stranu, „Sve“ označava
  stranu, prelazak na drugu stranu poništava oznake. Posle unosa/izmene prikazuje se strana te pošiljke. Zbirovi,
  statistika i izvoz (PDF/Excel) — sve pošiljke prikaza (izvoz je ranije koristio redove tabele; sada celu listu).
- Provereno: pravi prozor na macOS-u (snimak: strana 2 od 8, bez vertikalnog pomeranja; povećanje prozora → 15
  po strani), 4 nova testa (ukupno 230): podrazumevano isključeno, dugmad/natpis/Rb./pamćenje, strana izmenjene
  pošiljke, oznake po strani, izvoz svih pošiljaka, veličina strane prema visini tabele.

**Pamćenje širine kolona (zahtev vlasnika 2026-12-06; urađeno lokalno, 0.4.5):**
- Posle prevlačenja ivice zaglavlja (`EVT_GRID_COL_SIZE`) širine se čuvaju u podešavanju `column_widths`
  („ključ:širina|…“, samo kolone različite od podrazumevanih, u pikselima ekrana kao i podrazumevane širine).
- Pri pokretanju se vraćaju *pre* skrivanja kolona (u wxWidgets-u postavljanje širine prikazuje skrivenu kolonu —
  provereno); skrivena kolona zadržava zapamćenu širinu i dobija je kad se ponovo prikaže.
- Desni klik na zaglavlje → „Podrazumevana širina kolona“ (i za skrivene kolone, koje ostaju skrivene).
- Nepoznati ključevi, neispravni zapisi i širine manje od 20 se preskaču.
- Provereno: pravo prevlačenje ivice mišem kroz tabelu (širina se menja i pamti, bez sortiranja i premeštanja),
  4 testa (ukupno 242). Ograničenje „širina kolona se ne pamti“ uklonjeno.

**Digitalni potpis Windows programa (pitanje vlasnika 2026-12-06). Odluka vlasnika 2026-12-06: za sada bez
sertifikata — ostaje u poznatim ograničenjima, proverava se kasnije.**
upozorenja pri preuzimanju i pokretanju („nije često preuzimano“, „Windows je zaštitio vaš računar“) daje Microsoft
SmartScreen jer program nije potpisan i nema „reputaciju“. Mogućnosti:
- *OV sertifikat za potpisivanje koda* (Sectigo, DigiCert, GlobalSign, Certum…; godišnja pretplata, provera
  identiteta; ključ na hardverskom tokenu ili u „cloud“ potpisivanju za GitHub build). Od 2024. ni OV ni skuplji EV
  ne uklanjaju upozorenje odmah — reputacija se gradi kako program preuzima više ljudi, ali potpis je preduslov.
- *Microsoft Store* (registracija za pojedince i firme je besplatna): MSIX paket potpisuje Microsoft, instalacija iz
  Store-a ne daje upozorenja, a Store sam ažurira program. Veća promena načina distribucije — uklapa se u 4e
  (instalacije za v1); proveriti Windows 10 32-bit i pravila naloga.
- *Azure Artifact Signing* (Microsoft, jeftino) — trenutno nije dostupno pojedincima van SAD/Kanade ni firmama iz
  Srbije.
- Sopstveni (self-signed) potpis ne pomaže.
Ako Windows Defender prijavljuje konkretan virus (npr. „Trojan…“), to je lažna dojava česta kod PyInstaller programa:
prijava Microsoft-u kao lažna dojava, a instalacija (4e) umesto jednog `.exe` obično smanjuje takve dojave.

**4c — Priprema za GitHub (pravilo 12).** Zahtev vlasnika 2026-12-06: README *obavezno* navodi podržane operativne
sisteme (urađeno odmah — tabela u README: sistem, procesor, fajl u izdanju, kako je provereno; najmanje verzije
macOS-a izmerene iz ugrađenih biblioteka: Intel 10.15 (Python), Apple Silicon 11.0 (wxPython/Python); starije od
macOS 15 nije stvarno provereno). U novom README tabela ostaje. Vlasnik 2026-12-06: u README se ne piše da je Windows 32-bit primarna platforma
(to ostaje interno pravilo razvoja u `AGENTS.md`, pravilo 15). Linux — **odluka vlasnika 2026-12-06: mogućnost za posle verzije 1.0** (ne pre 1.0; do tada README: „Linux
trenutno nije podržan“). Zapisano za kasnije:
- wxPython za Linux nema gotove pakete za 4.3 / Python 3.15 (extras.wxpython.org, provereno 2026-12-06: najnovije
  4.2.5, do cp314, samo x86_64, po distribucijama — npr. Ubuntu 24.04); ARM Linux bez gotovih paketa.
- Predlog: dodatna platforma sa wxPython 4.2.5 + Python 3.14 (posebno testiranje) ili gradnja wxPython-a iz izvornog
  koda u build-u (oko sat duže); paket AppImage; automatski testovi na GitHub-u (Ubuntu, virtuelni ekran);
  ažuriranje otvara stranicu izdanja kao na macOS-u; tamni izgled prati GTK temu.
- Kod već ima putanju baze (XDG) i DejaVu font za PDF na Linux-u; stvarna provera — samo automatski testovi ili
  virtuelna mašina.
- Dodavanje menja dogovorene platforme (pravila 14 i 15) — pre početka ponovo potvrda vlasnika. `README.md` — **zahtev vlasnika (2026-12-06): moderan i što bolji**:
ikona i naziv na vrhu, značke (poslednje izdanje, stanje GitHub build-a, platforme, licenca/prava), kratak opis u
jednoj rečenici, snimci ekrana programa (glavni prozor, unos pošiljke, statistika, „O programu“), sadržaj sa
linkovima, glavne mogućnosti po grupama, tabela za preuzimanje po platformi (koji fajl za koji računar, uključujući
Windows 32-bit i ARM64), prvo pokretanje (SmartScreen / macOS upozorenje), gde su podaci i rezervne kopije,
ažuriranja, česta pitanja, razvoj i build (sažeto, sa linkom na detalje), autor i „Sva prava zadržana“. Samo
mogućnosti koje stvarno postoje (pravilo 5); snimci sa test podacima, bez ličnih podataka. **Zahtev vlasnika (2026-12-06):
na GitHub-u sakriti fajlove koji nisu potrebni svima.** Repozitorijum je javan (tako rade i provera ažuriranja i
preuzimanje bez naloga), a GitHub ne može da sakrije pojedinačne fajlove javnog repozitorijuma — zato se interni
fajlovi **uklanjaju iz repozitorijuma i ostaju samo lokalno** (`git rm --cached` + `.gitignore`). Predlog (konačan
spisak potvrđuje vlasnik pre izmene):
- *ostaje javno:* `README.md`, `src/` (program i korisničko uputstvo), `tests/`, `packaging/` (build skripte i
  `pokreni-dijagnostiku.bat`, na koji vodi link iz izdanja), `.github/` (GitHub build), `requirements*.txt`,
  `pyproject.toml`, `.gitignore`, kratko uputstvo za razvoj i build (pravilo 12);
- *samo lokalno:* `AGENTS.md`, `PROJECT_STATUS.md`, `docs/00–10` (dnevnik odluka, faze, istraživanja, protokoli),
  `docs/rezultati/` (dijagnostike sa vlasnikovih virtuelnih mašina).
Ograničenje: fajlovi ostaju vidljivi u ranijim commit-ima (Git istorija). Potpuno brisanje iz istorije traži
prepisivanje istorije i force push, što je po `AGENTS.md` zabranjeno — samo uz posebnu odluku vlasnika. Privatan
repozitorijum nije rešenje: izdanja više ne bi mogla da se preuzmu bez naloga i provera ažuriranja ne bi radila.
Uz to: uputstvo za razvoj i build na svim platformama, pregled `.gitignore`, provera da u projektu i Git istoriji nema ličnih ni osetljivih podataka.
Prva provera (2026-12-06): u fajlovima u Git-u nema imena, telefona, adresa iz test pošiljaka vlasnika ni e-mail
adrese; baze, rezervne kopije i folder dijagnostike su u `.gitignore`.

**4d — Završno testiranje.** GitHub build na svih 5 platformi; vlasnik prolazi završnu listu provere (svi glavni
delovi programa) na Windows 10 32-bit; ARM64 ako vlasnik ima ARM Windows.

**4e — Verzija 1.0.** GitHub build sada pravi samo v0 izdanja (pre-release); za 1.0 se dozvoljava tag `v1.*` i
izdanje bez oznake „razvojna verzija“. **Zahtev vlasnika (2026-12-06): od v1 i instalacije za Windows** — pored
portable `.exe`, instalacioni program za x86, x64 i ARM64 (prečica u meniju Start i na radnoj površini, ikona,
uklanjanje kroz „Aplikacije“ u Windows-u; baza ostaje u `%APPDATA%\DnevnikBrzePoste` i ne briše se pri uklanjanju).
Predlog alata: Inno Setup (besplatan, podržava Windows 32-bit, x64 i ARM64; koristi se samo pri build-u, nije
zavisnost programa) — konačan izbor uz odobrenje vlasnika, provera instalacije na Windows 10 32-bit.
Ažuriranje iz programa za instaliranu verziju preuzima i pokreće instalaciju nove verzije. Tag i objavu radi vlasnik ili se rade uz njegovo izričito odobrenje.

**Poznata ograničenja (ostaju, osim ako vlasnik ne odluči drugačije):** programi nisu
digitalno potpisani (Windows SmartScreen i macOS upozoravaju pri preuzimanju i prvom pokretanju; odluka vlasnika
2026-12-06: za sada bez sertifikata, mogućnosti — Microsoft Store/MSIX, OV sertifikat — proveriti kasnije); status kod kurira se upisuje
ručno (bez API-ja, odluka vlasnika).
