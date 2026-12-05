# 08 — FAZA 2: Finansije i izveštaji

_Početak: 2026-12-05 (vlasnik: „možemo preći na sledeću fazu“, posle izdanja `v0.1.1`). Svi delovi urađeni 2026-12-05; za kraj faze nedostaju GitHub build, provera na Windows 10 32-bit i potvrda vlasnika (vidi izveštaj na kraju)._

Faza je podeljena na delove; svaki deo se završava testovima i lokalnim commit-om. Izveštaj o kraju faze
(build na GitHub-u, provera na Windows 10 32-bit, potvrda vlasnika) ide posle poslednjeg dela.

| Deo | Sadržaj | Stanje |
|---|---|---|
| 2a | Finansijska evidencija: fakture kurira za poštarinu, isplate otkupa, delimično fakturisanje i delimične isplate, statusi fakturisanja i isplate otkupa, istorija finansijskih izmena, filteri, pregledi, kolone, zbirovi | ✅ urađeno (lokalno) |
| 2b | Statistika (dashboard): ukupno, isporučeno, čeka preuzimanje, poštarina/nefakturisano, otkup/isplaćeno/neisplaćeno; po firmi, godini, mesecu, kurirskoj službi, statusu; klik otvara filtriranu listu | ✅ urađeno (lokalno) |
| 2c | PDF (izbor kolona, zaglavlje sa firmom, period, numeracija, statusi, zbirni finansijski pregled) i Excel (izvoz, šablon, uvoz sa pregledom, proverom grešaka i duplikata pre upisa; izvoz primalaca) | ✅ urađeno (lokalno) |
| 2d | Backup i restore: vraćanje baze iz kopije (provera fajla, kopija trenutne baze pre zamene), automatska kopija pri zatvaranju prema podešavanju, evidencija kopija | ✅ urađeno (lokalno) |

## 2a — Finansijska evidencija (urađeno)

### Kako se koristi
- **Faktura kurira (poštarina):** u glavnoj tabeli označiti pošiljke (iste firme i istog kurira) → dugme „Fakturiši…“
  (ili meni Finansije / desni klik). Upisuje se broj fakture, datum i napomena; za svaku pošiljku je ponuđen
  preostali nefakturisani iznos, koji se može smanjiti (delimično fakturisanje).
- **Isplata otkupa:** isto, dugme „Isplata otkupa…“; broj izvoda/naloga nije obavezan; manji iznos = delimična isplata.
- **Spiskovi:** Finansije → „Fakture…“ / „Isplate otkupa…“ (za izabranu firmu i godinu): izmena (dvoklik)
  i brisanje uz potvrdu. Posle brisanja pošiljke ponovo postaju nefakturisane / neisplaćene.
- **Istorija pošiljke** (dugme „Istorija“): kartice Statusi, Finansije (izmene poštarine, otkupa, platioca,
  dodavanje/izmena/brisanje na fakturi ili isplati) i Fakture i isplate.
- **Tabela:** kolone „Fakturisanje“ i „Isplata otkupa“; filteri „Fakturisanje“ i „Isplata otkupa“;
  pregledi „Nisu fakturisane“ i „Otkupi nisu isplaćeni“.
- **Statusna traka:** poštarina koju plaća pošiljalac i koliko je nefakturisano; otkup i koliko je neisplaćeno.

### Pravila
- Poštarina i otkup su odvojene kategorije; faktura pokriva samo poštarinu koju plaća pošiljalac, isplata samo otkup.
- Status se računa iz zbira stavki: nema stavki → „Nije fakturisano“ / „Nije isplaćen“; zbir manji od iznosa →
  „Delimično…“; zbir jednak iznosu → „Fakturisano“ / „Isplaćen“. Pošiljka gde poštarinu plaća primalac
  (ili bez iznosa) nema status fakturisanja; pošiljka bez otkupa nema status isplate.
- Zbir na fakturama / isplatama ne može biti veći od poštarine / otkupa pošiljke.
- Pošiljka na fakturi se ne može prebaciti na „plaća primalac“, a poštarina/otkup se ne mogu smanjiti ispod
  već fakturisanog/isplaćenog (prvo se pošiljka ukloni sa dokumenta). Povećanje iznosa vraća status na „Delimično…“.
- Pošiljka koja je na fakturi ili isplati ne može se obrisati.
- Broj fakture je jedinstven za istu firmu i kurira (bez obzira na velika/mala slova).
- Svaka promena statusa fakturisanja i isplate ide u istoriju statusa (izvor: Faktura, Isplata otkupa ili
  Izmena pošiljke); svaka finansijska izmena ide u `finance_change`. Istorija se samo dopisuje.

### Baza (migracija `0005`)
- Nove tabele: `invoice`, `invoice_item`, `cod_payout`, `cod_payout_item`, `finance_change`.
- `shipment.invoice_status`, `shipment.cod_status` (sa indeksima; računa ih servis, služe za brze filtere).
- Postojeće pošiljke dobijaju „Nije fakturisano“ (plaća pošiljalac, poštarina > 0) i „Nije isplaćen“ (otkup > 0).
- Nadogradnja kopije stvarne baze sa 50.000 zapisa (Windows test, 0003 → 0005): 0,11 s, integritet u redu,
  filter „Nefakturisane“ 0,13 s.

### Testovi
- `tests/test_finance.py` (7): početni statusi, puna i delimična faktura, validacija (firma, kurir, platilac,
  broj, iznos), izmena fakture, isplate otkupa, zaštita izmene i brisanja pošiljke, zbirovi i filteri.
- `tests/test_ui.py` (+2): faktura i isplata kroz glavni prozor, pregled „Nisu fakturisane“, brisanje fakture
  iz spiska, istorija pošiljke; validacija u prozoru fakture.
- Ukupno **122 testa, svi prolaze**; dijagnostika prošla (memorija na Mac-u 556 MB zbog dve nove kolone;
  na Windows 10 32-bit je u 0.1.0 bilo 177 MB).

### Nije urađeno u 2a (2b je ispod)
- Faktura se ne štampa i ne izvozi posebno (izveštaji su deo 2c).
- Nema provere statusa kod kurira (FAZA 3).

## 2b — Statistika (urađeno)

### Kako se koristi
- Dugme „Statistika“ ili meni Izveštaji → „Statistika…“. Otvara se za firmu i godinu izabranu u glavnom prozoru;
  obe se mogu promeniti u samom prozoru.
- **Zbirne vrednosti (9 polja):** ukupno pošiljaka, isporučeno, neisporučeno, čeka preuzimanje, poštarina koju
  plaća pošiljalac, nefakturisana poštarina, ukupan otkup, isplaćeni otkupi, neisplaćeni otkupi.
- **Prikaz po:** kurirskoj službi, firmi, godini, mesecu, statusu isporuke, preuzimanja, fakturisanja i isplate
  otkupa. Za svaki red: broj pošiljaka, isporučeno, neisporučeno, čeka preuzimanje, poštarina, nefakturisano,
  otkup, neisplaćeno; poslednji red je „Ukupno“. Prikaz po kurirskoj službi pokazuje i obaveze kurira
  (nefakturisana poštarina i neisplaćeni otkup po kuriru).
- **Klik na zbirnu vrednost ili dvoklik na red** zatvara statistiku i u glavnoj tabeli prikazuje baš te pošiljke
  (postavlja filtere firme, godine, kurira, perioda za mesec i statusa; ostali filteri se poništavaju).

### Napomene
- „Isplaćeni otkupi“ kao iznos uključuje i delimične isplate; klik na to polje prikazuje pošiljke čiji je otkup
  isplaćen u celosti (delimično isplaćeni su u „Neisplaćeni otkupi“).
- Redovi „Ne odnosi se“ (fakturisanje) i „Bez otkupa“ nemaju odgovarajući filter u glavnoj tabeli, pa se ne otvaraju.
- Brojevi u statistici i u statusnoj traci glavnog prozora se računaju istim pravilima (proverava test).
- Brzina na kopiji stvarne baze sa 50.000 zapisa (Mac): zbirne vrednosti 0,01 s, svaka raspodela do 0,03 s.

### Testovi
- `tests/test_stats.py` (3): zbirne vrednosti i poređenje sa statusnom trakom, svaka raspodela, filteri
  (svaki red otvara tačno onoliko pošiljaka koliko piše u redu), prazna baza.
- `tests/test_ui.py` (+1): prozor statistike, promena prikaza, otvaranje reda i zbirne vrednosti u glavnoj tabeli.
- Ukupno **126 testova, svi prolaze**.

## 2c — PDF, Excel, uvoz i ikona programa (urađeno)

### PDF i Excel izveštaj
- Pre izvoza se bira koje kolone ulaze u izveštaj (ponuđene su kolone vidljive u tabeli; dugmad „Sve“ i „Nijedna“).
  Na raspolaganju su sve kolone tabele, uključujući statuse preuzimanja, isporuke, fakturisanja i isplate otkupa.
- PDF: A4 položeno, zaglavlje (naslov, firma, period, vreme izrade), podnožje sa firmom i brojem strane, kolone se
  srazmerno uklapaju u širinu strane (sa mnogo kolona manja slova), nazivi kolona se prelamaju.
- Na kraju PDF-a i Excel-a je **zbirni finansijski pregled**: broj pošiljaka; poštarina koju plaća pošiljalac,
  od toga fakturisano i nefakturisano; poštarina koju plaća primalac (kada je poznata); ukupan otkup, od toga
  isplaćeno i neisplaćeno. Poštarina i otkup se ne sabiraju.
- Excel: datumi su Excel datumi, iznosi su brojevi sa formatom (mogu se sabirati); zaglavlje tabele je zaključano.
- Godišnja evidencija: filter „Godina“ + izvoz.

### Izvoz primalaca
- Izveštaji → „Izvoz primalaca u Excel…“: svi primaoci sa svim podacima, brojem pošiljaka i datumom poslednje pošiljke.

### Uvoz pošiljaka iz Excel-a
- Datoteka → „Uvoz pošiljaka iz Excel-a…“ → „Izaberi fajl…“. Program prvo prikazuje **pregled svakog reda**:
  Novo (zeleno), Izmena (plavo), Duplikat (žuto), Greška (crveno, sa razlogom). **Ništa se ne upisuje** dok se
  ne klikne „Uvezi“ i potvrdi broj novih i izmenjenih pošiljaka.
- **Prepoznavanje kolona** po nazivu (bez obzira na redosled, velika/mala slova i kvačice), u prvih 30 redova; radi i sa
  fajlom iz Excel izvoza programa. Obavezne kolone: Datum slanja, Kurir, Primalac. Firma se uzima iz kolone „Firma“
  ili iz firme izabrane u prozoru uvoza. Kolone koje program ne poznaje se navode i ne uvoze.
- **Provera podataka:** ista pravila kao forma (datum, iznosi, poštarina obavezna kada plaća pošiljalac, broj
  pošiljke prema pravilima kurira, arhivirana firma), plus postojanje firme i kurira, vrednosti za platioca i isporuku.
- **Duplikati:** isti kurir i broj pošiljke kao postojeća pošiljka ili raniji red u fajlu; bez broja pošiljke — ista
  firma, kurir, datum, primalac, poštarina i otkup. Duplikati se preskaču.
- **Ažuriranje uz kontrolu:** samo ako se uključi „Izmeni postojeće pošiljke (isti kurir i broj pošiljke)“; menjaju se
  samo kolone koje postoje u fajlu; promene statusa se upisuju u istoriju sa izvorom „Uvoz iz Excel-a“; finansijska
  pravila važe (npr. poštarina ne može ispod fakturisanog).
- **Sve ili ništa:** svi redovi se upisuju u jednoj transakciji; ako bilo koji red ne prođe, ništa se ne upisuje.
- **Šablon:** Izveštaji → „Šablon za uvoz pošiljaka…“: list „Pošiljke“ sa nazivima kolona (bez primera podataka) i list
  „Uputstvo“ sa opisom kolona i spiskom firmi i kurirskih službi iz programa.
- Iznosi iz Excel ćelija sa brojem se pretvaraju u Decimal preko teksta (nikad kao float).

### Ikona programa
- Iz slike vlasnika (`packaging/icons/izvor-ikone.png`) napravljene su ikone: Windows `.ico` (16–256 px, za `.exe`),
  macOS `.icns` (za `.app`) i ikona prozora (`src/dnevnik/resources/icon.ico`). Bela pozadina oko zaobljenog
  kvadrata je providna. Ikone se ponovo prave skriptom `packaging/make_icons.py` (Pillow, koji već dolazi sa
  ReportLab-om — nije nova zavisnost).
- Lokalni macOS build: `.app` ima ikonu, dijagnostika iz zapakovane aplikacije prošla. Windows `.exe` sa ikonom
  pravi GitHub build (nije još pokrenut).

### Testovi
- `tests/test_import.py` (7): pregled i uvoz (prepoznavanje zaglavlja, greške, duplikati u fajlu, firma iz prozora),
  izmena postojećih samo kada je izabrano, duplikat bez broja, sve-ili-ništa, pogrešni fajlovi, ponovni uvoz
  fajla iz izvoza programa, šablon.
- `tests/test_exports_backup.py` (+3): izabrane kolone u Excel-u, PDF sa svim kolonama, izvoz primalaca; Excel izvoz
  proverava statuse i zbirni pregled.
- `tests/test_ui.py` (+3): izbor kolona i izveštaj, prozor uvoza (pregled, uvoz, posle uvoza duplikati), ikona.
- Ukupno **139 testova, svi prolaze**. Pregledani su prva strana PDF-a i prozor uvoza (i u tamnom režimu).

## 2d — Rezervne kopije i vraćanje baze (urađeno)

### Kako se koristi
- Dugme „Rezervna kopija“ ili Datoteka → „Rezervne kopije i vraćanje baze…“.
- **Napravi kopiju sada…** — izbor foldera; kopija se pravi i dok program radi (SQLite backup API) i proverava
  (`PRAGMA integrity_check`).
- **Vrati bazu iz kopije…** — izbor `.sqlite3` fajla. Program proverava fajl (postoji, nije oštećen, jeste baza ovog
  programa, nije iz novije verzije programa), traži potvrdu, **pravi kopiju trenutne baze** (folder automatskih
  kopija, oznaka „Kopija pre vraćanja“), pa zamenjuje sadržaj baze i otvara je. Kopija iz starije verzije programa
  se odmah nadograđuje. Ako zamena ne uspe, vraća se stanje od pre pokušaja. Glavni prozor odmah radi sa vraćenim podacima.
- **Automatska kopija** pri svakom zatvaranju programa (bez servisa u pozadini). Podešava se u istom prozoru:
  uključeno/isključeno, folder, koliko poslednjih automatskih kopija se čuva (starije se brišu; brišu se samo
  fajlovi `dnevnik_auto_*.sqlite3`, ništa drugo u folderu). Ako automatska kopija ne uspe, program pita da li da se
  zatvori bez kopije.
- **Evidencija:** svaka kopija, neuspela kopija (sa razlogom), kopija pre vraćanja i vraćanje, sa vremenom, putanjom i
  veličinom. Posle vraćanja u vraćenu bazu se upisuju i kopija pre vraćanja i samo vraćanje.

### Podrazumevano
- Automatska kopija je **uključena**, folder `rezervne-kopije` pored baze (`%APPDATA%\DnevnikBrzePoste\rezervne-kopije`),
  čuva se poslednjih 7. Prozor savetuje folder na drugom disku ili USB-u (kopija na istom disku ne štiti od kvara diska).
- Dijagnostika isključuje automatsku kopiju u svojoj test bazi.

### Baza
- Migracija `0006`: tabela `backup_record` (vreme, vrsta, putanja, veličina, uspeh, poruka).

### Provera
- Vraćanje stvarne kopije sa Windows 10 32-bit testa (50.000 zapisa, šema `0003`) u privremenu bazu: 0,13 s,
  nadograđena na `0006`, svi zapisi prisutni, original kopije netaknut.
- `tests/test_backup_restore.py` (6): evidencija i neuspela kopija, vraćanje sa sigurnosnom kopijom, odbijanje
  pogrešnih fajlova (nepostojeći, nije SQLite, druga baza, trenutna baza), kopija iz novije verzije, nadogradnja
  kopije iz starije verzije, podešavanja i brisanje starih automatskih kopija.
- `tests/test_ui.py` (+1): prozor kopija — kopija, odbijanje lošeg fajla, vraćanje (glavni prozor prikazuje vraćene
  podatke), podešavanja, automatska kopija pri zatvaranju.
- Ukupno **146 testova, svi prolaze**; dijagnostika prošla.

## 2e — Dopune pre izdanja (urađeno, po zahtevu vlasnika)

### Vraćanje obrisanih pošiljaka
- Pošiljke → „Obrisane pošiljke…“: spisak obrisanih pošiljaka izabrane firme (ili svih firmi) sa vremenom brisanja,
  najnovije prve. Označiti jednu ili više (Ctrl/Shift) → „Vrati označene“ (ili dvoklik) → potvrda.
- Vraćena pošiljka je ponovo u glavnoj tabeli, sa svim podacima kakvi su bili.
- Brisanje i vraćanje se upisuju u istoriju pošiljke (vrsta „Brisanje“: Aktivna → Obrisana i obrnuto).
- Pošiljke obrisane u verzijama pre 0.2.0 su takođe na spisku; vreme brisanja za njih nije zapisano („—“).
- Trajno brisanje iz baze ne postoji (namerno — zaštita od greške).

### Faktura i isplata otkupa kao poseban dokument (PDF za štampu)
- Finansije → „Fakture…“ ili „Isplate otkupa…“ → označiti dokument → „PDF za štampu…“ → izabrati gde se čuva;
  program zatim nudi da otvori PDF (štampa se iz programa za PDF).
- Sadržaj (A4 uspravno): naslov (broj fakture / izvod), firma sa PIB-om, matičnim brojem i adresom (ono što je upisano
  u Firme), kurir, datum, napomena; tabela pošiljaka (datum slanja, primalac, mesto, broj pošiljke, cela poštarina /
  ceo otkup, iznos na ovom dokumentu); ukupno. Dugačak dokument se nastavlja na više strana, zaglavlje tabele se ponavlja.
- Predlog imena fajla: `faktura_<broj>_<kurir>.pdf`, `isplata_otkupa_<datum>_<kurir>.pdf`.

### Redosled kolona se pamti
- Kolona se premešta prevlačenjem zaglavlja (kao i ranije); novi redosled se čuva i važi pri sledećem pokretanju.
- Desni klik na zaglavlje → „Podrazumevani redosled kolona“ vraća početni redosled.
- PDF i Excel izveštaj i prozor za izbor kolona prate redosled iz tabele.

### City Express
- Vlasnik potvrdio: posle početka (688001/688002/688005) dolazi **8 cifara**. To pravilo je već bilo u programu
  (oblik `### ###/########`), pa izmena koda nije bila potrebna.

### Testovi
- `tests/test_deleted_and_documents.py` (5): spisak obrisanih po firmi, vraćanje i istorija, pošiljke obrisane u
  starijoj verziji, podaci fakture za štampu i PDF, isplata sa 120 stavki (više strana), redosled kolona u izveštaju.
- `tests/test_ui.py` (+5): prozor obrisanih pošiljaka, PDF iz spiska faktura, pamćenje i vraćanje redosleda kolona,
  nepoznat zapis redosleda, događaj prevlačenja zaglavlja čuva redosled.
- Ukupno **156 testova, svi prolaze**. Napomena: pravo prevlačenje mišem nije moglo da se izvede automatski na Mac-u
  (simulator miša nema dozvolu), pa je provereno kroz isti događaj koji tabela šalje pri prevlačenju; vlasnik
  proverava rukom na Windows-u (korak 9 ispod). **Ta provera nije bila dovoljna** — prevlačenje nije radilo; vidi
  ispravku 0.2.2.

## Ispravka 0.2.1 — pad pri pokretanju na starijim procesorima

**Prijava vlasnika (Windows 10 32-bit, v0.2.0):** program se ruši pri pokretanju porukom
„NumPy was built with baseline optimizations (X86_V2) but your machine doesn't support (X86_V2)“.

**Uzrok:** numpy se instalira kao zavisnost wxPython-a 4.3.2 i PyInstaller ga je ubacivao u paket. Program ga ne
koristi, ali openpyxl ga učitava ako postoji (pri učitavanju modula za izvoz, dakle pri svakom pokretanju). numpy 2.x
zahteva procesor sa SSE4.2/POPCNT (x86-64-v2), pa se na starijim procesorima ruši sa `RuntimeError`, koji openpyxl ne
hvata (hvata samo `ImportError`). GitHub build ovo nije mogao da otkrije jer njegovi računari imaju novije procesore.

**Ispravka:**
- `packaging/DnevnikBrzePoste.spec`: `numpy` u `excludes` — više nije u paketu; openpyxl radi i bez njega.
- Dijagnostika: nova provera „Paket bez numpy (stariji procesori)“ — u zapakovanom programu ne sme biti numpy;
  pošto GitHub build pokreće dijagnostiku zapakovanog programa, build pada ako numpy ponovo uđe u paket.
- Dijagnostika na Windows-u upisuje i mogućnosti procesora (SSE2, SSE3, SSE4.1, SSE4.2, AVX, AVX2).
- Dijagnostika upisuje podatke o sistemu pre učitavanja biblioteka (u izveštaju 0.2.0 su nedostajali jer je pad
  numpy-ja prekinuo taj deo).
- `tests/test_packaging.py` (+6): podaci o sistemu ostaju u izveštaju kada biblioteka padne; numpy isključen u spec fajlu; uvoz glavnog prozora, Excel i PDF izvoz rade bez
  numpy-ja; provera paketa (preskočena van paketa, greška ako je numpy u paketu, u redu ako nije).

**Dijagnostika vlasnika sa v0.2.0** (`docs/rezultati/dijagnostika-windows10-32bit-v0.2.0-pad-numpy.txt`): jedina
greška je pad numpy-ja pri učitavanju openpyxl-a; sve ostale provere su prošle (baza, 50.000 zapisa, filter, PDF,
Excel, kopija, glavni prozor), memorija 175 MB. Test je rađen na novoj virtuelnoj mašini (Windows 10 32-bit) čiji procesor nema SSE4.2; vlasnik 32-bitne testove trenutno radi na virtuelnim mašinama koje se menjaju, pa se vremena ne porede sa ranijim testovima na drugim mašinama.

**Provera:** 162 testa prolaze; lokalni macOS build — u paketu nema numpy fajlova, dijagnostika zapakovanog programa
prošla (sve provere, uključujući novu). GitHub izdanje `v0.2.1` (run 47573148377): 162/162 i dijagnostika uspešni na sve 4 platforme. Vlasnik, Windows 10 32-bit (virtuelna mašina, procesor: SSE2 i SSE3 da, SSE4.1/SSE4.2/AVX ne): 0.2.1 se pokreće, koraci 1–8, 10 i 11 rade, dijagnostika sve provere prošle, 179 MB (`docs/rezultati/dijagnostika-windows10-32bit-v0.2.1.txt`). Korak 9 nije proban.

## Ispravka 0.2.2 — prevlačenje kolona (korak 9)

**Prijava vlasnika (v0.2.1, Windows 10 32-bit):** zaglavlje kolone ne može da se prevuče na drugo mesto.

**Uzrok (greška u programu, ne do virtuelne mašine):** pritisak mišem na zaglavlje program je obrađivao za
sortiranje (`EVT_GRID_LABEL_LEFT_CLICK` bez `Skip`). wx Grid prevlačenje započinje samo ako taj događaj nije obrađen,
pa se kolona nikad nije pomerala — pritisak je samo sortirao. Raniji test je slao samo događaj koji grid šalje posle
prevlačenja (`EVT_GRID_COL_MOVE`), pa ovo nije otkrio. Usput: `EVT_GRID_COL_SORT` nije rešenje, jer ga wxWidgets
3.3.4 uz uključeno prevlačenje kolona ne šalje za klik na zaglavlje kolone (zamenjena provera u `grid.cpp`).

**Ispravka (`ui/main_window.py`):** pritisak na zaglavlje se prepušta gridu (`Skip`), pa grid može da započne
prevlačenje; sortira se tek pri puštanju dugmeta, i to samo ako kolona nije premeštena. Klik i dalje sortira
(ponovni klik obrće redosled); prevlačenje premešta kolonu i čuva redosled.

**Testovi:** stari test samo sa događajem zamenjen sa dva testa koja šalju prave događaje miša zaglavlju (pritisak,
pomeranje, puštanje) i koje obrađuje sam wx Grid: prevlačenje premešta kolonu, ne sortira i redosled ostaje posle
ponovnog otvaranja; klik sortira i ne premešta. Test prevlačenja pada na kodu iz 0.2.1 (kolona ostaje na mestu), a
prolazi posle ispravke. Ukupno **163 testa prolaze**. wx Grid je isti (generički) kod na Windows-u i macOS-u. GitHub izdanje `v0.2.2` (run 47576952449): 163/163 na sve 4 platforme, test prevlačenja prošao i na Windows x86 i x64.

## Izveštaj o FAZI 2 — FAZA 2 ZAVRŠENA (2026-12-05, potvrda vlasnika na v0.2.2)

**Urađeno:** finansijska evidencija (fakture, isplate otkupa, delimično, statusi, istorija), statistika sa otvaranjem
filtrirane liste, PDF/Excel sa izborom kolona i zbirnim finansijskim pregledom, uvoz iz Excel-a sa pregledom,
šablon, izvoz primalaca, rezervne kopije (ručna, automatska, vraćanje, evidencija), ikona programa.

**Testovi:** 156 automatskih testova prolaze (macOS arm64); dijagnostika iz izvornog koda i iz lokalnog macOS build-a
prošla; nadogradnja i vraćanje stvarne baze sa 50.000 zapisa provereni.

**Build:** izdanje `v0.2.0` (GitHub run 47555041624): build i testovi 156/156 uspešni na Windows x86 i x64 i
macOS Intel i arm64; dijagnostika prošla svuda (Windows x86, 32-bitni proces: 180 MB).

Dopune 2e (po zahtevu vlasnika): vraćanje obrisanih pošiljaka, PDF fakture i isplate za štampu, pamćenje redosleda
kolona; City Express dužina (8 cifara) potvrđena.

**Ispravke posle provere vlasnika:** 0.2.1 — numpy isključen iz paketa (0.2.0 se nije pokretao na procesoru bez
SSE4.2); 0.2.2 — prevlačenje zaglavlja kolone (korak 9). Završno: 163 testa, GitHub izdanje `v0.2.2` (run
47576952449) uspešno na sve 4 platforme.

**Provera vlasnika (Windows 10 32-bit, virtuelna mašina bez SSE4.1/SSE4.2):** v0.2.1 — koraci 1–8, 10 i 11 rade,
dijagnostika prošla (179 MB); v0.2.2 — korak 9 radi. **Vlasnik je potvrdio kraj FAZE 2 (2026-12-05).**

**Poznata ograničenja:**
1. Memorija dijagnostike na Windows 10 32-bit 179 MB (macOS veće, zbog drugačijeg merenja i 64-bitnog procesa).
2. Širina kolona u tabeli se ne pamti (pamte se vidljivost i redosled).

**Sledeće:** FAZA 3 (kurirske integracije) — počinje tek posle odobrenja vlasnika.

### Provera za vlasnika (Windows 10 32-bit; prošlo na v0.2.1, korak 9 na v0.2.2)
1. Pokrenuti novi `.exe` — postojeća baza se nadograđuje sama; ikona programa u naslovnoj traci i na traci zadataka.
2. Označiti dve pošiljke istog kurira → „Fakturiši…“ → broj fakture, smanjiti iznos jedne → Sačuvaj; kolona
   „Fakturisanje“: Fakturisano / Delimično fakturisano. Isto za „Isplata otkupa…“.
3. Finansije → „Fakture…“: obrisati fakturu; statusi se vraćaju. „Istorija“ pošiljke: kartice Statusi i Finansije.
4. „Statistika“: promeniti „Prikaz po“, dvoklik na red → glavna tabela prikazuje te pošiljke.
5. „PDF izveštaj“ i „Excel izvoz“: izabrati kolone; na kraju zbirni finansijski pregled.
6. Izveštaji → „Šablon za uvoz…“, popuniti 2–3 reda, Datoteka → „Uvoz pošiljaka iz Excel-a…“ → pregled → Uvezi.
7. „Rezervna kopija“: napraviti kopiju na USB/drugi folder; zatvoriti program i proveriti da je u folderu
   `rezervne-kopije` nastala automatska kopija; „Vrati bazu iz kopije…“ i proveriti podatke.
8. Obrisati jednu pošiljku → Pošiljke → „Obrisane pošiljke…“ → „Vrati označene“; pošiljka je ponovo u tabeli.
9. Prevući zaglavlje kolone „Primalac“ na drugo mesto, zatvoriti i ponovo pokrenuti program — redosled ostaje.
10. Finansije → „Fakture…“ → „PDF za štampu…“ → otvoriti PDF i proveriti podatke.
11. Pokrenuti `pokreni-dijagnostiku.bat` i poslati `dijagnostika.txt`.

