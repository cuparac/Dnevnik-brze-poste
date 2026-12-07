# Izmene po verzijama

Ovaj spisak se prikazuje u programu (*Pomoć → Proveri ažuriranja…* → „Šta je novo“) i u opisu izdanja na GitHub-u.
Za svaku novu verziju dodajte odeljak na vrh, u obliku `## X.Y.Z — dd.mm.gggg.`, sa stavkama koje počinju sa `- `.
Izdanje se ne pravi ako za verziju nema odeljka.

## 1.1.2 — 07.12.2026.
- Windows instalacija: program se instalira raspakovan u svoj folder, pa se više ne raspakuje pri svakom
  pokretanju — brže se pokreće, antivirus ga ne proverava svaki put iznova i radi kao jedan proces. Ažuriranje
  radi kao i do sada. Portable program ostaje jedan fajl.

## 1.1.1 — 07.12.2026.
- Brže pokretanje: Excel i PDF biblioteke učitavaju se tek pri izvozu, uvozu ili izveštaju, a provera nadogradnje
  baze se preskače kada je baza već na najnovijoj verziji.
- *Rezervne kopije*: novo dugme *Sažmi i proveri bazu…* — provera ispravnosti baze i smanjenje fajla posle brisanja
  mnogo pošiljaka (pre toga se pravi kopija baze).
- Pri zatvaranju program osvežava statistiku baze za brže pretrage.
- Ako se desi neočekivana greška, program je upiše u dnevnik grešaka (`greske.log` pored baze) i ponudi da otvori
  njegov folder. Dnevnik je ograničene veličine i sadrži samo tehnički opis greške.

## 1.0.2 — 07.12.2026.
- Klik na kvačicu „Preuzeto“ u tabeli odmah prikazuje datum slanja (ranije tek posle osvežavanja ili ponovnog
  pokretanja).

## 1.0.1 — 07.12.2026.
- Datum slanja je datum kada je kurir preuzeo pošiljku: pri unosu je prazan, a upisuje se današnji kada se označi
  *Kurir preuzeo* (može se ispraviti ručno). Vraćanje na *Čeka kurira* briše datum slanja. Postojeći datumi ostaju.
- Filteri po datumu i godini, statistika po mesecima i redosled: pošiljka bez datuma slanja računa se po datumu unosa.
- Uvoz iz Excel-a: kolona *Datum slanja* više nije obavezna.
- Polje *Mesto* nudi mesta dok kucate poštanski broj ili naziv („160“ → „16000 Leskovac“): prvo mesta koja ste već
  upisivali, pa poštanske brojeve iz spiska pošta Pošte Srbije.

## 1.0.0 — 06.12.2026.
- Verzija 1.0: završno testiranje svih delova programa i Windows instalacije na Windows 10 32-bit.
- „Šta je novo“ pri proveri ažuriranja prikazuje spisak izmena — i za sve preskočene verzije.
- City Express: za stranicu za praćenje kopira se samo broj posle početka 688001/002/005 (početak se na stranici
  bira iz padajućeg menija); poruka kaže koji početak da izaberete.

## 0.5.1 — 06.12.2026.
- Ako je program otvoren, instalacija i uklanjanje čekaju da ga zatvorite (poruka sa *U redu* / *Otkaži*),
  umesto neuspelog automatskog zatvaranja.

## 0.5.0 — 06.12.2026.
- Instalacija za Windows 32-bit, 64-bit i ARM64: bez administratorskih prava, prečice u meniju Start i na radnoj
  površini, uklanjanje kroz *Podešavanja → Aplikacije* (baza se ne briše). Portable programi ostaju.
- Instalirana verzija se ažurira iz programa: *Preuzmi i instaliraj* — nova verzija se instalira sama i pokreće.

## 0.4.8 — 06.12.2026.
- Vraćanje baze iz kopije vraća samo podatke: podešavanja programa i evidencija kopija ostaju.
- Mala sličica kalendara pored polja *Od* i *Do*.
- Statistika, PDF izveštaj, Excel izvoz i rezervne kopije su samo u meniju (manje dugmadi u glavnom prozoru).

## 0.4.7 — 06.12.2026.
- Pretraga bez obzira na kvačice: „sabac“ nalazi „Šabac“, „djordje“ nalazi „Đorđe“.
- Kalendar za filtere *Od* i *Do*; jasniji nazivi filtera fakturisanja i isplate otkupa.
- Posle PDF i Excel izveštaja program pita da li da otvori fajl.
- *Provera statusa kod kurira*: dugme *Kopiraj broj*.
- *O programu*: klik na putanju otvara folder baze, odnosno rezervnih kopija.
- Širina kolone „Sve“ se pamti; vraćanje baze ne menja evidenciju kopija.

## 0.4.6 — 06.12.2026.
- Kontakt autora (e-mail) u prozoru *O programu* i u uputstvu.

## 0.4.5 — 06.12.2026.
- Program pamti širinu kolona; desni klik na naslove → „Podrazumevana širina kolona“.

## 0.4.4 — 06.12.2026.
- Uz kućice i dve ili više oznaka, klik pored kućice i strelice ne poništavaju oznake.
- Program pamti veličinu, položaj i uvećanje glavnog prozora.

## 0.4.3 — 06.12.2026.
- Kućice za označavanje pošiljaka i prikaz po stranama (meni *Prikaz*).
- Pri ažuriranju se stara verzija briše sa diska; prozor preuzimanja stalne veličine.
