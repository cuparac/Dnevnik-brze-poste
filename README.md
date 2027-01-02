<div align="center">

<img src="src/dnevnik/resources/uputstvo/slike/ikona.png" alt="Ikona programa" width="112">

# Dnevnik brze pošte

**Evidencija pošiljaka kurirskih službi za male firme — jednostavno, brzo i bez interneta.**

[![Poslednje izdanje](https://img.shields.io/github/v/release/cuparac/Dnevnik-brze-poste?include_prereleases&label=izdanje)](https://github.com/cuparac/Dnevnik-brze-poste/releases)
[![Build](https://github.com/cuparac/Dnevnik-brze-poste/actions/workflows/build.yml/badge.svg)](https://github.com/cuparac/Dnevnik-brze-poste/actions/workflows/build.yml)
![Platforme](https://img.shields.io/badge/platforme-Windows%20%7C%20macOS-blue)
![Prava](https://img.shields.io/badge/prava-sva%20prava%20zadr%C5%BEana-lightgrey)

[**Preuzmi**](#preuzimanje) · [Mogućnosti](#mogućnosti) · [Snimci ekrana](#snimci-ekrana) · [Česta pitanja](#česta-pitanja) · [Razvoj](RAZVOJ.md) · [English](#english)

<img src="src/dnevnik/resources/uputstvo/slike/glavni-prozor.png" alt="Glavni prozor programa" width="900">

</div>

Dnevnik brze pošte je desktop program za **jednog korisnika na jednom računaru**. Vodi pošiljke koje šaljete
preko kurirskih službi (City Express, BEX, Post Express, D Express, AKS, X Express, GLS, M-ONE, DHL Express,
Speedy Express, Pakster i drugih): ko je primalac, šta je poslato, poštarina i otkup, da li je kurir preuzeo pošiljku i da li je
isporučena, šta je fakturisano i šta je isplaćeno. Nema naloga, prijave ni servera — **svi podaci ostaju na vašem računaru**.

> **Stanje:** verzija 1.2.17. Novo u poslednjim verzijama: ispravke rezervnih kopija, uvoza i izmene fakturisanih pošiljaka (1.2.16 i 1.2.17), stalni redni broj pošiljke (1.2.15), najčešće slani artikli (1.2.13), cena i artikli po paketu, broj komada, očitavanje
> svih statusa odjednom i brži uvoz sa trakom (1.2.12), praćenje reklamacija kuriru
> i njegovih odgovora (1.2.11), datum
> isporuke, izabran ili preuzet od kurira (1.2.10), pregled i štampa svakog PDF-a u programu i poštarina
> koju snosi kurir kada kasni ili pogreši, sa reklamacijom, i grafikoni (1.2.9), provera svih označenih pošiljaka kod kurira odjednom i pristup
> kuriru po firmi (1.2.8), provera statusa i preko Post Express-a, uz pristup od
> Pošte Srbije (1.2.7; još nije isprobana sa pravim nalogom), bolje čuvanje rezervnih kopija i kopija pre nadogradnje
> baze (1.2.6), provera statusa preko City Express-a sa vašim API ključem (1.2.5), obaveštenje o ranijim povratima
> primaoca (1.2.4), mesečni izveštaj, trošak povrata i druga rezervna kopija (1.2.3). Šta je novo u svakoj verziji:
> [IZMENE.md](IZMENE.md) (u programu: *Pomoć → Izmene po verzijama…*). Podaci iz ranijih verzija ostaju i posle
> ažuriranja.

## English

**Dnevnik brze pošte** ("Courier shipment journal") is a free desktop program for small companies that send parcels
with courier services in Serbia. It keeps track of recipients, postage, cash on delivery (COD), pickup and delivery
status, courier invoices and COD payouts, with statistics and PDF and Excel reports. With your own access from the
courier it can also ask City Express and Post Express for a shipment's status (the Post Express check has not been
tried with a real account yet).

- For one user on one computer: no accounts and no server. **All data stays on your computer.**
- Runs on Windows 10 (including 32-bit), Windows 11 and macOS (Apple Silicon and Intel).
- **Download:** [latest release](https://github.com/cuparac/Dnevnik-brze-poste/releases/latest). On Windows, use the
  `…-setup.exe` file that matches your computer; `windows-x86` works on both 32-bit and 64-bit Windows.
- **Switch to English:** the program starts in Serbian. Open *Datoteka → Podešavanja… → Jezik / Language*, choose
  *English*, click *Sačuvaj* and then *Pokreni ponovo / Restart* (version 1.2.0 or later). On a Mac, *Podešavanja…*
  is in the application menu.
- The user manual is in English too (*Help → User manual*, F1; version 1.2.1 or later). The version history and the rest
  of this page are in Serbian only.

## Sadržaj

- [Mogućnosti](#mogućnosti)
- [Snimci ekrana](#snimci-ekrana)
- [Preuzimanje](#preuzimanje)
- [Podržani operativni sistemi](#podržani-operativni-sistemi)
- [Prvo pokretanje](#prvo-pokretanje)
- [Podaci i rezervne kopije](#podaci-i-rezervne-kopije)
- [Ažuriranja](#ažuriranja)
- [Česta pitanja](#česta-pitanja)
- [Razvoj](#razvoj)
- [Autor i prava](#autor-i-prava)

## Mogućnosti

**Pošiljke**
- Unos, izmena, kopiranje i brisanje pošiljaka; obrisane pošiljke se mogu vratiti.
- Više firmi pošiljalaca (uz izbor „Sve firme“ i arhiviranje firmi).
- Baza primalaca sa predlozima dok kucate ime, telefon ili PIB; PIB za pravna lica.
- Spisak artikala (šifra, naziv, težina): artikal se pri unosu bira po šifri.
- Cenovnik kurira (paket po težini i posebne stavke, npr. paleta ili putnička guma) — unosi se u programu ili iz
  Excel-a, a poštarina se upisuje sama; više paketa u pošiljci sa ukupnom težinom, a svaki paket može da ima svoju cenu i
  jedan ili više artikala.
- Vrsta pošiljke (paket, dokument, glomazna, paleta, guma…) i kada kurir nema cenovnik; ručno upisana poštarina
  važi samo za tu pošiljku. Za gume i druge komade upisuje se i broj komada.
- Pravila za broj pošiljke po kuriru (npr. City Express `688 001/12345678`) i provera pri unosu.

**Statusi i praćenje**
- Kurir preuzeo / čeka kurira i status isporuke, sa istorijom svake promene.
- Zvanična stranica za praćenje kod kurira jednim klikom (broj se kopira).
- Provera statusa pošiljku po pošiljku uz ručni upis onoga što piše kod kurira; za City Express i Post Express i
  automatski predlog statusa preko njihovog API-ja (potreban je vaš pristup od kurira, uz ugovor sa njim; za Post
  Express još nije isprobano sa pravim nalogom).
- Provera svih označenih pošiljaka odjednom, za ta dva kurira: program pokaže predloge, a vi ih potvrdite jednim
  klikom. Svaka firma može da ima svoj pristup kuriru.
- Očitavanje statusa svih pošiljaka u toku jednim dugmetom, sa pregledom samo onih kod kojih se nešto promenilo.
- Svi statusi jedne pošiljke kod City Express-a ili Post Express-a u posebnom prozoru (dvoklik na broj pošiljke, uz
  upisan pristup).

**Finansije**
- Fakture kurira za poštarinu i isplate otkupa (i delimične), sa statusima i istorijom.
- Faktura i isplata otkupa kao PDF za štampu.
- Kada kurir kasni ili pogreši, poštarinu snosi on: iznos ostaje upisan, ali se ne fakturiše.
  Spisak takvih pošiljaka (reklamacija kuriru) je PDF za štampu ili slanje.
- Trošak povrata vraćenih pošiljaka i obaveštenje kada je primalac ranije vraćao pošiljke.
- Zbir poštarine i otkupa za trenutni prikaz na dnu prozora; birate šta se tu vidi i kojim redom.

**Pretraga, statistika i izveštaji**
- Pretraga i filteri (firma, godina, kurir, statusi, otkup, datumi) i gotovi pregledi, npr. „Nisu isporučene“.
- Mesečni izveštaj po kuriru (PDF) za izabranu firmu i mesec, sa brojem pošiljaka i paketa.
- Najčešće slani artikli, po šifri ili nazivu: komadi, pošiljke i vraćeno, uz PDF i Excel.
- Statistika — klik na podatak otvara filtriranu listu pošiljaka.
- Grafikoni: poštarina i otkup po mesecima, prosečna poštarina i kašnjenje po kuriru.
- PDF i Excel izveštaji sa izborom kolona i zbirnim finansijskim pregledom. Svaki PDF se prvo vidi u programu, pa se
  iz istog prozora štampa ili čuva.
- Uvoz pošiljaka iz Excel-a sa pregledom pre upisa; izvoz primalaca u Excel.
- Uvoz primalaca (partnera) i artikala iz bilo kog Excel (.xlsx, .xls) ili CSV fajla, uz izbor kolona i traku sa brojem obrađenih redova.

**Rad sa tabelom**
- Sortiranje, premeštanje, sakrivanje i širina kolona — program sve pamti.
- Kućice za označavanje i prikaz po stranama kao opcije (meni Prikaz).
- Brza tabela i sa 50.000 pošiljaka.

**Sigurnost podataka i ostalo**
- Automatska rezervna kopija pri svakom zatvaranju (po želji i druga, npr. na USB), ručna kopija i vraćanje baze iz kopije.
- Kopija pre nadogradnje baze na novu verziju; ako nadogradnja ne uspe, baza se vraća iz nje.
- Svetli i tamni izgled; sva podešavanja na jednom mestu (*Datoteka → Podešavanja…*), uz vraćanje
  podrazumevanih.
- Reklamacije kuriru za poštarinu: PDF, evidencija i odgovor kurira (priznato, odbijeno, čeka).
- Datum isporuke: birate ga uz status „Isporučena“, a kod provere preko API-ja stiže od kurira.
- Pregledi pošiljaka koje kasne, isporučenih sa zakašnjenjem i otkupa koji nisu isplaćeni na vreme (rokovi se podešavaju).
- Predaja kuriru: sve pošiljke odjednom „Kurir preuzeo“, uz PDF spisak sa mestom za potpis kurira.
- Program na srpskom ili engleskom jeziku (*Datoteka → Podešavanja… → Jezik / Language*); i korisničko
  uputstvo je na oba jezika.
- Ugrađeno korisničko uputstvo (<kbd>F1</kbd>); pri pokretanju program proveri da li postoji nova verzija i pita
  da li da je instalira odmah ili kasnije (provera se može isključiti).

## Snimci ekrana

<table>
  <tr>
    <td align="center"><img src="src/dnevnik/resources/uputstvo/slike/nova-posiljka.png" alt="Unos pošiljke" width="420"><br><sub>Unos pošiljke</sub></td>
    <td align="center"><img src="src/dnevnik/resources/uputstvo/slike/statistika.png" alt="Statistika" width="420"><br><sub>Statistika</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="src/dnevnik/resources/uputstvo/slike/provera-statusa.png" alt="Provera statusa kod kurira" width="420"><br><sub>Provera statusa kod kurira</sub></td>
    <td align="center"><img src=".github/slike/tamni-izgled.png" alt="Tamni izgled" width="420"><br><sub>Tamni izgled</sub></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><img src=".github/slike/o-programu.png" alt="O programu" width="420"><br><sub>O programu</sub></td>
  </tr>
</table>

<sub>Snimci su napravljeni na macOS-u sa izmišljenim test podacima; na Windows-u program izgleda kao ostali Windows
programi.</sub>

## Preuzimanje

Najnovija verzija je na stranici **[Releases](https://github.com/cuparac/Dnevnik-brze-poste/releases)**.
Preuzmite jedan fajl — onaj za vaš računar:

| Vaš računar | Instalacija (preporučeno) | Portable (bez instalacije) |
|---|---|---|
| Windows 32-bit (radi i na 64-bit) | `DnevnikBrzePoste-<verzija>-windows-x86-setup.exe` | `DnevnikBrzePoste-<verzija>-windows-x86.exe` |
| Windows 64-bit (Intel, AMD) | `DnevnikBrzePoste-<verzija>-windows-x64-setup.exe` | `DnevnikBrzePoste-<verzija>-windows-x64.exe` |
| Windows na ARM procesoru (npr. Snapdragon) | `DnevnikBrzePoste-<verzija>-windows-arm64-setup.exe` | `DnevnikBrzePoste-<verzija>-windows-arm64.exe` |
| Mac sa Apple procesorom (M1 i noviji) | — | `DnevnikBrzePoste-<verzija>-macos-arm64.zip` |
| Mac sa Intel procesorom | — | `DnevnikBrzePoste-<verzija>-macos-x64.zip` |

**Windows — instalacija** (`…-setup.exe`): pokrenite je dvoklikom i pratite korake. Ne traži administratorska prava
(instalira se za vaš korisnički nalog), pravi prečice u meniju Start i na radnoj površini, a program se uklanja
kroz *Podešavanja → Aplikacije*; instaliran program je raspakovan u svom folderu, pa se brže pokreće.
**Windows — portable** (`.exe` bez „setup“): jedan fajl bez instalacije — sačuvajte ga u neki folder i pokrenite
dvoklikom (pri svakom pokretanju se prvo raspakuje). Obe vrste koriste istu bazu, pa se podaci vide u obe.
Na Mac-u raspakujte zip i pokrenite `DnevnikBrzePoste`.

## Podržani operativni sistemi

| Operativni sistem | Procesor | Fajl u izdanju | Provereno |
|---|---|---|---|
| **Windows 10, 32-bit** | x86 (32-bit) | `…-windows-x86-setup.exe`, `…-windows-x86.exe` | stvarno pokretanje na Windows 10 32-bit (22H2) + automatski test na svakom izdanju |
| **Windows 10 i 11, 64-bit** | x64 (Intel, AMD) | `…-windows-x64-setup.exe`, `…-windows-x64.exe` | automatski test na svakom izdanju (Windows Server 2025) |
| **Windows 11 na ARM procesoru** | ARM64 | `…-windows-arm64-setup.exe`, `…-windows-arm64.exe` | automatski test na svakom izdanju (Windows 11 ARM) |
| **macOS, Apple Silicon** (M1 i noviji) | arm64 | `…-macos-arm64.zip` | razvojni Mac + automatski test na svakom izdanju (macOS 15) |
| **macOS, Intel** | x86_64 | `…-macos-x64.zip` | automatski test na svakom izdanju (macOS 15) |

- **Windows:** potreban je Windows 10 ili noviji. Windows 7 i 8.1 nisu podržani (Python 3.15 na njima ne radi).
  Windows 11 postoji samo u 64-bitnoj verziji (x64 ili ARM64). 32-bitni program radi i na 64-bitnom Windows-u, ali
  je za njega bolji 64-bitni program.
- **macOS:** prema tehničkim zahtevima ugrađenih biblioteka, najmanje macOS 10.15 (Intel) odnosno macOS 11 (Apple
  Silicon). Na verzijama starijim od macOS 15 program nije stvarno proveren.
- **Linux** trenutno nije podržan.
- „Automatski test“ znači: na GitHub-u se za svako izdanje pokreću svi automatski testovi i tehnička provera
  zapakovanog programa (glavni prozor sa 50.000 pošiljaka, PDF, Excel, rezervna kopija); Windows instalacija se
  na GitHub-u stvarno instalira, pokreće, instalira ponovo preko postojeće i uklanja.

## Prvo pokretanje

Programi **nisu digitalno potpisani**, pa sistem upozorava pri preuzimanju i prvom pokretanju:

- **Pregledač** (npr. Edge) može javiti da se fajl „ne preuzima često“ — izaberite *Zadrži* (Keep).
- **Windows:** poruka „Windows je zaštitio vaš računar“ → *Više informacija* (More info) → *Ipak pokreni*
  (Run anyway).
- **macOS:** ako sistem ne dozvoli otvaranje, otvorite *Podešavanja sistema → Privatnost i bezbednost* i
  kliknite *Ipak otvori* (Open Anyway) pored poruke o programu.

Pri prvom pokretanju program sam pravi praznu bazu. Prvi koraci: dodajte svoju firmu (*Šifarnici → Firme…*),
proverite kurirske službe (*Šifarnici → Kurirske službe…* — najpoznatije su već upisane) i unesite prvu pošiljku
(*Nova pošiljka* ili <kbd>Ctrl</kbd>+<kbd>N</kbd>). Detaljno korisničko uputstvo je u programu: *Pomoć →
Korisničko uputstvo* ili <kbd>F1</kbd>.

## Podaci i rezervne kopije

Baza podataka (jedan SQLite fajl):

- **Windows:** `%APPDATA%\DnevnikBrzePoste\dnevnik.sqlite3`
- **macOS:** `~/Library/Application Support/DnevnikBrzePoste/dnevnik.sqlite3`

Tačna putanja piše u *Pomoć → O programu…*. Podaci ostaju na vašem računaru.
Program se javlja na internet samo u dva slučaja: kada proverava novu verziju (GitHub-u šalje samo naziv i verziju
programa) i kada vi zatražite status kod City Express-a ili Post Express-a (tom kuriru šalje broj te
pošiljke i vaš pristup: API ključ, odnosno korisničko ime i lozinku). Stranicu kurira za praćenje otvara vaš
pregledač. Taj pristup se čuva u bazi nešifrovan, pa ga sadrže i rezervne kopije — čuvajte ih kao i lozinku.

Pri svakom zatvaranju program pravi **automatsku rezervnu kopiju** u folderu `rezervne-kopije` pored
baze ili u folderu koji izaberete. Čuva se poslednjih 7 kopija (može 1–100), a uz njih i poslednja kopija svakog od 7
dana i svake od prethodne 4 nedelje. Kad nova verzija programa menja bazu, pre toga sama napravi još jednu kopiju. U *Datoteka → Rezervne kopije i vraćanje baze…* su
ručna kopija (npr. na USB), vraćanje baze iz kopije i evidencija svih kopija. Savet: automatske kopije čuvajte
na drugom disku ili USB-u.

## Ažuriranja

**Pri svakom pokretanju** program (u pozadini, posle otvaranja prozora) pita GitHub da li postoji nova verzija;
isto radi i *Pomoć → Proveri ažuriranja…* na klik. Ne šalju se nikakvi lični podaci, samo naziv i verzija
programa. Ako nove verzije nema ili nema interneta, program ništa ne prikazuje. Ako postoji, prikazuje šta je novo
u svim novijim verzijama (spisak izmena je u [IZMENE.md](IZMENE.md)). Ako ste preskočili neke verzije, možete da
izaberete na koju prelazite (od 1.2.8): nude se samo verzije novije od vaše, a najnovija je unapred izabrana. Izbor:

- **ažuriraj odmah** (opisano ispod);
- **Podseti me za** 1, 3, 7, 14 ili 30 dana — do tada program ne pita za tu verziju (za još noviju pita odmah);
- **Ne sada** — pita ponovo pri sledećem pokretanju.

Provera pri pokretanju se isključuje kvačicom u istom prozoru ili u meniju *Pomoć → Proveravaj ažuriranja pri
pokretanju*.

- **Windows, instalirana verzija:** *Preuzmi i instaliraj* preuzima instalaciju nove verzije, proverava da je fajl
  ispravan (veličina i SHA-256 otisak), zatvara staru verziju uz automatsku rezervnu kopiju; nova verzija se
  instalira sama i pokreće.
- **Windows, portable:** *Preuzmi i pokreni* preuzima novu verziju (uz istu proveru), zatvara staru uz automatsku
  rezervnu kopiju, pokreće novu i briše stari fajl programa.
- Ako GitHub ne pošalje SHA-256 otisak ili se otisak ne slaže, program novu verziju ne pokreće; tada je preuzmite sa
  [stranice izdanja](https://github.com/cuparac/Dnevnik-brze-poste/releases).
- **macOS:** otvara se stranica izdanja, odakle se preuzima novi zip.

Baza ostaje ista; nova verzija je sama nadogradi.

## Česta pitanja

<details>
<summary><b>Da li je potreban internet?</b></summary>

Ne. Internet je potreban samo za proveru novih verzija (pri pokretanju i na klik), za otvaranje stranice za
praćenje kod kurira i za proveru statusa preko City Express-a ili Post Express-a. Bez interneta program radi isto, samo ne javlja nove verzije.
</details>

<details>
<summary><b>Da li program sam proverava status pošiljke kod kurira?</b></summary>

Samo na vaš klik. Za City Express i Post Express, ako u Podešavanjima (kartica „API“) upišete pristup koji ste dobili od
njih, dugme *Proveri kod City Express-a*, odnosno *Proveri kod Post Express-a*, donese poslednji status i označi predlog, a upisujete ga vi. *Pošiljke → Proveri označene kod
kurira…* to radi za više pošiljaka odjednom. Za ostale kurire program
otvara zvaničnu stranicu za praćenje i kopira broj pošiljke, a status upisujete vi
(*Pošiljke → Provera statusa kod kurira…* vodi pošiljku po pošiljku).
</details>

<details>
<summary><b>Kako da prenesem podatke na drugi računar?</b></summary>

*Datoteka → Rezervne kopije i vraćanje baze… → Napravi kopiju sada…* na USB, pa na drugom računaru
*Vrati bazu iz kopije…*.
</details>

<details>
<summary><b>Kako da uklonim program? Da li se brišu podaci?</b></summary>

Instalirana verzija: *Podešavanja → Aplikacije → Dnevnik brze pošte → Deinstaliraj*. Portable: obrišite `.exe`.
Baza i rezervne kopije u `%APPDATA%\DnevnikBrzePoste` se **ne brišu** — ako ih više ne želite, obrišite taj folder
ručno (pre toga napravite kopiju).
</details>

<details>
<summary><b>Može li program da se otvori dva puta?</b></summary>

Ne. Program se na računaru pokreće samo jednom, da dva otvorena programa ne bi menjala istu bazu u isto vreme. Ako
ga pokrenete ponovo dok je otvoren, javi da je već otvoren — pređite na njegov prozor (traka zadataka, Dock).
</details>

<details>
<summary><b>Može li više firmi?</b></summary>

Da. Pošiljke se vode za jednu ili više firmi pošiljalaca; u glavnom prozoru se bira firma ili „Sve firme“.
</details>

<details>
<summary><b>Obrisao sam pošiljku greškom.</b></summary>

*Pošiljke → Obrisane pošiljke…* → označite je → *Vrati označene*.
</details>

<details>
<summary><b>Kako da prijavim problem?</b></summary>

Opišite šta ste radili i šta se desilo; ako možete, priložite snimak ekrana i rezultat tehničke provere:
[`pokreni-dijagnostiku.bat`](https://github.com/cuparac/Dnevnik-brze-poste/raw/main/packaging/pokreni-dijagnostiku.bat)
stavite u isti folder kao program i pokrenite dvoklikom (proverava se posebna test baza, vaši podaci se ne diraju).
</details>

## Razvoj

Python 3.15 · wxPython 4.3 · SQLite · SQLAlchemy 2.1 · Alembic · ReportLab · openpyxl · xlrd · PyInstaller · pytest

```bash
python3.15 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python -m dnevnik
```

Pokretanje, testovi, build za sve platforme i izdavanje nove verzije: **[RAZVOJ.md](RAZVOJ.md)**.

## Autor i prava

Autor: **Milan Janković**.

© 2026 Milan Janković. Sva prava zadržana.
