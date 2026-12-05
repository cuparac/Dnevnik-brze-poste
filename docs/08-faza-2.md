# 08 — FAZA 2: Finansije i izveštaji

_Početak: 2026-12-05 (vlasnik: „možemo preći na sledeću fazu“, posle izdanja `v0.1.1`)._

Faza je podeljena na delove; svaki deo se završava testovima i lokalnim commit-om. Izveštaj o kraju faze
(build na GitHub-u, provera na Windows 10 32-bit, potvrda vlasnika) ide posle poslednjeg dela.

| Deo | Sadržaj | Stanje |
|---|---|---|
| 2a | Finansijska evidencija: fakture kurira za poštarinu, isplate otkupa, delimično fakturisanje i delimične isplate, statusi fakturisanja i isplate otkupa, istorija finansijskih izmena, filteri, pregledi, kolone, zbirovi | ✅ urađeno (lokalno) |
| 2b | Statistika (dashboard): ukupno, isporučeno, čeka preuzimanje, poštarina/nefakturisano, otkup/isplaćeno/neisplaćeno; po firmi, godini, mesecu, kurirskoj službi, statusu; klik otvara filtriranu listu | ✅ urađeno (lokalno) |
| 2c | PDF (izbor kolona, zaglavlje sa firmom, period, numeracija, statusi, zbirni finansijski pregled) i Excel (izvoz, šablon, uvoz sa pregledom, proverom grešaka i duplikata pre upisa; izvoz primalaca) | ✅ urađeno (lokalno) |
| 2d | Backup i restore: vraćanje baze iz kopije (provera fajla, kopija trenutne baze pre zamene), automatska kopija pri zatvaranju prema podešavanju, evidencija kopija | sledeće |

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

