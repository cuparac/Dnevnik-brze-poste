# FAZA 3 — Kurirske integracije (plan, 2026-12-05)

Vlasnik je odobrio početak FAZE 3 (2026-12-05). Pravila: `AGENTS.md` pravilo 16 i `docs/02-arhitektura.md`
odeljak 6 — status se proverava **samo na zahtev korisnika** i **samo preko zvanične, dokumentovane integracije**;
bez lažnih integracija, izmišljenih adresa i zaobilaženja zaštita (nema čitanja stranica za praćenje programom).
Ručno potvrđen status se ne prepisuje bez potvrde korisnika.

## 1. Istraživanje: koji kuriri imaju zvaničnu integraciju

| Kurir | Zvanična dokumentacija | Pristup | Zaključak |
|---|---|---|---|
| **Post Express (Pošta Srbije)** | Da, javna i potpuna: „WSP WebAPI“ — https://www.posta.rs/wsp-help/uvod/uvod.aspx; praćenje jedne pošiljke (transakcija 63) i grupno praćenje do 1.000 pošiljaka (transakcija 64), šifarnik statusa | Samo registrovani korisnici: zahtev na `b2b@posta.rs` (naziv i adresa firme, korisničko ime, lozinka); posle potvrde Pošte. Ugovor se na stranicama ne pominje. Postoji test server | **Moguće odmah posle registracije vlasnika** |
| **BEX** | Da, delimično: https://bexexpress.rs/DevDocumentation/ — REST/JSON, metoda `ShipmentHistory` (GET) | Samo za klijente sa ugovorom: zahtev na `api@bex.rs` → API ključ i KlijentId | Stranica sa detaljima metode `ShipmentHistory` se ne učitava van pregledača → **potrebni ugovor i specifikacija od BEX-a** |
| **City Express** | Nema javne API dokumentacije; tehnička dokumentacija „na zahtev“ (stranica MIP) | Na zahtev, preko kurira | Bez integracije dok vlasnik ne dobije dokumentaciju |
| **D Express** | Nema javne API dokumentacije (samo posrednici treće strane) | Na zahtev, preko kurira | Bez integracije dok vlasnik ne dobije dokumentaciju |
| **AKS** | Nema javne dokumentacije; opšti uslovi AKS-a navode API integraciju za stalne korisnike (i praćenje) | Na zahtev, preko kurira | Bez integracije dok vlasnik ne dobije dokumentaciju |

Posrednici treće strane (AfterShip, 17TRACK, Track123 i sl.) nisu zvanične integracije kurira i ne koriste se.

**Bloker za stvarnu proveru:** nijedan kurir ne nudi javni pristup bez naloga. Za svaku integraciju vlasnik mora da
pribavi pristupne podatke (Pošta: registracija; BEX: ugovor + API ključ; ostali: dokumentacija i pristup). Bez toga
se adapter ne može stvarno proveriti, pa se ne prikazuje kao gotov.

## 2. Predlog podele FAZE 3

**3a — Zvanična stranica za praćenje (bez naloga).** Za svakog kurira u šifarniku: adresa zvanične stranice za
praćenje (upisuje se samo proverena adresa sa sajta kurira). Desni klik / dugme „Otvori stranicu za praćenje“:
otvara stranicu u pregledaču i kopira broj pošiljke u clipboard (program ne čita stranicu). Adrese su podatak u
bazi i menjaju se u Šifarnici.

**3b — Okvir za provere statusa.**
- Adapter po kuriru (jedan modul po integraciji), ključ adaptera u šifarniku kurira; HTTP preko standardne
  biblioteke Python-a (`urllib`, bez nove zavisnosti, radi na Windows 32-bit).
- Pristupni podaci po kuriru u podešavanjima (lokalna baza; program je za jednog korisnika na jednom računaru).
- „Proveri status kod kurira“ za označene pošiljke (ručno, na klik); pregled rezultata pre upisa: trenutni status,
  status kod kurira, poslednji događaj, mesto i vreme; korisnik bira šta se upisuje. Ručno postavljen status se
  menja samo uz potvrdu. Svaka promena ide u istoriju („izvor: kurir“).
- Greške (nema mreže, pogrešni pristupni podaci, nepoznat broj) prikazuju se jasno, bez promene podataka.

**3c — Adapter Post Express (Pošta Srbije), transakcije 63 i 64.** Predlog mapiranja statusa:
- `UR` (bez oznake povraćaja) → Isporučena; `UR` sa povraćajem (`Retur = D`) ili `VR` → Vraćena;
- `IG` (izgubljena), `NI` (neisporučiva) → Problem sa isporukom;
- ostali (`PR`, `OT`, `IZ`, `PU`, `ND`, `ZI` …) → U transportu; `PR` (primljena) → preuzimanje „Preuzeta“.
- Automatski testovi sa primerima odgovora iz zvanične dokumentacije (samo u testovima). Stvarna provera: sa
  vlasnikovim pristupnim podacima (test server Pošte, pa produkcija).

**3d — Adapter BEX** — tek kada vlasnik dobije API ključ i specifikaciju metode `ShipmentHistory` od BEX-a.

**3e — City Express, D Express, AKS** — tek kada vlasnik dobije zvaničnu dokumentaciju i pristup.

Svaki deo: testovi, dokumentacija, GitHub build, provera na Windows 10 32-bit, kao u ranijim fazama.

## 3. Pitanja za vlasnika

1. Sa kojim kuririma imate ugovor i da li želite da tražite pristup (Pošta: `b2b@posta.rs`; BEX: `api@bex.rs`;
   City Express, D Express, AKS: preko vašeg komercijaliste)? Program će raditi i bez toga (3a i 3b), ali provera
   statusa kod kurira radi tek sa pristupnim podacima.
2. Da li je predlog mapiranja statusa Pošte (3c) prihvatljiv?

## Izvori

- Pošta Srbije, WSP WebAPI: https://www.posta.rs/wsp-help/uvod/uvod.aspx,
  https://www.posta.rs/wsp-help/uvod/registracija-korisnika.aspx, https://www.posta.rs/wsp-help/uvod/transakcija.aspx,
  https://www.posta.rs/wsp-help/transakcije/pojedinacno-pracenje.aspx,
  https://www.posta.rs/wsp-help/transakcije/grupno-pracenje.aspx
- BEX: https://bexexpress.rs/DevDocumentation/
- City Express: https://www.cityexpress.rs/mip
- AKS: https://www.aks.rs/opsti-uslovi/
- D Express: https://www.dexpress.rs/rs/pracenje-posiljaka
