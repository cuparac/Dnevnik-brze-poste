# Izmene po verzijama

Ovaj spisak se prikazuje u programu (*Pomoć → Izmene po verzijama…* i *Pomoć → Proveri ažuriranja…* → „Šta je
novo“) i u opisu izdanja na GitHub-u.
Za svaku novu verziju dodajte odeljak na vrh, u obliku `## X.Y.Z — dd.mm.gggg.`, sa stavkama koje počinju sa `- `.
Izdanje se ne pravi ako za verziju nema odeljka.

## 1.2.18 — 02.01.2027.

- Program se zatvara i kada staru rezervnu kopiju ne može da obriše (npr. drži je antivirus ili OneDrive). Ranije je prozor ostajao
  otvoren, a druga kopija se nije pravila.
- Datum slanja ne može da bude u budućnosti, ni pri unosu ni pri uvozu. Ranije unete pošiljke ostaju kakve jesu.
- Brisanje, provera statusa i reklamacija rade i kada je označeno više od 32.766 pošiljaka.
- Predugačak iznos (preko 999.999.999,99) prijavljuje se kao neispravan, umesto neočekivane greške.

## 1.2.17 — 02.01.2027.

- *Najčešće slani artikli*: kada se u pošiljci promeni spisak artikala (npr. „Lopta, Mreža“ ili „Lopta × 2“), svaki artikal se
  broji posebno, i ako nije na spisku artikala. U verziji 1.2.16 takav spisak se brojao kao jedan artikal.
- Pošiljka koja je isporučena ranije, a tek sada se označava kao preuzeta, dobija datum isporuke kao datum slanja i pri uvozu i u
  prozoru pošiljke. Ranije se prijavljivala greška.
- Uvoz uz „Izmeni postojeće pošiljke“ upozorava kada se menja primalac, a telefon, adresa ili mesto ostaju od ranijeg.
- Program radi i iz foldera sa znakom `%` u nazivu.

## 1.2.16 — 02.01.2027.

- Rezervne kopije rade i u mrežnom folderu i u folderu sa znakom `#` u nazivu. Ranije se takva kopija nije pravila ili nije
  bila dobro proverena.
- Pošiljci koja je na fakturi, isplati otkupa ili reklamaciji ne mogu se promeniti firma i kurir dok se ne ukloni sa dokumenta.
- Uvoz cenovnika: cena sa tri decimale (npr. 412,125 iz formule) više se ne čita kao 412.125 dinara.
- Uvoz pošiljaka: novi primalac ne dobija PIB ranijeg, a ponovljen uvoz istog fajla ne pravi duple pošiljke kada su
  označene kao preuzete bez datuma slanja.
- Kada se već isporučena pošiljka naknadno označi kao preuzeta, datum slanja nije posle datuma isporuke.
- Promena artikla u pošiljci sa jednim paketom vidi se i u izveštaju *Najčešće slani artikli*.
- Skrivene kolone ostaju skrivene i posle promene jezika. Pretraga traži i znakove `%` i `_`.
- Kada starija verzija programa pokuša da otvori noviju bazu, piše jasna poruka umesto tehničke greške.

## 1.2.15 — 29.12.2026.

- Redni broj ide po redu unosa: svaka firma ima svoje brojeve od 1, a kada su izabrane sve firme, broji se redom kroz ceo
  program. Drugi filteri i sortiranje ga ne menjaju, isti je i u PDF i Excel izveštaju. Kada se pošiljka obriše, samo one
  unete posle nje dobijaju broj manji za 1.
- Ažuriranje na Windows-u više ne pravi prečice ponovo, pa ikonica na radnoj površini ostaje gde ste je stavili.

## 1.2.14 — 28.12.2026.

- Redosled po unosu se bira klikom na naslov „Rb.“: strelica ▼ je od najnovije pošiljke, a ▲ od najstarije. Tekst o redosledu
  više nije u donjoj traci.

## 1.2.13 — 26.12.2026.

- *Izveštaji → Najčešće slani artikli…*: koji artikli se najviše šalju, koliko komada i u koliko pošiljaka, i koliko je
  vraćeno. Za firmu i mesec, godinu ili sve godine, uz pretragu, PDF i Excel.
- Artikal se prati po šifri, a ako je nema, po nazivu. Uz pošiljku se pamte i naziv i šifra, pa veza ostaje
  i kada artiklu promenite naziv ili šifru, ili ga obrišete. Ranije pošiljke se vezuju po nazivu.
- Spisak artikala: brisanje više označenih odjednom i dugme „Obriši sve…“.

## 1.2.12 — 26.12.2026.

- Predlozi primalaca, artikala i mesta biraju se i mišem. Pri izmeni pošiljke lista artikala se više ne otvara sama.
- Svaki paket može da ima svoju cenu (kada je nema u cenovniku) i jedan ili više artikala. Ukupna poštarina i dalje može da
  se upiše ručno.
- Za putničku gumu i druge vrste koje nisu pojedinačni paket upisuje se broj komada, a cena iz cenovnika se množi.
- Dugme „Očitaj statuse“: program pita City Express i Post Express za sve pošiljke u toku i pokaže samo šta se promenilo.
- Uvoz artikala, primalaca i pošiljaka je mnogo brži, a traka pokazuje koliko je redova urađeno i procenat.
- Strelica u naslovu kolone i tekst u donjoj traci pokazuju po čemu je tabela poređana i kojim smerom.
- Donja traka je zbijena i bez putanje baze; šta se u njoj vidi i kojim redom birate u *Podešavanja → Donja traka*.
  Redosled se menja i povlačenjem mišem u samoj traci, a može i da se zaključa.
- Datum unosa pošiljke može da se ispravi u *Izmeni*.
- Reklamacija kuriru se zapiše čim je potvrdite; PDF možete da sačuvate ili odštampate i kasnije.
- Mesečni izveštaj prikazuje i broj paketa, a u izvozu je nova kolona „Broj paketa“.
- Ispravljeno rušenje programa kada se prozor zatvori odmah posle kucanja u pretragu.

## 1.2.11 — 24.12.2026.

- Praćenje reklamacija: kada sačuvate ili odštampate reklamaciju kuriru, program je zapiše pod brojem, sa datumom,
  pošiljkama i iznosom. Ako je pošiljka već reklamirana, upozori vas.
- *Finansije → Reklamacije…*: koliko je traženo, priznato, odbijeno i koliko još čeka. Odgovor kurira upisujete za sve
  pošiljke odjednom ili za jednu po jednu, i kada je priznat samo deo iznosa.
- Kada kurir odbije reklamaciju, program pita da li da se poštarina vrati na onoga ko ju je plaćao pre.
- Nova kolona i filter „Reklamacija“, pregledi „Za reklamaciju“ i „Reklamacije bez odgovora“.
- Donja traka pokazuje reklamacije bez odgovora duže od 15 dana (broj dana se menja u Podešavanjima).
- Reklamacije napravljene u ranijim verzijama nisu bile zapisane, pa ih nema na spisku.

## 1.2.10 — 23.12.2026.

- Datum isporuke: kada izaberete „Isporučena“, možete odmah da upišete i kog dana. Ako ga ne izaberete, upisuje se
  današnji. Kasnije se ispravlja u izmeni pošiljke ili u *Promeni status…*, i za više pošiljaka odjednom.
- Provera preko City Express-a i Post Express-a uzima datum isporuke od kurira. Ako pošiljka nije bila označena kao
  preuzeta, od kurira se uzima i datum slanja.
- „Isporučene sa zakašnjenjem“, „Otkup kasni“, reklamacija kuriru i grafikon kašnjenja računaju po datumu isporuke.
- Nova kolona „Datum isporuke“ u tabeli, izveštajima i uvozu iz Excel-a. Za ranije isporučene pošiljke prenet je dan
  kada ste upisali status.

## 1.2.9 — 23.12.2026.

- Pregled pre čuvanja: svaki PDF (izveštaj, mesečni izveštaj, faktura, isplata otkupa, spisak za kurira, reklamacija) se prvo
  prikaže u programu, a u istom prozoru birate *Štampaj…* ili *Sačuvaj PDF…*.
- Kada kurir kasni ili pogreši: označite pošiljke, pa *Pošiljke → Poštarinu snosi kurir…*. Iznos ne morate da brišete:
  ostaje upisan, ali se ne fakturiše i ne ulazi u vaš trošak.
- Novi pregled „Isporučene sa zakašnjenjem“: pošiljke koje su stigle posle roka, da biste i za njih označili da
  poštarinu snosi kurir.
- *Finansije → Reklamacija kuriru…*: PDF spisak označenih pošiljaka čiju poštarinu snosi kurir, za štampu ili slanje.
- *Statistika → Grafikoni…*: poštarina i otkup po mesecima, prosečna poštarina i kašnjenje po kuriru.
- Prozori staju i na male ekrane; „Statistika“ i „Rezervne kopije“ su na njima zbijenije.
- Ažuriranje: posle preuzimanja nove verzije program se sam zatvori i pokrene novu, bez dodatnog pitanja.

## 1.2.8 — 23.12.2026.

- *Pošiljke → Proveri označene kod kurira…*: program pita City Express ili Post Express za sve označene pošiljke
  odjednom i za svaku pokaže status kod kurira i predlog. Štiklirane predloge upisujete jednim klikom.
- Pristup kuriru može da se upiše posebno za svaku firmu (*Datoteka → Podešavanja…*, kartica „API“). Ono što je već
  upisano važi kao zajednički pristup za sve firme.
- Ažuriranje: ako ste preskočili neke verzije, možete da izaberete na koju prelazite. Nude se samo verzije novije od
  vaše, a najnovija je unapred izabrana.
- Prozor za preuzimanje nove verzije reaguje i kada veza zastane.
- Mac: program i u podacima sistema (Finder) prikazuje pravu verziju.

## 1.2.7 — 22.12.2026.

- Provera statusa i za Post Express: ako upišete korisničko ime i lozinku koje Pošta Srbije daje firmama sa ugovorom,
  rade *Proveri kod Post Express-a* i prozor „Statusi kod kurira“. Napravljeno je po zvaničnoj dokumentaciji Pošte,
  ali još nije isprobano sa pravim nalogom.
- *Datoteka → Podešavanja…*: kartica „Kuriri“ je sada „API“. Izaberete kurira i upišete ono što on traži (City
  Express ključ, Post Express korisničko ime i lozinku); čuva se posebno za svakog. Upisan ključ ostaje.

## 1.2.6 — 22.12.2026.

- Automatske kopije: uz poslednjih 7 čuva se i po jedna za svaki od 7 dana i svaku od prethodne 4 nedelje, pa se
  starije kopije ne gube kad se program zatvara više puta dnevno.
- Pre nadogradnje baze program sam napravi kopiju; ako nadogradnja ne uspe, vraća bazu iz nje.
- Prekinuta kopija (pun disk, izvađen USB) više ne ostavlja fajl koji liči na ispravnu kopiju.
- Excel: tekst koji počinje sa „=“ ostaje tekst i ne izvršava se kao formula.
- Ažuriranje se ne preuzima ako GitHub ne pošalje SHA-256 otisak fajla.
- Dok se čeka odgovor City Express-a program se ne zamrzava, a čekanje može da se prekine.

## 1.2.5 — 21.12.2026.

- Provera statusa preko City Express-a: ako u *Datoteka → Podešavanja…* upišete API ključ koji ste dobili od City
  Express-a, u prozoru „Provera statusa kod kurira“ dugme *Proveri kod City Express-a* prikaže poslednji status
  pošiljke i označi predlog. Upisuje se tek kada vi kliknete *Upiši*. Za ostale kurire i bez ključa sve ide kao do sada.
- Uz ključ, dvoklik na broj pošiljke City Express-a (ili desni klik → *Statusi kod kurira…*) otvara prozor sa svim
  statusima pošiljke kod kurira i predlogom statusa, koji se upisuje dugmetom *Upiši predlog*.
- Podešavanja su podeljena na kartice (Opšte, Rezervne kopije, Kuriri, Ažuriranja), pa je prozor manji.

## 1.2.4 — 19.12.2026.

- Pri unosu pošiljke: ako je primalac ranije vraćao pošiljke, ispod imena piše npr. „Ranije vraćeno: 2 od 5
  pošiljaka“. To je samo obaveštenje, pošiljka može da se sačuva kao i do sada.
- Novi pregled „Vraćene bez troška“: vraćene pošiljke za koje trošak povrata još nije upisan.

## 1.2.3 — 19.12.2026.

- Druga rezervna kopija na drugom mestu (USB ili drugi disk): po želji, uključuje se u *Datoteka → Podešavanja…*. Ako
  USB nije priključen pri zatvaranju programa, program to javi.
- Trošak povrata: uz status „Vraćena“ može da se upiše koliko vas je povrat koštao (u prozoru pošiljke ili u *Promeni
  status…*). Zbir je u statistici i izveštajima.
- *Izveštaji → Mesečni izveštaj…*: PDF za izabranu firmu i mesec — pošiljke, poštarina, otkup i povrati po kuriru.
- Prozor Podešavanja može da se pomera (skroluje) ako ne staje na manji ekran.

## 1.2.2 — 19.12.2026.

- Novi pregledi: „Kasne sa isporukom“ (nije isporučeno ni posle 5 dana od slanja) i „Otkup kasni“ (isporučeno, a otkup
  nije isplaćen ni posle 14 dana). Kada nešto kasni, to piše i u donjoj traci. Broj dana se menja u *Datoteka →
  Podešavanja… → Rokovi*.
- *Pošiljke → Predaja kuriru…*: štiklirate šta kurir nosi i sve se odjednom označi kao „Kurir preuzeo“. Uz to i PDF
  spisak za štampu, sa mestom za potpis kurira.
- Pri unosu pošiljke: kada nalepite broj kurira City Express ili Post Express, a izabran je drugi kurir, program ponudi
  da ga promeni jednim klikom.

## 1.2.1 — 19.12.2026.

- Korisničko uputstvo i na engleskom, sa slikama prozora na engleskom. Kada je program na engleskom, *Help → User
  manual* (F1) otvara englesko uputstvo, a na srpskom i dalje srpsko. Spisak izmena ostaje samo na srpskom.

## 1.2.0 — 19.12.2026.

- Engleski jezik: *Datoteka → Podešavanja… → Jezik / Language*. Na engleskom su prozori, meniji, poruke, PDF i Excel
  izveštaji i šabloni. Podrazumevan je srpski. Podaci u bazi se ne menjaju.
- Posle promene jezika (a na Windows-u i svetlog/tamnog izgleda) program ponudi da se sam odmah ponovo pokrene.
- Excel fajlovi napravljeni na jednom jeziku (izvoz, šabloni, cenovnik) uvoze se i kada je program na drugom.
- Korisničko uputstvo i spisak izmena su za sada samo na srpskom. Datumi i iznosi se i na engleskom pišu isto
  (05.12.2026. i 1.234,56).
- Na Mac-u se u filterima vidi ceo tekst „Sve firme“ i „Sve godine“.

## 1.1.9 — 19.12.2026.

- Novi kuriri u spisku: Speedy Express i Pakster, sa zvaničnim stranicama za praćenje. Kurir koga ste već sami
  dodali (i pod sličnim nazivom) se ne dodaje ponovo.

## 1.1.8 — 17.12.2026.

- Program se na računaru pokreće samo jednom: ako je već otvoren, drugo pokretanje to javi i ne otvara se (da dva
  programa ne menjaju istu bazu u isto vreme). Posle ažuriranja nova verzija sačeka da se stara zatvori.
- Novi kuriri u spisku: X Express, GLS, M-ONE i DHL Express, sa zvaničnim stranicama za praćenje. Kurir koga ste
  već sami dodali (i pod sličnim nazivom) se ne dodaje ponovo; „Ostalo“ je uvek poslednje.

## 1.1.7 — 13.12.2026.

- `Ctrl+F` (ili *Prikaz → Pretraga*) vodi pravo u polje za pretragu.
- Nova pošiljka nudi kurira koga ste izabrali za poslednju unetu pošiljku (ranije uvek prvog sa spiska).
- Posle provere statusa kod kurira donja traka kaže koliko je pošiljaka promenjeno.

## 1.1.6 — 13.12.2026.

- Provera statusa kod kurira: kod poslednje pošiljke na spisku dugmad glase *Upiši i zatvori* i *Zatvori bez
  izmene*, i prozor se posle njih zatvara sam (ranije je ostajao otvoren).

## 1.1.5 — 11.12.2026.

- Pri svakom pokretanju program (u pozadini, bez čekanja) proveri da li postoji nova verzija. Ako postoji, nudi
  izbor: ažuriraj odmah, *Podseti me za* 1–30 dana ili *Ne sada* (pita ponovo pri sledećem pokretanju).
- Provera pri pokretanju se isključuje u istom prozoru ili u meniju *Pomoć → Proveravaj ažuriranja pri
  pokretanju*. Bez interneta program ništa ne javlja. Ručna provera (*Pomoć → Proveri ažuriranja…*) ostaje.
- Novi prozor *Datoteka → Podešavanja…* (na Mac-u u meniju programa, ⌘,): izgled i prikaz, automatska rezervna
  kopija i ažuriranja na jednom mestu. Pri zatvaranju sa nesačuvanim izmenama pita *Sačuvaj / Ne čuvaj / Vrati
  se*; dugme *Vrati podrazumevana podešavanja* vraća početne vrednosti.

## 1.1.4 — 10.12.2026.

- *Šifarnici → Cenovnik kurira…*: stavke se dodaju, menjaju i brišu u programu (*Dodaj stavku…*, *Izmeni
  stavku…*, *Obriši stavku*) — paket po težini ili posebna stavka; Excel uvoz ostaje.
- *Vrsta pošiljke* nudi i osnovne vrste (Dokument / koverta, Glomazna pošiljka, Paleta, Putnička guma, Ostalo),
  i kada kurir nema cenovnik; ako za vrstu nema cene, poštarina se unosi ručno.
- Ručno upisana poštarina važi samo za tu pošiljku i program je više ne prepisuje (ni kad dodate paket); pored
  nje piše cena po cenovniku, a dugme *Vrati* je upisuje. Cenovnik se ne menja.

## 1.1.3 — 10.12.2026.
- *Šifarnici → Cenovnik kurira…*: cenovnik se pravi u Excel šablonu programa i uvozi — cene pojedinačnog paketa po
  težini („do X kg“) i posebne stavke sa jedinstvenom cenom (npr. putnička guma).
- Unos pošiljke: novo polje *Vrsta pošiljke* — izaberite *Pojedinačni paket* ili posebnu stavku, a program upiše
  poštarinu iz cenovnika (može se ručno ispraviti). Pošiljka može imati više paketa: upišite težinu svakog
  (*Dodaj paket* ili Enter), ispod spiska je ukupna težina, a poštarina je zbir cena paketa. Pošiljka pamti vrstu i težinu; vide se u
  prozoru *Izmeni* (dvoklik na pošiljku) i u Excel izvozu (kolone *Vrsta pošiljke* i *Težina (kg)*).
- *Ukupna težina* prikazanih pošiljaka u donjoj traci glavnog prozora i na kraju izveštaja (PDF i Excel) — program
  sabira upisane težine paketa. Zbirni
  pregled je preuređen (naziv i vrednost se više ne preklapaju u Excel-u).
- PDF izveštaj: veličina slova i širina kolona prema tekstu — reči i zaglavlja se ne lome, iznosi i datumi su u
  jednom redu; sa manje kolona slova su veća. Excel: širina kolona prema sadržaju.
- *Šifarnici → Artikli…*: spisak artikala (šifra, naziv, težina). Pri unosu pošiljke artikal se bira kucanjem
  šifre ili naziva (tačna šifra + Enter); artikal sa težinom sam doda paket te težine.
- Uvoz primalaca (partnera) i artikala (*Datoteka → Uvoz…* ili *Uvoz iz fajla…* u šifarniku): šablon programa ili
  bilo koji Excel (.xlsx, .xls) ili CSV fajl — program pogodi kolone, a vi ih možete promeniti; pregled svih redova
  pre upisa. Postojeći primaoci se ne dupliraju, već im se popune prazna polja.
- Za pravno lice pojavljuje se polje *PIB*; čuva se kod primaoca i popunjava se samo pri sledećem izboru primaoca.
- Kvačica „Preuzeto“ u tabeli se više ne skida slučajnim klikom; ispravlja se kroz *Izmeni* ili meni *Čeka kurira*.
- *Pomoć → Izmene po verzijama…*: spisak izmena svih verzija, radi i bez interneta.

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
