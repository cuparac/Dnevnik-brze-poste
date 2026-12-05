# 07 — Rezultati FAZE 1 (osnovna aplikacija)

_Datum: 2026-12-05. Verzija 0.1.0. Razvojni računar: Mac Apple Silicon, Python 3.15.2._

## Šta je urađeno

| Oblast | Funkcionalnosti |
|---|---|
| Glavni prozor | Meni (Datoteka, Pošiljke, Šifarnici, Izveštaji), dugmad za radnje, dva reda filtera, tabela, statusna traka sa zbirovima |
| Firme | Nova, izmena, arhiviranje i vraćanje iz arhive (Šifarnici → Firme). Arhivirana firma se ne nudi za nove pošiljke; njene pošiljke ostaju vidljive i mogu se menjati. Aktivna firma se pamti između pokretanja |
| Primaoci | Novi primalac se automatski čuva pri unosu pošiljke. Dok se kuca ime, ispod polja se nude raniji primaoci (pretraga po imenu/nazivu, telefonu bez obzira na razmake, PIB-u); strelice + Enter ili klik popunjavaju telefon, vrstu, adresu i mesto. Isto ime sa drugim telefonom se ne spaja. Šifarnici → Primaoci: pretraga, novi, izmena, pošiljke primaoca |
| Kurirske službe | Šifarnici → Kurirske službe: nova, izmena, početci broja, oblik broja (`#` = cifra), najmanja/najveća dužina, samo cifre, aktivna. Pravila su u bazi, ne u kodu |
| City Express | Oblik `### ###/########`, početci 688001/688002/688005 (iz specifikacije i od vlasnika). U formi se bira početak, kuca se 8 cifara; čuva se kao `688 001/12345678` |
| Pošiljke | Nova, izmena (dvoklik, Enter ili dugme), kopiranje (novi datum, bez broja, početni statusi), brisanje uz potvrdu (zapis ostaje u bazi označen kao obrisan). Nova polja: vrsta primaoca, adresa (padajuća lista ranijih adresa), mesto, napomena |
| Automatsko čuvanje | Svaka potvrđena forma i svaka promena statusa se odmah upisuje u bazu. Zatvaranje forme sa nesačuvanim unosom traži potvrdu |
| Statusi | Preuzimanje (Čeka kurira / Kurir preuzeo) — kvačica u tabeli; isporuka (U transportu, Isporučena, Vraćena, Problem). Grupna promena za označene pošiljke uz potvrdu. Svaka promena se upisuje u istoriju (vreme, prethodni, novi, izvor „Ručno“) |
| Filteri | Firma, godina, od–do datum, kurir, preuzimanje, isporuka (i „Nisu isporučene“), ko plaća, sa/bez otkupa, pretraga (primalac, telefon, adresa, mesto, artikal, napomena, broj bez obzira na razmake). Pregledi: Sve pošiljke, Čekaju preuzimanje, U transportu, Nisu isporučene. „Poništi filtere“ |
| Tabela | Nove kolone (vrsta primaoca, adresa, mesto, napomena), kvačica „Preuzeto“, izbor vidljivih kolona desnim klikom na zaglavlje (pamti se), kopiranje broja pošiljke (Ctrl+C ili meni), meni na desni klik |
| Datum | Svuda dan.mesec.godina; dok se kucaju cifre program sam dodaje tačke (`05122026` → `05.12.2026.`); dugme „Kalendar…“ |
| Pretraga | Velika i mala slova se ne razlikuju ni za č ć š ž đ („šabac“ nalazi „Šabac“) |
| Baza | Migracija `0003` (primaoci, istorija statusa, podešavanja, pravila kurira, nova polja). Postojeća baza iz 0.0.x se nadograđuje sama: primaoci se prave iz ranijih pošiljaka (ime + telefon), City Express brojevi sa 14 cifara dobijaju oblik |

## Dopuna posle provere 0.1.0 (lokalno, nije poslato na GitHub)

Vlasnik je proverio 0.1.0 na stvarnom Windows 10 32-bit: radi, dijagnostika sve prošla, 177 MB (`docs/rezultati/dijagnostika-windows10-32bit-v0.1.0.txt`). Filter i pretraga u 50.000 zapisa: 0,47 s (u 0.0.1 0,15 s — sporije zbog pretrage koja ne razlikuje velika i mala slova za č ć š ž đ; i dalje brzo).

### Veličina prozora i manji monitori

Prozori nisu fiksne veličine — svi menjaju veličinu mišem i prilagođavaju se ekranu:
- **Glavni prozor** traži 1320×800, ali nikad veći od radne površine ekrana; ako ekran nije dovoljan, otvara se preko celog ekrana. Najmanja veličina 760×500. Na užem prozoru dugmad i filteri prelaze u sledeći red umesto da se izgube desno (provereno na širinama 1366, 1024 i 800).
- **Forme** (pošiljka, primalac, firma, kurir) su visoke koliko treba, ali ne više od ekrana; ako ne staju, polja se skroluju, a dugmad „Sačuvaj/Otkaži“ ostaju uvek vidljiva na dnu.
- **Šifarnici i liste** (firme, kuriri, primaoci, istorija) otvaraju se u željenoj veličini, ali ne većoj od ekrana.
- Veličine su u logičkim pikselima: uz uvećanje ekrana u Windows-u (125 %, 150 %) prozori se uvećavaju srazmerno. Podešavanje uvećanja nije menjano.

### Oblici brojeva pošiljaka kurirskih službi

Proverene zvanične stranice za praćenje pošiljke (2026-12-05). Pravilo se uvodi samo kada ga kurir zvanično navodi; inače se samo prikazuje primer broja kao pomoć u formi.

| Kurir | Šta je zvanično objavljeno | U programu |
|---|---|---|
| City Express | početci 688001/688002/688005 (vlasnik), oblik iz specifikacije | oblik `### ###/########`, primer `688 001/12345678` |
| BEX | primer broja `206897445` na stranici za praćenje (bexexpress.rs); pravilo dužine nije objavljeno | primer `206897445`, bez pravila |
| Post Express (Pošta Srbije) | broj Post Express pošiljke počinje sa `PE` (posta.rs, praćenje pošiljke); dužina nije objavljena | početak `PE` (obavezan), primer `PE123456789RS` (uobičajen međunarodni oblik UPU S10 — na posta.rs nije naveden kao pravilo) |
| D Express | polje „Kod pošiljke“ (dexpress.rs), bez opisa oblika | bez pravila i bez primera |
| AKS | bez opisa oblika na sajtu | bez pravila i bez primera |

- Slova u broju se čuvaju kao velika (`pe123…` → `PE123…`).
- Primer se menja u Šifarnici → Kurirske službe (novo polje „Primer broja“, nova kolona u listi). Program ne dozvoljava primer koji ne prolazi pravila tog kurira.
- U formi pošiljke prazno polje broja pokazuje pomoć, npr. City Express „ostatak broja (8 cifara), npr. 12345678“, Post Express „ostatak broja, npr. 123456789RS“, BEX „npr. 206897445“.
- Ako se pokaže da neki Post Express broj ne počinje sa `PE`, početak se briše u Šifarnici → Kurirske službe, bez izmene programa.
- Migracija `0004`: dodaje kolonu `courier.example`; primere upisuje samo gde su prazni, a `PE` samo ako Post Express još nema početke (ručne izmene se ne gaze).

## Testovi

- **pytest: 106 testova, svi prolaze** (macOS arm64). Novi testovi: `tests/test_phase1_services.py` (firme, primaoci, kuriri i pravila broja, izmena/kopija/brisanje, statusi i istorija, kombinovani filteri, podešavanja), `tests/test_ui.py` (forme, predlozi primalaca, tačke u datumu, pitanje pri zatvaranju forme, izmena/kopija/brisanje kroz glavni prozor, kvačica i grupni status, pregledi, vidljive kolone, šifarnici), `tests/test_database.py` (nadogradnja baze).
- **Dijagnostika** (iz izvornog koda i iz zapakovane macOS aplikacije): sve provere prošle.
- **Zapakovana macOS aplikacija:** pokrenuta normalno, napravila bazu verzije `0003` sa City Express pravilima.
- **Nadogradnja stvarne baze** sa Windows testa (50.000 zapisa, verzija 0002 → 0003): 0,23 s, integritet u redu, svi zapisi povezani sa primaocima.
- Pretraga u 50.000 zapisa: oko 0,1 s (Mac).
- Prozori pregledani na ekranu (macOS): glavni prozor, forma sa predlozima primalaca i automatskim tačkama u datumu.
- **GitHub build (izdanje `v0.1.0`):** 106/106 testova i dijagnostika prošli na Windows x86 (32-bitni proces na 64-bitnom Windows-u, 178 MB), Windows x64 (272 MB), macOS Intel (324 MB) i macOS arm64 (364 MB).
- **Stvarni Windows 10 32-bit (0.1.0):** vlasnik potvrdio da radi; dijagnostika sve prošla, 177 MB.
- **Posle dopune: pytest 113 testova, svi prolaze** (novi: primeri brojeva iz migracije, Post Express `PE`, provera primera, pomoć u formi, polje i kolona „Primer broja“, skrolovanje forme na niskom ekranu, prelamanje dugmadi na uskom prozoru). Dijagnostika iz izvornog koda prošla.

## Poznata ograničenja

| # | Ograničenje | Predlog |
|---|---|---|
| 1 | Memorija dijagnostike na Mac-u porasla sa ~470 na ~523 MB (četiri nove kolone u svakom redu tabele) | Na Windows 10 32-bit je u 0.0.1 bilo 173 MB; stvarni broj daje sledeća dijagnostika |
| 2 | Obrisane pošiljke ostaju u bazi, ali nema prozora za njihovo vraćanje | Po potrebi u kasnijoj fazi |
| 3 | Dužina City Express broja (8 cifara posle početka) uzeta je iz primera u specifikaciji | Vlasnik potvrđuje; menja se u Šifarnici → Kurirske službe bez izmene koda |
| 4 | Izvoz primalaca, finansijski statusi i pregledi | FAZA 2 |
| 5 | Redosled kolona se može menjati prevlačenjem, ali se ne pamti između pokretanja (vidljivost se pamti) | Po potrebi |

## Provera za vlasnika (Windows 10 32-bit, verzija 0.1.0)

1. Pokrenuti novi `.exe` — postojeća baza iz 0.0.2 treba da se otvori sa svim pošiljkama.
2. Šifarnici → Firme: izmeniti firmu; arhivirati jednu pa je vratiti.
3. Nova pošiljka: datum ukucati samo ciframa (npr. `07122026`); kod primaoca otkucati prva slova ranijeg primaoca i izabrati ga strelicom + Enter; proveriti da su telefon i adresa popunjeni.
4. City Express: izabrati početak, ukucati 8 cifara, sačuvati; u tabeli broj treba da bude `688 00X/XXXXXXXX`.
5. Izmeniti pošiljku (dvoklik), kopirati je (dugme „Kopiraj pošiljku“), obrisati kopiju.
6. Kliknuti kvačicu „Preuzeto“; označiti više pošiljaka i „Promeni status…“; otvoriti „Istorija statusa“.
7. Probati filtere (kurir, isporuka, od–do) i preglede; „Poništi filtere“.
8. Desni klik na zaglavlje tabele: sakriti kolonu; zatvoriti i ponovo otvoriti program — kolona ostaje sakrivena, aktivna firma ostaje izabrana.
9. Pokrenuti `pokreni-dijagnostiku.bat` i poslati `dijagnostika.txt`.
