# FAZA 3 — Kurirske integracije (✅ ZAVRŠENA 2026-12-06, v0.3.1)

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

## 4. Odluka vlasnika (2026-12-05)

Vlasnik trenutno nema API pristup ni kod jednog kurira i ne želi da ga traži samo zbog programa: „ako baš mora API
ključ, onda ne mora“. Počinju delovi **3a i 3b**. Delovi 3c–3e (adapteri) čekaju dok vlasnik ne dobije pristup.

**„Rešenja preko drugih“ — šta je provereno i zašto se ne koristi:**
- Servisi treće strane koji prate pošiljke više kurira (AfterShip, 17TRACK, Track123 i sl.) nisu zvanične
  integracije kurira, a i oni traže svoj nalog/API ključ (uglavnom plaćen). Pravilo 16 dozvoljava samo zvaničnu,
  dokumentovanu integraciju.
- Automatsko čitanje stranica za praćenje (popunjavanje forme programom) nije dozvoljeno (pravilo 16: bez
  zaobilaženja zaštita). Stranica Pošte je zaštićena reCAPTCHA-om; City Express i ostali rezultate učitavaju
  skriptama koje nisu javni interfejs.
- Nijedan sajt ne objavljuje link sa brojem pošiljke (proveren HTML formi: City Express — htmx fragment, BEX —
  JavaScript aplikacija, Pošta — ASP.NET postback sa reCAPTCHA, D Express — POST forma, AKS — JavaScript), pa
  program ne može da otvori stranicu sa već upisanim brojem.

**Dopuna (2026-12-06) — besplatni API servisi treće strane, provereno na zvaničnim stranicama:**
- **17TRACK** (api.17track.net): pokriva City Express (šifra 101084), BEX (100666) i Poštu Srbije (19091); D Express
  i AKS nisu na spisku (proveren ceo spisak, 3.631 kurir). Od 7. 1. 2026. novi nalog dobija **jednokratno 200**
  besplatnih brojeva (mesečnih 100 više nema); posle toga plaćeno (oko 119 USD za 5.000 brojeva godišnje).
- **Ship24**: besplatno 10 pošiljaka mesečno (ili 100 poziva); od naših kurira potvrđena samo Pošta Srbije.
- **AfterShip**: API tek u plaćenim paketima. **TrackingMore**, **Track123**: besplatni nivo bez potvrđenog API-ja.
- Nijedan nije trajno besplatan za redovan rad, nijedan ne pokriva D Express i AKS, a podaci dolaze od posrednika
  (nisu zvanična integracija kurira — korišćenje traži izmenu pravila 16 uz saglasnost vlasnika).

**Odluka vlasnika (2026-12-06): ostaje bez API-ja** — ni zvanični API kurira ni servisi treće strane; pravilo 16 se ne menja.

Zato je rešenje bez API-ja: program otvara zvaničnu stranicu i kopira broj, korisnik nalepi broj (Ctrl+V), pogleda
status i upiše ga u programu — sa pregledom svih označenih pošiljaka redom (3b).

## 5. Urađeno: 3a i 3b (verzija 0.3.0)

### 3a — Zvanična stranica za praćenje
- Kurirske službe imaju novo polje **„Stranica za praćenje“** (Šifarnici → Kurirske službe; kolona u spisku i polje
  u formi; adresa mora početi sa `https://` ili `http://`). Migracija `0007` upisuje zvanične adrese (samo gde je
  polje prazno): City Express `https://www.cityexpress.rs/pracenje-posiljke`, BEX `https://bexexpress.rs/pracenje-posiljke`,
  Post Express `https://www.posta.rs/lat/alati/pracenje-posiljke.aspx`, D Express
  `https://www.dexpress.rs/rs/pracenje-posiljaka`, AKS `https://www.aks.rs/pracenje-posiljke/`. „Ostalo“ nema adresu.
- **Pošiljke → „Otvori stranicu za praćenje“** (i desni klik na pošiljku): kopira broj pošiljke bez razmaka i kosih
  crta (City Express polje prima samo cifre) i otvara stranicu u podrazumevanom pregledaču. Ako kurir nema adresu ili
  pošiljka nema broj — jasna poruka.
- Usput (sa zvanične stranice D Express-a, polje za praćenje): primer broja D Express `CE0000172147` upisan je kao
  pomoć pri unosu (samo ako primer nije zadat); pravilo dužine se ne uvodi.

### 3b — Provera statusa kod kurira (na zahtev, bez API-ja)
- **Pošiljke → „Provera statusa kod kurira…“** (i desni klik) za jednu ili više označenih pošiljaka (npr. filter
  „U transportu“ → označiti sve). Prozor prikazuje spisak; za izabranu pošiljku broj se odmah kopira, dugme
  „Otvori stranicu za praćenje“ otvara stranicu kurira. Korisnik označi „Kurir preuzeo“ i status isporuke koji vidi
  na stranici → **„Upiši i sledeća“** (ili „Sledeća bez izmene“); prelaskom na sledeću pošiljku kopira se njen broj,
  pa je na već otvorenoj stranici dovoljno Ctrl+V.
- Promene idu u istoriju pošiljke sa izvorom **„Provera statusa kod kurira“**; bez promene nema upisa. Status se
  menja samo kada ga korisnik upiše (ništa se ne menja automatski).
- Program ne šalje nikakve zahteve kuririma; nema mrežnog koda.

### Testovi
- `tests/test_status_check.py` (4): adrese iz migracije, provera i izmena adrese, pošiljke za proveru (redosled,
  obrisane se preskaču, broj za stranicu, poruke), upis sa izvorom u istoriji (i bez upisa kada je sve isto).
- `tests/test_ui.py` (+6): otvaranje stranice i kopiranje broja (pregledač zamenjen u testu), poruka bez broja,
  prolazak kroz pošiljke u prozoru provere (kopiranje, upis, sledeća, kraj spiska, istorija), poziv iz glavnog
  prozora sa osvežavanjem tabele, kurir bez stranice i prazan spisak, polje u formi kurira.
- Izmenjeni postojeći testovi zbog migracije `0007` (verzija šeme, primer D Express-a, simulacija stare kopije).
- Ukupno **173 testa prolaze**. Lokalni macOS build: dijagnostika zapakovanog programa prošla. Nadogradnja kopije
  stvarne baze sa 50.000 zapisa (šema 0006 → 0007): 0,01 s, integritet u redu, adrese upisane.
- GitHub izdanje `v0.3.0` (run 47580313014): 173/173 i dijagnostika uspešni na sve 4 platforme.
- Pravo otvaranje pregledača se u automatskim testovima ne izvodi (zamenjeno); proverava ga vlasnik na Windows-u.

### Provera za vlasnika (Windows 10 32-bit, verzija 0.3.0)
1. Šifarnici → Kurirske službe: kolona „Stranica za praćenje“ popunjena za City Express, BEX, Post Express,
   D Express i AKS.
2. Desni klik na pošiljku sa brojem → „Otvori stranicu za praćenje“: otvara se stranica kurira; u polje za broj
   Ctrl+V → broj je tu i stranica pokazuje status.
3. Označiti nekoliko pošiljaka → „Provera statusa kod kurira…“: za svaku Ctrl+V na stranici, označiti status →
   „Upiši i sledeća“; zatvoriti prozor — tabela pokazuje nove statuse; „Istorija pošiljke“ pokazuje izvor
   „Provera statusa kod kurira“.
4. Pošiljka bez broja ili kurir „Ostalo“: poruka umesto otvaranja stranice.

## 6. Ispravka 0.3.1 — greška clipboard-a u prozoru provere (korak 3)

**Prijava vlasnika (v0.3.0, Windows 10 32-bit, virtuelna mašina):** koraci 1, 2 i 4 prošli. U koraku 3, pri otvaranju
prozora „Provera statusa kod kurira“ i posle „Upiši i sledeća“, pojavljuje se greška „Failed to put data on the
clipboard (error -2147221040: OpenClipboard Failed)“; posle „OK“ program nastavlja. Dijagnostika prošla
(`docs/rezultati/dijagnostika-windows10-32bit-v0.3.0.txt`).

**Uzrok:** prozor je broj pošiljke kopirao **dvaput zaredom** — `select()` označava red u spisku, a to šalje događaj
izbora koji je ponovo pozivao `select()`. Na Windows-u clipboard posle upisa kratko drži drugi program (u virtuelnoj
mašini deljenje clipboard-a sa računarom domaćinom), pa drugi pokušaj ne uspeva, a wx tada prikazuje prozor sa
greškom. Upis statusa nije zavisio od clipboard-a: status se upisivao pre prelaska na sledeću pošiljku.

**Ispravka (`ui/status_check.py`, `ui/main_window.py`):**
- Broj se kopira **jednom** po pošiljci (događaj izbora se zanemaruje kada je red već izabran).
- Kopiranje pokušava do 5 puta (60 ms razmaka) ako je clipboard zauzet; wx poruke o grešci su isključene.
- Ako clipboard ostane zauzet: bez prozora sa greškom — u prozoru provere i u statusnoj traci piše „Clipboard je
  zauzet, broj nije kopiran — prepišite ga ručno: …“; stranica se ipak otvara, upis radi.
- Isto važi i za „Kopiraj broj pošiljke“ u glavnom prozoru.

**Testovi (+3, ukupno 176):** jedno kopiranje po pošiljci (pri otvaranju, posle „Upiši i sledeća“, klik na red);
zauzet clipboard — ponovni pokušaji i isključene wx poruke; trajno zauzet clipboard — poruka sa brojem, bez prozora
sa greškom, stranica se otvara, upis radi. Proba je pokazala dvostruko kopiranje u 0.3.0 i jedno posle ispravke.
Lokalni macOS build i dijagnostika prošli. GitHub izdanje `v0.3.1` (run 47582974764): 176/176 i dijagnostika
uspešni na sve 4 platforme.

## 7. Kraj FAZE 3 (2026-12-06)

Vlasnik je na v0.3.1 (Windows 10 32-bit, virtuelna mašina) potvrdio da sva 4 koraka rade, uključujući korak 3 bez
greške clipboard-a. **FAZA 3 je završena** sa delovima 3a i 3b. Adapteri 3c–3e nisu rađeni jer program po odluci
vlasnika ostaje bez API-ja; mogu se dodati kasnije samo uz zvanični pristup kod kurira.
Završno: 176 testova, GitHub izdanje `v0.3.1` uspešno na sve 4 platforme (Windows x86 179 MB).
Poznata ograničenja: status se upisuje ručno (program ne čita stranice kurira); nijedan sajt ne prima broj u adresi,
pa se broj nalepi na stranici (Ctrl+V).

## Izvori

- Pošta Srbije, WSP WebAPI: https://www.posta.rs/wsp-help/uvod/uvod.aspx,
  https://www.posta.rs/wsp-help/uvod/registracija-korisnika.aspx, https://www.posta.rs/wsp-help/uvod/transakcija.aspx,
  https://www.posta.rs/wsp-help/transakcije/pojedinacno-pracenje.aspx,
  https://www.posta.rs/wsp-help/transakcije/grupno-pracenje.aspx
- BEX: https://bexexpress.rs/DevDocumentation/
- City Express: https://www.cityexpress.rs/mip
- AKS: https://www.aks.rs/opsti-uslovi/
- D Express: https://www.dexpress.rs/rs/pracenje-posiljaka
- Stranice za praćenje (provereno 2026-12-05): https://www.cityexpress.rs/pracenje-posiljke,
  https://bexexpress.rs/pracenje-posiljke, https://www.posta.rs/lat/alati/pracenje-posiljke.aspx,
  https://www.dexpress.rs/rs/pracenje-posiljaka, https://www.aks.rs/pracenje-posiljke/
