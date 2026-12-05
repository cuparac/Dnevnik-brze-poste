# 08 — FAZA 2: Finansije i izveštaji

_Početak: 2026-12-05 (vlasnik: „možemo preći na sledeću fazu“, posle izdanja `v0.1.1`)._

Faza je podeljena na delove; svaki deo se završava testovima i lokalnim commit-om. Izveštaj o kraju faze
(build na GitHub-u, provera na Windows 10 32-bit, potvrda vlasnika) ide posle poslednjeg dela.

| Deo | Sadržaj | Stanje |
|---|---|---|
| 2a | Finansijska evidencija: fakture kurira za poštarinu, isplate otkupa, delimično fakturisanje i delimične isplate, statusi fakturisanja i isplate otkupa, istorija finansijskih izmena, filteri, pregledi, kolone, zbirovi | ✅ urađeno (lokalno) |
| 2b | Statistika (dashboard): ukupno, isporučeno, čeka preuzimanje, poštarina/nefakturisano, otkup/isplaćeno/neisplaćeno; po firmi, godini, mesecu, kurirskoj službi, statusu; klik otvara filtriranu listu | sledeće |
| 2c | PDF (izbor kolona, zaglavlje sa firmom, period, numeracija, statusi, zbirni finansijski pregled) i Excel (izvoz, šablon, uvoz sa pregledom, proverom grešaka i duplikata pre upisa; izvoz primalaca) | čeka |
| 2d | Backup i restore: vraćanje baze iz kopije (provera fajla, kopija trenutne baze pre zamene), automatska kopija pri zatvaranju prema podešavanju, evidencija kopija | čeka |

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

### Nije urađeno u 2a
- Faktura se ne štampa i ne izvozi posebno (izveštaji su deo 2c).
- Nema provere statusa kod kurira (FAZA 3).
