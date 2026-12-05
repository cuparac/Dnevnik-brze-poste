# 02 — Arhitektura (jednostavna desktop aplikacija)

_Status: wxPython 4.3.2 + Python 3.15 odobreni 2026-12-05 (posle testa na Windows 10 32-bit). Odeljak 4a opisuje šta je stvarno implementirano (FAZA 1 i FAZA 2)._

## 1. Princip

Jedan program, jedan korisnik, jedna lokalna SQLite baza. Bez servera, naloga i servisa u pozadini. Tri jasno odvojena dela:

```
ui/        (wxPython)  ── prikaz, forme, tabela; bez poslovne logike
   │ poziva
services/              ── poslovna pravila: pošiljke, primaoci, firme, statusi,
   │                      finansije, izveštaji (PDF/Excel), backup, praćenje
db/        (SQLAlchemy + Alembic + SQLite)  ── modeli, sesija, migracije
```

`services` i `db` ne zavise od GUI-ja i testiraju se bez prozora.

## 2. Struktura foldera

```
Dnevnik brze poste/
├── AGENTS.md, PROJECT_STATUS.md, README.md, .gitignore
├── pyproject.toml, requirements.txt, requirements-dev.txt
├── src/dnevnik/
│   ├── __main__.py          pokretanje aplikacije (i --dijagnostika)
│   ├── diagnostics.py       tehnička provera na ciljnom računaru (posebna test baza)
│   ├── paths.py             gde se nalazi baza (po operativnom sistemu)
│   ├── money.py             novac (Decimal ↔ pare)
│   ├── db/                  modeli, sesija, tip kolone Money
│   ├── migrations/          Alembic migracije
│   ├── services/            poslovna logika
│   └── ui/                  wxPython prozori i kontrole
├── tests/                   pytest
├── packaging/               PyInstaller spec, build_windows_x86.bat, build_windows_x64.bat, pokreni-dijagnostiku.bat (Windows: jedan portable .exe)
└── docs/
```

## 3. Lokalna baza

- Lokacija: Windows `%APPDATA%\DnevnikBrzePoste\dnevnik.sqlite3`, macOS `~/Library/Application Support/DnevnikBrzePoste/dnevnik.sqlite3`.
- Pri pokretanju: ako baza ne postoji, kreira se; zatim se primenjuju Alembic migracije. Nadogradnja programa tako ne briše podatke.
- Sve godine su u jednoj bazi; godina je filter (indeks na datumu slanja).
- **Novac:** u kodu `Decimal`; u SQLite-u **ceo broj para** (`INTEGER`, npr. 1.250,50 RSD = 125050) preko sopstvenog tipa kolone. Razlog: SQLAlchemy `Numeric` na SQLite-u čuva vrednost kao REAL (floating-point), što zahtev zabranjuje. Valuta: RSD. Poštarina i otkup su odvojene kategorije.
- Automatsko čuvanje: izmena se upisuje odmah posle uspešne validacije polja ili forme, bez posebnog dugmeta „Sačuvaj“ za svaku sitnicu.

## 4. Model podataka (osnova)

- **Company** (firma): naziv, PIB, matični broj, adresa, mesto, telefon, e-mail, napomena, arhivirana.
- **Recipient** (zajednički za sve firme) + **RecipientAddress** (više) + **RecipientPhone** (više). Bez automatskog spajanja primalaca istog imena.
- **Courier** + format broja pošiljke (prefiksi, regex, min/max dužina, maska prikaza, zvanična stranica za praćenje ako je poznata, ključ adaptera ako postoji). Početne službe: City Express (format `688 00X/12345678`), BEX, Post Express, D Express, AKS i „Ostalo“. Formati su podaci u bazi, ne kod.
- **Shipment**: obavezna firma, kurir, primalac + kopija podataka primaoca u trenutku slanja, artikal, način plaćanja poštarine, poštarina, otkup, broj pošiljke (originalni i normalizovani), datum kreiranja i slanja, napomena, 4 statusa (preuzimanje, isporuka, fakturisanje, otkup), meko brisanje.
- **StatusChange** (istorija statusa, samo dodavanje): kategorija, prethodni i novi status, vreme, izvor (ručno, automatski, uvoz).
- **FinanceChange** (istorija finansijskih izmena): polje, stara i nova vrednost, vreme.
- **Invoice** + veza sa pošiljkama (jedna faktura, više pošiljaka; delimično fakturisanje).
- **CodPayout** (isplata otkupa; više delimičnih isplata po pošiljci).
- **BackupRecord** (evidencija backup/restore operacija).

Nema tabela za korisnike, uloge, organizacije ni sinhronizaciju.

## 4a. Implementirano (razlike u odnosu na osnovu iznad)

| Tabela | Šta postoji |
|---|---|
| `company` | sva polja + `is_archived` (izmena i arhiviranje kroz prozor „Firme“) |
| `recipient` | ime/naziv, vrsta lica, PIB, MB, **telefon i dodatni telefon**, adresa, mesto, napomena |
| `courier` | naziv, aktivna, `tracking_prefixes`, `number_format` (# = cifra), `min_length`, `max_length`, `digits_only`, `example` (primer broja, prikazuje se kao pomoć u formi; mora da prođe pravila kurira) |
| `shipment` | + `recipient_id`, `recipient_kind`, `address`, `city`, `note`, `updated_at`; statusi preuzimanja (`picked_up`) i isporuke; `invoice_status` i `cod_status` (izvedeni iz stavki faktura/isplata, za brze filtere); meko brisanje |
| `invoice`, `invoice_item` | faktura kurira za poštarinu (firma, kurir, broj, datum, napomena) i stavke po pošiljci sa iznosom (delimično fakturisanje) |
| `cod_payout`, `cod_payout_item` | isplata otkupa (firma, kurir, datum, izvod/nalog, napomena) i stavke po pošiljci sa iznosom (delimične isplate) |
| `finance_change` | istorija finansijskih izmena (polje, staro, novo, vreme), samo dodavanje |
| `backup_record` | evidencija kopija i vraćanja (vreme, vrsta, putanja, veličina, uspeh, poruka) |
| `status_change` | istorija promena preuzimanja, isporuke, fakturisanja i isplate otkupa (prethodni, novi, vreme, izvor: ručno, faktura, isplata, izmena pošiljke) |
| `setting` | aktivna firma, sakrivene kolone, podešavanja automatske kopije |

Pojednostavljenja (manje tabela, isto ponašanje za jednog korisnika):
- **Umesto tabela RecipientAddress/RecipientPhone:** primalac ima dva telefona; „više adresa“ su glavna adresa primaoca + sve adrese iz njegovih ranijih pošiljaka (pošiljka čuva svoju adresu), koje forma nudi u padajućoj listi.
- **Broj pošiljke** se čuva u jednoj koloni, u obliku kurira (npr. `688 001/12345678`); oblik samo dodaje razmake i kose crte, cifre ostaju iste. Pretraga ignoriše razmake i kose crte. Regex pravila i zvanična stranica za praćenje nisu urađeni (praćenje je FAZA 3).
- Statusi fakturisanja i isplate otkupa se ne menjaju ručno: računaju se iz faktura i isplata (jedan izvor istine). Detalji: `08-faza-2.md`.


## 5. Više firmi

Izbor aktivne firme u glavnom prozoru: konkretna firma ili „Sve firme“. Izbor je stanje aplikacije; svi pregledi (tabela, statistika, finansije, izveštaji) čitaju podatke kroz servise koji primaju taj izbor kao filter, pa se pri promeni odmah osvežavaju. Finansijski izveštaji se prave po firmi ili zbirno.

## 6. Praćenje statusa

- Ručna promena statusa (checkbox u tabeli, detalji, grupno uz potvrdu); svaka promena ulazi u istoriju.
- Automatska provera samo na klik korisnika i samo za kurire koji imaju zvaničnu, implementiranu i testiranu integraciju. Na početku **nema nijednog adaptera**. Za kurire bez integracije nudi se „Otvori stranicu za praćenje“ samo ako je zvanična adresa poznata. Ručno potvrđen status se ne prepisuje bez potvrde korisnika.

## 7. Backup i restore

- Ručni backup na lokaciju koju korisnik izabere; automatski backup prema podešavanju (npr. pri zatvaranju aplikacije), bez servisa u pozadini.
- Backup koristi SQLite backup API (ispravna kopija i dok je baza otvorena), proverava integritet kopije (`PRAGMA integrity_check`) i upisuje evidenciju.
- Restore: provera izabranog fajla, automatska kopija trenutne baze pre zamene, zatim zamena.

## 8. Izveštaji

- PDF (ReportLab): landscape za široke tabele, zaglavlje sa firmom, period, datum generisanja, numeracija strana, zbirni finansijski pregled.
- Excel (openpyxl): izvoz filtriranih podataka; uvoz sa pregledom, validacijom i proverom duplikata pre upisa.
