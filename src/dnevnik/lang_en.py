"""Engleski prevodi: srpski tekst iz koda → engleski ({0}, {1}… su vrednosti koje program upisuje)."""

EN = {
    "Baza podataka ne može da se otvori:\n{0}\n\n{1}":
        "The database cannot be opened:\n{0}\n\n{1}",
    "Datum unesite kao dan.mesec.godina, npr. 05.12.2026.":
        "Enter the date as day.month.year, e.g. 05.12.2026.",
    "Godinu unesite sa 4 cifre (npr. 2026) ili sa 2 cifre (npr. 26).":
        "Enter the year with 4 digits (e.g. 2026) or 2 digits (e.g. 26).",
    "Datum {0:02d}.{1:02d}.{2}. ne postoji.":
        "The date {0:02d}.{1:02d}.{2}. does not exist.",
    "Pošiljalac":
        "Sender",
    "Primalac":
        "Recipient",
    "U transportu":
        "In transit",
    "Isporučena":
        "Delivered",
    "Vraćena":
        "Returned",
    "Problem sa isporukom":
        "Delivery problem",
    "Čeka kurira":
        "Waiting for courier",
    "Kurir preuzeo":
        "Picked up",
    "Fizičko lice":
        "Individual",
    "Pravno lice":
        "Legal entity",
    "Nije fakturisano":
        "Not invoiced",
    "Delimično fakturisano":
        "Partly invoiced",
    "Fakturisano":
        "Invoiced",
    "Nije isplaćen":
        "Not paid out",
    "Delimično isplaćen":
        "Partly paid out",
    "Isplaćen":
        "Paid out",
    "otkup":
        "COD amount",
    "Preuzimanje":
        "Pickup",
    "Isporuka":
        "Delivery",
    "Fakturisanje":
        "Invoicing",
    "Isplata otkupa":
        "COD payout",
    "Brisanje":
        "Deletion",
    "Aktivna":
        "Active",
    "Obrisana":
        "Deleted",
    "Nadogradnja baze nije uspela: neispravne veze u tabelama ({0}).":
        "The database upgrade failed: invalid links in tables ({0}).",
    "Opis greške je upisan u dnevnik grešaka:\n{0}":
        "The error description was written to the error log:\n{0}",
    "Opis greške nije mogao da se upiše.":
        "The error description could not be written.",
    "Desila se neočekivana greška ({0}).\n\n{1}\n\nSačuvajte izmene koje radite i, ako se greška ponavlja, ponovo pokrenite program. Ako želite da prijavite grešku, pošaljite fajl greske.log na {2} (sadrži samo tehnički opis greške).":
        "An unexpected error occurred ({0}).\n\n{1}\n\nSave the changes you are working on and, if the error keeps happening, restart the program. If you want to report the error, send the file greske.log to {2} (it contains only a technical description of the error).",
    "{0} — greška":
        "{0} — error",
    "Otvori folder":
        "Open folder",
    "Zatvori":
        "Close",
    "Iznos nije unet.":
        "No amount entered.",
    "Neispravan iznos: {0!r}":
        "Invalid amount: {0!r}",
    "Nepodržan tip iznosa: {0}":
        "Unsupported amount type: {0}",
    "Neispravan iznos.":
        "Invalid amount.",
    "Novo":
        "New",
    "Izmena":
        "Change",
    "Bez izmene":
        "No change",
    "Greška":
        "Error",
    "Šifra":
        "Code",
    "Šifra artikla (jedinstvena). Po njoj se artikal bira pri unosu pošiljke.":
        "Article code (unique). It is used to choose the article when entering a shipment.",
    "Naziv":
        "Name",
    "Naziv artikla; upisuje se u polje Artikal pošiljke.":
        "Article name; it is written to the shipment's Article field.",
    "Težina (kg)":
        "Weight (kg)",
    "Nije obavezno. Težina u kg (npr. 2,5); ako je upisana, izbor artikla doda paket te težine.":
        "Optional. Weight in kg (e.g. 2,5); if entered, choosing the article adds a package of that weight.",
    "Šifra artikla je obavezna.":
        "The article code is required.",
    "Šifra artikla može imati najviše 50 znakova.":
        "The article code can have at most 50 characters.",
    "Naziv artikla je obavezan.":
        "The article name is required.",
    "Naziv artikla može imati najviše 200 znakova.":
        "The article name can have at most 200 characters.",
    "Težina: {0}":
        "Weight: {0}",
    "Artikal sa šifrom „{0}“ već postoji.":
        "An article with the code “{0}” already exists.",
    "Artikal ne postoji.":
        "The article does not exist.",
    "šifra se ponavlja u fajlu":
        "the code is repeated in the file",
    "naziv/težina se menja prema fajlu":
        "name/weight will be changed to match the file",
    "Artikli":
        "Articles",
    "Uvoz artikala — uputstvo":
        "Article import — instructions",
    "Popunite list „Artikli“ od drugog reda, jedan artikal u redu. Kolone sa * su obavezne.":
        "Fill in the “Articles” sheet from the second row, one article per row. Columns marked * are required.",
    "Može se uvesti i drugi Excel (.xlsx, .xls) ili CSV fajl: posle izbora fajla birate koja kolona fajla je šifra, naziv i težina.":
        "You can also import another Excel (.xlsx, .xls) or CSV file: after choosing the file you select which file column is the code, name and weight.",
    "Artikal čija šifra već postoji dobija naziv i težinu iz fajla.":
        "An article whose code already exists gets its name and weight from the file.",
    "Ručna kopija":
        "Manual backup",
    "Automatska kopija":
        "Automatic backup",
    "Kopija pre vraćanja":
        "Backup before restore",
    "Vraćanje baze":
        "Database restore",
    "Kopija pre sažimanja":
        "Backup before compacting",
    "Sažimanje i provera":
        "Compact and check",
    "Baza ne postoji: {0}":
        "The database does not exist: {0}",
    "Folder za rezervnu kopiju ne postoji: {0}":
        "The backup folder does not exist: {0}",
    "Provera integriteta rezervne kopije nije uspela; kopija je obrisana.":
        "The integrity check of the backup failed; the backup was deleted.",
    "Broj automatskih kopija koje se čuvaju mora biti između 1 i 100.":
        "The number of automatic backups to keep must be between 1 and 100.",
    "Folder za automatsku kopiju nije dostupan: {0}\n{1}":
        "The automatic backup folder is not available: {0}\n{1}",
    "provera ispravnosti nije prošla, baza nije menjana":
        "the integrity check failed, the database was not changed",
    "Provera ispravnosti baze nije prošla — baza nije menjana. Vratite bazu iz poslednje ispravne rezervne kopije (Vrati bazu iz kopije…).":
        "The database integrity check failed — the database was not changed. Restore the database from the last good backup (Restore database from backup…).",
    "Folder za kopiju pre sažimanja nije dostupan: {0}\n{1}":
        "The folder for the backup before compacting is not available: {0}\n{1}",
    "Sažimanje baze nije uspelo (baza nije menjana): {0}":
        "Compacting the database failed (the database was not changed): {0}",
    "provera posle sažimanja nije prošla":
        "the check after compacting failed",
    "Provera posle sažimanja nije prošla. Vratite bazu iz kopije:\n{0}":
        "The check after compacting failed. Restore the database from the backup:\n{0}",
    "baza je ispravna; veličina pre {0} B, posle {1} B":
        "the database is OK; size before {0} B, after {1} B",
    "Fajl ne postoji: {0}":
        "The file does not exist: {0}",
    "Izabrani fajl je oštećen (provera integriteta nije prošla).":
        "The selected file is damaged (the integrity check failed).",
    "Izabrani fajl nije baza programa Dnevnik brze pošte.":
        "The selected file is not a Dnevnik brze pošte database.",
    "Izabrani fajl nije SQLite baza: {0}":
        "The selected file is not an SQLite database: {0}",
    "U izabranom fajlu nije upisana verzija baze.":
        "The selected file has no database version recorded.",
    "Kopija je napravljena novijom verzijom programa; prvo instalirajte noviju verziju.":
        "The backup was made with a newer version of the program; install the newer version first.",
    "Izabrani fajl je trenutna baza programa.":
        "The selected file is the program's current database.",
    "Vraćanje nije uspelo, baza je ostala kakva je bila: {0}":
        "The restore failed, the database was left as it was: {0}",
    "verzija baze u kopiji: {0}":
        "database version in the backup: {0}",
    "Naziv firme je obavezan.":
        "The company name is required.",
    "PIB mora imati tačno 9 cifara.":
        "PIB must have exactly 9 digits.",
    "Matični broj mora imati tačno 8 cifara.":
        "The registration number must have exactly 8 digits.",
    "E-mail adresa nije ispravna.":
        "The e-mail address is not valid.",
    "Firma ne postoji.":
        "The company does not exist.",
    "{0} mora biti pozitivan ceo broj.":
        "{0} must be a positive whole number.",
    "Naziv kurirske službe je obavezan.":
        "The courier name is required.",
    "Kurirska služba „{0}“ već postoji.":
        "The courier “{0}” already exists.",
    "Oblik broja sme da sadrži samo # (cifra), razmak, /, - i tačku, i bar jedan #.":
        "The number format may contain only # (digit), space, /, - and a dot, and at least one #.",
    "Početak „{0}“ mora sadržati samo cifre kada je zadat oblik broja.":
        "The prefix “{0}” must contain only digits when a number format is set.",
    "Početak „{0}“ je duži od broja cifara u obliku.":
        "The prefix “{0}” is longer than the number of digits in the format.",
    "Najmanja dužina":
        "Minimum length",
    "Najveća dužina":
        "Maximum length",
    "Najmanja dužina ne može biti veća od najveće.":
        "The minimum length cannot be greater than the maximum length.",
    "Primer broja ne odgovara pravilima: ":
        "The sample number does not match the rules: ",
    "Stranica za praćenje mora biti adresa koja počinje sa https:// (ili http://), bez razmaka.":
        "The tracking page must be an address that starts with https:// (or http://), without spaces.",
    "Kurirska služba ne postoji.":
        "The courier does not exist.",
    "Rb.":
        "No.",
    "Kreirano":
        "Created",
    "Datum slanja":
        "Ship date",
    "Firma":
        "Company",
    "Kurir":
        "Courier",
    "Vrsta primaoca":
        "Recipient type",
    "Telefon":
        "Phone",
    "Adresa":
        "Address",
    "Mesto":
        "City",
    "Artikal":
        "Article",
    "Plaća":
        "Paid by",
    "Poštarina":
        "Postage",
    "Otkup":
        "COD",
    "Vrsta pošiljke":
        "Shipment type",
    "Broj pošiljke":
        "Tracking number",
    "Napomena":
        "Note",
    "Nije pronađen sistemski font sa srpskim slovima (Arial, Tahoma ili Segoe UI).":
        "No system font with Serbian letters was found (Arial, Tahoma or Segoe UI).",
    "Zbirni pregled":
        "Summary",
    "težina je upisana za {0} od {1} pošiljaka":
        "weight is entered for {0} of {1} shipments",
    "Broj pošiljaka":
        "Number of shipments",
    "Ukupna težina":
        "Total weight",
    "Poštarina koju plaća pošiljalac":
        "Postage paid by the sender",
    "— fakturisano":
        "— invoiced",
    "— nefakturisano":
        "— not invoiced",
    "Poštarina koju plaća primalac (kada je poznata)":
        "Postage paid by the recipient (when known)",
    "Ukupan otkup":
        "Total COD",
    "— isplaćeno":
        "— paid out",
    "— neisplaćeno":
        "— not paid out",
    "{0} — {1} — generisano: {2}":
        "{0} — {1} — generated: {2}",
    "Strana {0}":
        "Page {0}",
    "Firma: {0} &nbsp;&nbsp; Period: {1} &nbsp;&nbsp; Generisano: {2}":
        "Company: {0} &nbsp;&nbsp; Period: {1} &nbsp;&nbsp; Generated: {2}",
    "{0} — generisano: {1}":
        "{0} — generated: {1}",
    "Firma:":
        "Company:",
    "Kurirska služba:":
        "Courier:",
    "Broj fakture:":
        "Invoice number:",
    "Izvod / nalog:":
        "Statement / order:",
    "Datum fakture:":
        "Invoice date:",
    "Datum isplate:":
        "Payout date:",
    "Napomena:":
        "Note:",
    "{0} ukupno":
        "{0} total",
    "Na ovoj fakturi":
        "On this invoice",
    "Isplaćeno":
        "Paid out",
    "Ukupno":
        "Total",
    "Pošiljaka: {0} &nbsp;&nbsp; Ukupno ":
        "Shipments: {0} &nbsp;&nbsp; Total ",
    "na fakturi":
        "on the invoice",
    "isplaćeno":
        "paid out",
    "Pošiljke":
        "Shipments",
    "Firma: {0}":
        "Company: {0}",
    "Period: {0}":
        "Period: {0}",
    "Generisano: {0}":
        "Generated: {0}",
    "Ime i prezime / naziv":
        "Full name / company name",
    "Vrsta lica":
        "Type",
    "Matični broj":
        "Registration number",
    "Dodatni telefon":
        "Second phone",
    "Poslednja pošiljka":
        "Last shipment",
    "Primaoci":
        "Recipients",
    "faktura":
        "invoice",
    "isplata":
        "payout",
    "Plaća poštarinu":
        "Postage paid by",
    "Faktura":
        "Invoice",
    "Poštarina je već fakturisana ({0}); platilac se ne može promeniti dok se pošiljka ne ukloni sa fakture.":
        "The postage is already invoiced ({0}); the payer cannot be changed until the shipment is removed from the invoice.",
    "Poštarina ne može biti manja od već fakturisanog iznosa ({0}).":
        "The postage cannot be lower than the amount already invoiced ({0}).",
    "Otkup ne može biti manji od već isplaćenog iznosa ({0}).":
        "The COD cannot be lower than the amount already paid out ({0}).",
    "poštarina":
        "postage",
    "obrisana je":
        "it is deleted",
    "poštarinu plaća primalac":
        "the recipient pays the postage",
    "nema poštarine":
        "no postage",
    "nema otkupa":
        "no COD",
    "faktura {0} od {1}":
        "invoice {0} of {1}",
    "isplata od {0}{1}":
        "payout of {0}{1}",
    "{0}: {1} je već u potpunosti ":
        "{0}: the {1} has already been fully ",
    "fakturisana.":
        "invoiced.",
    "isplaćen.":
        "paid out.",
    "Označene pošiljke su iz različitih firmi; ":
        "The selected shipments belong to different companies; each ",
    " se pravi za jednu firmu.":
        " must be for a single company.",
    "Označene pošiljke su kod različitih kurirskih službi; ":
        "The selected shipments are with different couriers; each ",
    " se pravi za jednog kurira.":
        " must be for a single courier.",
    "Nema pošiljaka za ":
        "There are no shipments for ",
    "fakturu.":
        "an invoice.",
    "isplatu otkupa.":
        "a COD payout.",
    "Broj fakture je obavezan.":
        "The invoice number is required.",
    "Datum ":
        "The ",
    "fakture":
        "invoice date",
    "isplate":
        "payout date",
    " je obavezan.":
        " is required.",
    "Firma je obavezna.":
        "The company is required.",
    "Kurirska služba je obavezna.":
        "The courier is required.",
    "Faktura broj „{0}“ za {1} već postoji.":
        "Invoice number “{0}” for {1} already exists.",
    "Dodajte bar jednu pošiljku.":
        "Add at least one shipment.",
    "Pošiljka ne postoji.":
        "The shipment does not exist.",
    "{0}: pošiljka nije iste firme i kurira kao dokument.":
        "{0}: the shipment does not have the same company and courier as the document.",
    "{0}: neispravan iznos.":
        "{0}: invalid amount.",
    "{0}: iznos mora biti veći od nule.":
        "{0}: the amount must be greater than zero.",
    "{0}: iznos {1} je veći od preostalog ({2}).":
        "{0}: the amount {1} is greater than the remaining amount ({2}).",
    "Dokument ne postoji.":
        "The document does not exist.",
    "Faktura kurira broj {0}":
        "Courier invoice number {0}",
    "Matični broj: {0}":
        "Registration number: {0}",
    "Adresa: {0}":
        "Address: {0}",
    "datum kada je kurir preuzeo (dan.mesec.godina ili Excel datum); prazno = još nije preuzeta, a uz Preuzeto = Da upisuje se današnji datum":
        "the date the courier picked up the shipment (day.month.year or an Excel date); empty = not picked up yet, and with Picked up = Yes today's date is used",
    "naziv firme iz programa; ako kolone nema ili je prazna, koristi se firma izabrana pri uvozu":
        "company name from the program; if the column is missing or empty, the company selected for the import is used",
    "naziv kurirske službe iz programa":
        "courier name from the program",
    "ime i prezime ili naziv firme":
        "full name or company name",
    "Fizičko lice ili Pravno lice (prazno = fizičko)":
        "Individual or Legal entity (empty = individual)",
    "obavezna kada plaća pošiljalac; npr. 350,00":
        "required when the sender pays; e.g. 350,00",
    "prazno ili 0 = bez otkupa":
        "empty or 0 = no COD",
    "proverava se prema pravilima kurira":
        "checked against the courier's rules",
    "Preuzeto":
        "Picked up",
    "Da / Kurir preuzeo ili prazno / Čeka kurira":
        "Yes / Picked up, or empty / Waiting for courier",
    "U transportu, Isporučena, Vraćena ili Problem sa isporukom (prazno = u transportu)":
        "In transit, Delivered, Returned or Delivery problem (empty = in transit)",
    "Duplikat":
        "Duplicate",
    "Isporuka: nepoznat status „{0}“.":
        "Delivery: unknown status “{0}”.",
    "U prvih 30 redova nije pronađen red sa nazivima kolona ({0}).":
        "No row with column names was found in the first 30 rows ({0}).",
    "Fajl nije moguće otvoriti kao Excel (.xlsx): {0}":
        "The file cannot be opened as Excel (.xlsx): {0}",
    "Firma „{0}“ ne postoji u programu.":
        "The company “{0}” does not exist in the program.",
    "Firma nije navedena, a pri uvozu nije izabrana firma.":
        "No company is given, and no company was selected for the import.",
    "Kurirska služba „{0}“ ne postoji u programu.":
        "The courier “{0}” does not exist in the program.",
    "Isti kurir i broj pošiljke već postoje ranije u fajlu.":
        "The same courier and tracking number already appear earlier in the file.",
    "Pošiljka {0} ({1}) već postoji — preskače se.":
        "Shipment {0} ({1}) already exists — skipped.",
    "Pošiljka sa istim datumom, firmom, kurirom, primaocem i iznosima već postoji — preskače se.":
        "A shipment with the same date, company, courier, recipient and amounts already exists — skipped.",
    "Red {0}: ":
        "Row {0}: ",
    "Uvoz je prekinut i ništa nije upisano.":
        "The import was stopped and nothing was written.",
    "Uputstvo":
        "Instructions",
    "Uvoz pošiljaka — uputstvo":
        "Shipment import — instructions",
    "Popunite list „Pošiljke“ od drugog reda. Kolone sa * su obavezne. Redosled kolona nije važan; program prepoznaje kolone po nazivu (radi i sa fajlom iz Excel izvoza programa).":
        "Fill in the “Shipments” sheet from the second row. Columns marked * are required. The order of columns does not matter; the program recognizes columns by name (it also works with a file exported to Excel by the program).",
    "Kolona":
        "Column",
    "Opis":
        "Description",
    "Firme u programu":
        "Companies in the program",
    "Kurirske službe":
        "Couriers",
    "Duplikati":
        "Duplicates",
    "Pošiljka sa istim kurirom i brojem pošiljke koja već postoji se preskače, osim ako pri uvozu izaberete „Izmeni postojeće pošiljke“. Pre upisa program prikazuje pregled svih redova.":
        "A shipment with the same courier and tracking number that already exists is skipped, unless you choose “Update existing shipments” during the import. Before writing, the program shows a preview of all rows.",
    "Paket":
        "Package",
    "Posebno":
        "Special",
    "Cenovnik":
        "Price list",
    "nema u cenovniku — unesite ručno":
        "not in the price list — enter manually",
    "Težina nije upisana.":
        "No weight entered.",
    "Neispravna težina: {0}":
        "Invalid weight: {0}",
    "Težina mora biti veća od nule.":
        "The weight must be greater than zero.",
    "Težina je prevelika.":
        "The weight is too large.",
    "{0}. paket — {1}":
        "package {0} — {1}",
    "najviše {0} paketa u jednoj pošiljci":
        "at most {0} packages in one shipment",
    "upišite težinu":
        "enter the weight",
    "u cenovniku nema cene preko {0} kg":
        "the price list has no price above {0} kg",
    "po cenovniku: do {0} kg":
        "from the price list: up to {0} kg",
    "po cenovniku":
        "from the price list",
    "{0}. paket: ":
        "package {0}: ",
    "po cenovniku: zbir za {0} paketa":
        "from the price list: total for {0} packages",
    "Težina do (kg): {0}":
        "Weight up to (kg): {0}",
    "Naziv stavke je obavezan.":
        "The entry name is required.",
    "„{0}“ se zadaje kao paket po težini.":
        "“{0}” is entered as a package by weight.",
    "Izaberite vrstu stavke.":
        "Choose the entry type.",
    "Cena je obavezna.":
        "The price is required.",
    "Cena ne može biti negativna.":
        "The price cannot be negative.",
    "Neispravna cena.":
        "Invalid price.",
    "Cena do {0} kg već postoji u cenovniku.":
        "A price up to {0} kg already exists in the price list.",
    "Stavka „{0}“ već postoji u cenovniku.":
        "The entry “{0}” already exists in the price list.",
    "Stavka cenovnika više ne postoji.":
        "The price list entry no longer exists.",
    "Cenovnik kurira — uputstvo":
        "Courier price list — instructions",
    "Popunite list „Cenovnik“ od drugog reda, jedan red po ceni. Uvoz zamenjuje ceo cenovnik kurira koji su u fajlu; kuriri kojih nema u fajlu zadržavaju svoj cenovnik.":
        "Fill in the “Price list” sheet from the second row, one row per price. The import replaces the whole price list of the couriers in the file; couriers not in the file keep their price list.",
    "Naziv kurirske službe tačno kao u programu: ":
        "Courier name exactly as in the program: ",
    "Vrsta":
        "Type",
    "„Paket“ — pojedinačni paket, cena po težini; „Posebno“ — stavka sa jedinstvenom cenom (npr. putnička guma).":
        "“Package” — a single package, priced by weight; “Special” — an entry with a fixed price (e.g. a car tyre).",
    "Za „Posebno“: naziv stavke koji se bira pri unosu pošiljke (npr. Putnička guma). Za „Paket“ se ne popunjava.":
        "For “Special”: the entry name that is chosen when entering a shipment (e.g. Car tyre). Leave empty for “Package”.",
    "Težina do (kg)":
        "Weight up to (kg)",
    "Za „Paket“: najveća težina za tu cenu, npr. 0,5 ili 2 ili 5. Paket od 1,3 kg dobija cenu prvog reda „do“ u koji staje (npr. „do 2 kg“).":
        "For “Package”: the highest weight for that price, e.g. 0,5 or 2 or 5. A 1,3 kg package gets the price of the first “up to” row it fits in (e.g. “up to 2 kg”).",
    "Cena (RSD)":
        "Price (RSD)",
    "Poštarina za tu težinu ili stavku, npr. 450 ili 450,00.":
        "Postage for that weight or entry, e.g. 450 or 450,00.",
    "{0}: {1} cena po težini, {2} posebnih stavki":
        "{0}: {1} prices by weight, {2} special entries",
    "Fajl ne može da se otvori kao Excel: {0}":
        "The file cannot be opened as Excel: {0}",
    "Fajl je prazan.":
        "The file is empty.",
    "Nedostaje kolona „{0}“ (koristite šablon iz programa).":
        "The column “{0}” is missing (use the template from the program).",
    "nepoznat kurir „{0}“":
        "unknown courier “{0}”",
    "Vrsta mora biti „Paket“ ili „Posebno“":
        "Type must be “Package” or “Special”",
    "za „Posebno“ je obavezan naziv stavke":
        "an entry name is required for “Special”",
    "cena ne može biti negativna":
        "the price cannot be negative",
    "neispravna cena":
        "invalid price",
    "do {0} kg":
        "up to {0} kg",
    "cena {0} za kurira {1} je navedena dva puta":
        "the price {0} for courier {1} is listed twice",
    "U fajlu nema nijedne cene.":
        "There are no prices in the file.",
    "Dopuna":
        "Fill in",
    "Postoji":
        "Exists",
    "Naziv / ime i prezime":
        "Name / full name",
    "Naziv firme ili ime i prezime.":
        "Company name or full name.",
    "„Fizičko lice“ ili „Pravno lice“. Ako je prazno: pravno lice kada je upisan PIB, inače fizičko.":
        "“Individual” or “Legal entity”. If empty: legal entity when a PIB is entered, otherwise individual.",
    "9 cifara.":
        "9 digits.",
    "8 cifara.":
        "8 digits.",
    "Npr. „16000 Leskovac“.":
        "E.g. “16000 Leskovac”.",
    "isti primalac se ponavlja u fajlu":
        "the same recipient is repeated in the file",
    "matični broj":
        "registration number",
    "telefon":
        "phone",
    "dodatni telefon":
        "second phone",
    "adresa":
        "address",
    "mesto":
        "city",
    "napomena":
        "note",
    "postoji „{0}“ — dopunjuje se: ":
        "“{0}” exists — filling in: ",
    "već postoji: „{0}“":
        "already exists: “{0}”",
    "Uvoz primalaca (partnera) — uputstvo":
        "Recipient (partner) import — instructions",
    "Popunite list „Primaoci“ od drugog reda, jedan primalac u redu. Kolona sa * je obavezna.":
        "Fill in the “Recipients” sheet from the second row, one recipient per row. The column marked * is required.",
    "Može se uvesti i drugi Excel (.xlsx, .xls) ili CSV fajl (npr. spisak kupaca iz knjigovodstvenog programa): posle izbora fajla birate koja kolona fajla odgovara kom podatku.":
        "You can also import another Excel (.xlsx, .xls) or CSV file (e.g. a customer list from accounting software): after choosing the file you select which file column matches each field.",
    "Primalac koji već postoji (isti PIB, ili isto ime i telefon) se ne duplira: popune mu se samo prazna polja.":
        "A recipient that already exists (same PIB, or same name and phone) is not duplicated: only the empty fields are filled in.",
    "Ime i prezime / naziv primaoca je obavezno.":
        "The recipient's full name / company name is required.",
    "PIB primaoca mora imati tačno 9 cifara.":
        "The recipient's PIB must have exactly 9 digits.",
    "Matični broj primaoca mora imati tačno 8 cifara.":
        "The recipient's registration number must have exactly 8 digits.",
    "Primalac ne postoji.":
        "The recipient does not exist.",
    "Sve pošiljke":
        "All shipments",
    "Čekaju preuzimanje":
        "Waiting for pickup",
    "Nisu isporučene":
        "Not delivered",
    "Nisu fakturisane":
        "Not invoiced",
    "Otkupi nisu isplaćeni":
        "COD not paid out",
    "{0}: iznos ne može biti negativan.":
        "{0}: the amount cannot be negative.",
    "Firma pošiljalac je obavezna.":
        "The sender company is required.",
    "Izabrana firma je arhivirana i ne može se koristiti za nove pošiljke.":
        "The selected company is archived and cannot be used for new shipments.",
    "Primalac je obavezan.":
        "The recipient is required.",
    "Težina paketa: upišite težinu bar jednog paketa.":
        "Package weight: enter the weight of at least one package.",
    "Težina paketa: {0}":
        "Package weight: {0}",
    "Poštarina je obavezna kada je plaća pošiljalac.":
        "The postage is required when the sender pays it.",
    "Pošiljka ne postoji ili je obrisana.":
        "The shipment does not exist or is deleted.",
    "Ove pošiljke su na fakturi ili isplati otkupa i ne mogu se obrisati: ":
        "These shipments are on an invoice or a COD payout and cannot be deleted: ",
    "Prvo ih uklonite sa fakture / isplate (Finansije).":
        "Remove them from the invoice / payout first (Finance).",
    "Provera statusa kod kurira":
        "Courier status check",
    "Izmena pošiljke":
        "Shipment edit",
    "Kurirska služba":
        "Courier",
    "Godina":
        "Year",
    "Mesec":
        "Month",
    "Status isporuke":
        "Delivery status",
    "Status preuzimanja":
        "Pickup status",
    "Status fakturisanja":
        "Invoicing status",
    "Status isplate otkupa":
        "COD payout status",
    "Ukupno pošiljaka":
        "Total shipments",
    "Isporučeno":
        "Delivered",
    "Neisporučeno":
        "Not delivered",
    "Čeka preuzimanje":
        "Waiting for pickup",
    "Poštarina (plaća pošiljalac)":
        "Postage (paid by sender)",
    "Nefakturisana poštarina":
        "Postage not invoiced",
    "Isplaćeni otkupi":
        "COD paid out",
    "Neisplaćeni otkupi":
        "COD not paid out",
    "Ne odnosi se (plaća primalac / bez iznosa)":
        "Not applicable (recipient pays / no amount)",
    "Bez otkupa":
        "No COD",
    "Za kurira {0} nije upisana stranica za praćenje (Šifarnici → Kurirske službe → Izmeni).":
        "No tracking page is entered for courier {0} (Lists → Couriers → Edit).",
    "Pošiljka nema broj pošiljke.":
        "The shipment has no tracking number.",
    "Tabela (*.xlsx;*.xls;*.csv)|*.xlsx;*.xlsm;*.xls;*.csv;*.txt|Svi fajlovi|*":
        "Table (*.xlsx;*.xls;*.csv)|*.xlsx;*.xlsm;*.xls;*.csv;*.txt|All files|*",
    "CSV fajl nije u poznatom kodiranju (UTF-8 ili Windows-1250).":
        "The CSV file is not in a known encoding (UTF-8 or Windows-1250).",
    "Podržani su Excel fajlovi (.xlsx, .xls) i CSV (.csv).":
        "Excel files (.xlsx, .xls) and CSV (.csv) are supported.",
    "Fajl ne može da se pročita: {0}":
        "The file cannot be read: {0}",
    "Kolona {0}":
        "Column {0}",
    " ili ":
        " or ",
    "Broj pošiljke za {0} mora imati {1} cifara (oblik {2}, # je cifra).":
        "The tracking number for {0} must have {1} digits (format {2}, # is a digit).",
    "Broj pošiljke za {0} mora počinjati sa {1}.":
        "The tracking number for {0} must start with {1}.",
    "Broj pošiljke za {0} može sadržati samo cifre.":
        "The tracking number for {0} may contain only digits.",
    "Broj pošiljke za {0} mora imati najmanje {1} znakova.":
        "The tracking number for {0} must have at least {1} characters.",
    "Broj pošiljke za {0} može imati najviše {1} znakova.":
        "The tracking number for {0} can have at most {1} characters.",
    "GitHub je vratio neočekivan odgovor (spisak izdanja nije pronađen).":
        "GitHub returned an unexpected response (the list of releases was not found).",
    "Veza sa GitHub-om postoji, ali sertifikat servera nije mogao da se proveri, pa program iz bezbednosnih razloga ne nastavlja.\nMoguće je da je na računaru pogrešan datum i vreme ili da mrežu nadzire neki program (antivirus, proxy).\nNovu verziju možete preuzeti sa stranice izdanja:\n{0}":
        "There is a connection to GitHub, but the server certificate could not be verified, so for security reasons the program will not continue.\nThe computer's date and time may be wrong, or the network may be monitored by some software (antivirus, proxy).\nYou can download the new version from the releases page:\n{0}",
    "GitHub je privremeno ograničio broj provera sa ove mreže. Pokušajte ponovo za sat vremena ili otvorite stranicu izdanja:\n{0}":
        "GitHub has temporarily limited the number of checks from this network. Try again in an hour or open the releases page:\n{0}",
    "GitHub je vratio grešku {0}. Pokušajte kasnije.":
        "GitHub returned error {0}. Try again later.",
    "Nema veze sa GitHub-om. Proverite internet vezu i pokušajte ponovo.\n({0})":
        "Cannot connect to GitHub. Check your internet connection and try again.\n({0})",
    "GitHub je vratio neočekivan odgovor.":
        "GitHub returned an unexpected response.",
    "Neispravna oznaka trenutne verzije: {0}":
        "Invalid current version label: {0}",
    "Adresa fajla nije sa stranice izdanja ovog programa.":
        "The file address is not from this program's releases page.",
    "Preuzeti fajl je veći nego što GitHub navodi — preuzimanje je prekinuto.":
        "The downloaded file is larger than GitHub states — the download was stopped.",
    "Preuzimanje je prekinuto.":
        "The download was cancelled.",
    "Fajl nije preuzet do kraja ({0} od {1} bajtova). Pokušajte ponovo.":
        "The file was not fully downloaded ({0} of {1} bytes). Try again.",
    "SHA-256 otisak preuzetog fajla se ne slaže sa onim koji objavljuje GitHub. Fajl nije upotrebljen.":
        "The SHA-256 checksum of the downloaded file does not match the one published by GitHub. The file was not used.",
    "Fajl nije mogao da se sačuva u {0}:\n{1}":
        "The file could not be saved to {0}:\n{1}",
    "Dnevnik brze pošte je već otvoren na ovom računaru.\n\nPređite na otvoren prozor programa (traka zadataka na Windows-u, Dock na Mac-u). Program se ne pokreće dva puta, da se podaci u bazi ne bi pomešali.":
        "Dnevnik brze pošte is already open on this computer.\n\nSwitch to the open program window (the taskbar on Windows, the Dock on a Mac). The program does not start twice, so that the data in the database does not get mixed up.",
    "Poštanski brojevi u predlozima za mesto: spisak pošta Pošte Srbije (jun 2026).":
        "Postal codes in the city suggestions: Pošta Srbije list of post offices (June 2026).",
    "© {0} {1}. Sva prava zadržana.":
        "© {0} {1}. All rights reserved.",
    "O programu":
        "About",
    "zapakovan program":
        "packaged program",
    "pokrenut iz izvornog koda":
        "started from source code",
    "Verzija {0} — {1} ({2})":
        "Version {0} — {1} ({2})",
    "Autor: {0}":
        "Author: {0}",
    "Kontakt:":
        "Contact:",
    "Baza podataka:":
        "Database:",
    "Automatske kopije:":
        "Automatic backups:",
    "Folder još ne postoji (pravi se pri prvoj automatskoj kopiji, kad zatvorite program):\n{0}":
        "The folder does not exist yet (it is created with the first automatic backup, when you close the program):\n{0}",
    "Folder nije mogao da se otvori:\n{0}":
        "The folder could not be opened:\n{0}",
    "Program za e-poštu nije mogao da se otvori. Adresa je kopirana — nalepite je u svoju e-poštu:":
        "The e-mail program could not be opened. The address was copied — paste it into your e-mail:",
    "Program za e-poštu nije mogao da se otvori. Pišite na adresu:":
        "The e-mail program could not be opened. Write to this address:",
    "Kontakt":
        "Contact",
    "Korisničko uputstvo nije pronađeno:\n{0}":
        "The user manual was not found:\n{0}",
    "Korisničko uputstvo":
        "User manual",
    "Pregledač nije mogao da se otvori. Uputstvo je ovde:\n{0}":
        "The browser could not be opened. The manual is here:\n{0}",
    "Izmene po verzijama":
        "Version history",
    "(spisak izmena je prazan)":
        "(the list of changes is empty)",
    "Spisak izmena nije pronađen uz program.":
        "The list of changes was not found with the program.",
    "{0} — instalirana verzija {1}":
        "{0} — installed version {1}",
    "Sistemski (kao operativni sistem)":
        "System (same as the operating system)",
    "Svetli":
        "Light",
    "Tamni":
        "Dark",
    "Izaberi…":
        "Choose…",
    "Rezervne kopije":
        "Backups",
    "Napravi kopiju sada…":
        "Back up now…",
    "Vrati bazu iz kopije…":
        "Restore database from backup…",
    "Sažmi i proveri bazu…":
        "Compact and check database…",
    "Provera ispravnosti baze i smanjenje fajla posle brisanja mnogo pošiljaka (pre toga se pravi kopija baze).":
        "Checks the database and shrinks the file after many shipments have been deleted (a backup of the database is made first).",
    "Napravi kopiju pri svakom zatvaranju programa":
        "Make a backup every time the program closes",
    "Folder za automatske kopije":
        "Folder for automatic backups",
    "Sačuvaj podešavanja":
        "Save settings",
    "Folder:":
        "Folder:",
    "Čuvaj poslednjih:":
        "Keep the last:",
    "automatskih kopija, i po jednu za 7 dana i 4 nedelje":
        "automatic backups, plus one for each of 7 days and 4 weeks",
    "Datum i vreme":
        "Date and time",
    "Rezultat":
        "Result",
    "Veličina":
        "Size",
    "Fajl / poruka":
        "File / message",
    "Evidencija kopija i vraćanja:":
        "Log of backups and restores:",
    "Izaberite folder za automatske kopije.":
        "Choose a folder for automatic backups.",
    "Podešavanja automatske kopije su sačuvana.":
        "The automatic backup settings are saved.",
    "U redu":
        "OK",
    "Neuspešno":
        "Failed",
    "Rezervna kopija nije napravljena:\n{0}":
        "The backup was not made:\n{0}",
    "Izaberite folder za rezervnu kopiju":
        "Choose a folder for the backup",
    "Rezervna kopija je napravljena i proverena:\n{0}":
        "The backup was made and checked:\n{0}",
    "Proveriti ispravnost baze i sažeti je?\n\nPre toga program pravi kopiju baze u folderu automatskih kopija. Sa velikom bazom ovo može potrajati nekoliko sekundi.":
        "Check the database and compact it?\n\nThe program first makes a backup of the database in the automatic backup folder. With a large database this can take a few seconds.",
    "Sažmi i proveri bazu":
        "Compact and check database",
    "Baza je ispravna i sažeta: {0} → {1}.\n\nKopija baze od pre sažimanja:\n{2}":
        "The database is OK and compacted: {0} → {1}.\n\nDatabase backup from before compacting:\n{2}",
    "Izaberite rezervnu kopiju":
        "Choose a backup",
    "Baza (*.sqlite3)|*.sqlite3|Svi fajlovi|*":
        "Database (*.sqlite3)|*.sqlite3|All files|*",
    "Vratiti bazu iz kopije?\n{0}\n\nSvi trenutni podaci biće zamenjeni podacima iz kopije. Pre zamene program automatski pravi kopiju trenutne baze, pa se i ovo može poništiti.":
        "Restore the database from the backup?\n{0}\n\nAll current data will be replaced with the data from the backup. Before that, the program automatically makes a backup of the current database, so this can be undone too.",
    "Baza je vraćena iz kopije.\n\nKopija baze od pre vraćanja:\n{0}":
        "The database was restored from the backup.\n\nDatabase backup from before the restore:\n{0}",
    "Sve":
        "All",
    "Nijedna":
        "None",
    "Napravi izveštaj":
        "Create report",
    "Otkaži":
        "Cancel",
    "Kolone u izveštaju (redosled kao u tabeli; redni broj je uvek prvi):":
        "Report columns (in table order; row number is always first):",
    "Izaberite bar jednu kolonu.":
        "Choose at least one column.",
    "Red":
        "Row",
    "Akcija":
        "Action",
    "Datum":
        "Date",
    "Poruka":
        "Message",
    "Uvoz pošiljaka iz Excel-a":
        "Import shipments from Excel",
    "(samo iz kolone „Firma“)":
        "(only from the “Company” column)",
    "Izmeni postojeće pošiljke (isti kurir i broj pošiljke)":
        "Update existing shipments (same courier and tracking number)",
    "Fajl nije izabran.":
        "No file selected.",
    "Izaberi fajl…":
        "Choose file…",
    "Uvezi":
        "Import",
    "Fajl:":
        "File:",
    "Firma ako je nema u fajlu:":
        "Company if not in the file:",
    "Obavezne kolone: {0}. Šablon: Izveštaji → „Šablon za uvoz…“. Ništa se ne upisuje dok ne potvrdite uvoz.":
        "Required columns: {0}. Template: Reports → “Shipment import template…”. Nothing is written until you confirm the import.",
    "Izaberite Excel fajl":
        "Choose an Excel file",
    "Redova: {0}   ·   novo: {1}   ·   izmena: {2}   ·   duplikati: {3}   ·   greške: {4}":
        "Rows: {0}   ·   new: {1}   ·   changes: {2}   ·   duplicates: {3}   ·   errors: {4}",
    "\nKolone koje se ne uvoze: {0}":
        "\nColumns that are not imported: {0}",
    "Upisati {0} novih pošiljaka i {1} izmena?":
        "Write {0} new shipments and {1} changes?",
    "\n{0} redova (duplikati i greške) se preskače.":
        "\n{0} rows (duplicates and errors) will be skipped.",
    "Potvrda uvoza":
        "Confirm import",
    "Uvezeno: {0} novih, {1} izmena. Preskočeno: {2}.":
        "Imported: {0} new, {1} changed. Skipped: {2}.",
    "Uvoz":
        "Import",
    "Obrisane pošiljke":
        "Deleted shipments",
    "Vrati označene":
        "Restore selected",
    "Firma: {0}. Označite pošiljke (Ctrl ili Shift za više) i kliknite „Vrati označene“. Vraćanje se upisuje u istoriju pošiljke.":
        "Company: {0}. Select shipments (Ctrl or Shift for more than one) and click “Restore selected”. The restore is written to the shipment's history.",
    "Obrisanih pošiljaka: {0}":
        "Deleted shipments: {0}",
    "Nema obrisanih pošiljaka.":
        "There are no deleted shipments.",
    "Vratiti označenu pošiljku u evidenciju?":
        "Restore the selected shipment?",
    "Vratiti {0} označenih pošiljaka u evidenciju?":
        "Restore the {0} selected shipments?",
    "Vraćanje obrisanih pošiljaka":
        "Restore deleted shipments",
    "Proverite unete podatke":
        "Check the entered data",
    "Potvrda":
        "Confirm",
    "{0}\n{1}\n\nDa li želite da ga otvorite?":
        "{0}\n{1}\n\nDo you want to open it?",
    "Fajl nije otvoren — na računaru nema programa za ovu vrstu fajla.\n{0}":
        "The file was not opened — there is no program for this type of file on the computer.\n{0}",
    "Uneti podaci nisu sačuvani. Da li želite da ih odbacite?":
        "The entered data is not saved. Do you want to discard it?",
    "Odbaciti izmene?":
        "Discard changes?",
    "Nova firma":
        "New company",
    "Izmena firme":
        "Edit company",
    "Naziv *":
        "Name *",
    "Sačuvaj firmu":
        "Save company",
    "Nova pošiljka (kopija)":
        "New shipment (copy)",
    "Nova pošiljka":
        "New shipment",
    "Firma pošiljalac *":
        "Sender company *",
    "Kurirska služba *":
        "Courier *",
    "upisuje se kad kurir preuzme":
        "filled in when the courier picks it up",
    "Primalac *":
        "Recipient *",
    "kucajte ime, telefon ili PIB — program nudi ranije primaoce":
        "type a name, phone or PIB — the program suggests earlier recipients",
    "9 cifara":
        "9 digits",
    "kucajte šifru ili naziv — program nudi artikle iz spiska (Šifarnici → Artikli)":
        "type a code or name from the list (Lists → Articles)",
    "Dodaj paket":
        "Add package",
    "Ukloni":
        "Remove",
    "Poštarinu plaća":
        "Postage paid by",
    "Vrati":
        "Reset",
    "Upiši poštarinu iz cenovnika kurira":
        "Use the postage from the courier's price list",
    "Poštarina (RSD) *":
        "Postage (RSD) *",
    "Otkup (RSD)":
        "COD (RSD)",
    "Isporuka:":
        "Delivery:",
    "Sačuvaj izmene":
        "Save changes",
    "Sačuvaj pošiljku":
        "Save shipment",
    "Nije navedeno":
        "Not specified",
    "težina: {0}":
        "weight: {0}",
    "najviše {0} paketa":
        "at most {0} packages",
    "{0}. paket — {1} kg":
        "Package {0} — {1} kg",
    " ({0} paketa)":
        " ({0} packages)",
    "Ukupna težina: {0} kg{1}":
        "Total weight: {0} kg{1}",
    "Ukupna težina: —":
        "Total weight: —",
    "neispravna težina":
        "invalid weight",
    "ručno; po cenovniku: {0}":
        "manual; from the price list: {0}",
    "Poštarina (ako je poznata)":
        "Postage (if known)",
    "ostatak broja":
        "rest of the number",
    " ({0} cifara)":
        " ({0} digits)",
    ", npr. {0}":
        ", e.g. {0}",
    "{0} cifara":
        "{0} digits",
    "npr. {0}":
        "e.g. {0}",
    "Nova kurirska služba":
        "New courier",
    "Izmena kurirske službe":
        "Edit courier",
    "Početci broja":
        "Number prefixes",
    "npr. 688001, 688002 (prazno = bez ograničenja)":
        "e.g. 688001, 688002 (empty = no restriction)",
    "Oblik broja":
        "Number format",
    "npr. ### ###/######## (# je cifra)":
        "e.g. ### ###/######## (# is a digit)",
    "Samo cifre":
        "Digits only",
    "broj sadrži samo cifre":
        "the number contains only digits",
    "Primer broja":
        "Sample number",
    "prikazuje se kao pomoć pri unosu pošiljke":
        "shown as a hint when entering a shipment",
    "Stranica za praćenje":
        "Tracking page",
    "zvanična adresa, npr. https://www.cityexpress.rs/pracenje-posiljke":
        "official address, e.g. https://www.cityexpress.rs/pracenje-posiljke",
    "nudi se pri unosu pošiljke":
        "offered when entering a shipment",
    "Ako je zadat oblik broja, dužina i „samo cifre“ se ne koriste:\nbroj mora imati onoliko cifara koliko oblik ima znakova #,\na razmaci i kose crte se dodaju automatski.":
        "If a number format is set, the length and “digits only” are not used:\nthe number must have as many digits as there are # signs in the format,\nand spaces and slashes are added automatically.",
    "Sačuvaj":
        "Save",
    "Novi artikal":
        "New article",
    "Izmena artikla":
        "Edit article",
    "Šifra *":
        "Code *",
    "nije obavezno, npr. 2,5":
        "optional, e.g. 2,5",
    "Sačuvaj artikal":
        "Save article",
    "Novi primalac":
        "New recipient",
    "Izmena primaoca":
        "Edit recipient",
    "Ime i prezime / naziv *":
        "Full name / company name *",
    "Sačuvaj primaoca":
        "Save recipient",
    "— ne menjaj —":
        "— do not change —",
    "Promena statusa":
        "Change status",
    "Označeno pošiljaka: {0}":
        "Selected shipments: {0}",
    "Primeni":
        "Apply",
    "Izaberite bar jedan novi status.":
        "Choose at least one new status.",
    "Promeniti status za {0} pošiljaka?":
        "Change the status of {0} shipments?",
    "Ranije":
        "Earlier",
    "Iznos *":
        "Amount *",
    "isplata otkupa":
        "COD payout",
    "Nova ":
        "New ",
    "Izmena: ":
        "Edit: ",
    "Broj fakture *":
        "Invoice number *",
    "Broj izvoda / naloga":
        "Statement / order number",
    "Datum fakture *":
        "Invoice date *",
    "Datum isplate *":
        "Payout date *",
    "Iznos je deo poštarine koji pokriva ova faktura; manji iznos = delimično fakturisano.":
        "The amount is the part of the postage covered by this invoice; a lower amount = partly invoiced.",
    "Iznos je deo otkupa isplaćen ovom uplatom; manji iznos = delimična isplata.":
        "The amount is the part of the COD paid out with this payment; a lower amount = partial payout.",
    "Ukloni označenu stavku":
        "Remove selected entry",
    "Stavki: {0}   ·   Ukupno: {1} RSD":
        "Entries: {0}   ·   Total: {1} RSD",
    "Dokument mora imati bar jednu stavku. Ceo dokument se briše iz spiska.":
        "The document must have at least one entry. The whole document is deleted from the list.",
    "Uklanjanje stavke":
        "Remove entry",
    "Datum nije ispravan (dan.mesec.godina).":
        "The date is not valid (day.month.year).",
    "Fakture kurira (poštarina)":
        "Courier invoices (postage)",
    "Isplate otkupa":
        "COD payouts",
    "Broj fakture":
        "Invoice number",
    "Izvod / nalog":
        "Statement / order",
    "Pošiljaka":
        "Shipments",
    "Iznos (RSD)":
        "Amount (RSD)",
    "Izmeni…":
        "Edit…",
    "Obriši…":
        "Delete…",
    "PDF za štampu…":
        "PDF for printing…",
    "Nova faktura: označite pošiljke u glavnoj tabeli → „Fakturiši…“.":
        "New invoice: select shipments in the main table → “Invoice…”.",
    "Nova isplata: označite pošiljke u glavnoj tabeli → „Isplata otkupa…“.":
        "New payout: select shipments in the main table → “COD payout…”.",
    "Dokumenata: {0}   ·   Ukupno: {1} RSD":
        "Documents: {0}   ·   Total: {1} RSD",
    "PDF nije napravljen:\n{0}":
        "The PDF was not created:\n{0}",
    "Sačuvaj PDF":
        "Save PDF",
    "PDF je sačuvan:":
        "The PDF is saved:",
    "fakturu {0}":
        "invoice {0}",
    "isplatu od {0}":
        "payout of {0}",
    "Obrisati {0}? Pošiljke na njoj ponovo postaju ":
        "Delete {0}? Its shipments will again become ",
    "nefakturisane.":
        "not invoiced.",
    "neisplaćene.":
        "not paid out.",
    " Brisanje se upisuje u istoriju.":
        " The deletion is written to the history.",
    "Istorija — {0}":
        "History — {0}",
    "Statusi":
        "Statuses",
    "Prethodni":
        "Previous",
    "Novi":
        "New",
    "Izvor":
        "Source",
    "Finansije":
        "Finance",
    "Polje":
        "Field",
    "Staro":
        "Old",
    "Fakture i isplate":
        "Invoices and payouts",
    "Dokument":
        "Document",
    "Sve firme":
        "All companies",
    "Sve godine":
        "All years",
    "Prilagođen pregled":
        "Custom view",
    "Svi":
        "All",
    "Sa otkupom":
        "With COD",
    "Nije ili delimično fakturisano":
        "Not or partly invoiced",
    "Nije ili delimično isplaćen":
        "Not or partly paid out",
    "Ukupna težina: {0} kg":
        "Total weight: {0} kg",
    " ({0} od {1} pošiljaka)":
        " ({0} of {1} shipments)",
    "Izmeni":
        "Edit",
    "Kopiraj pošiljku":
        "Copy shipment",
    "Obriši":
        "Delete",
    "Promeni status…":
        "Change status…",
    "Istorija":
        "History",
    "Fakturiši…":
        "Invoice…",
    "Isplata otkupa…":
        "COD payout…",
    "Pretraga: primalac, telefon, adresa, artikal, broj":
        "Recipient, phone, address, article, number",
    "Poništi filtere":
        "Clear filters",
    "Godina:":
        "Year:",
    "Pregled:":
        "View:",
    "Kurir:":
        "Courier:",
    "Preuzimanje:":
        "Pickup:",
    "Plaća:":
        "Paid by:",
    "Otkup:":
        "COD:",
    "Fakturisanje:":
        "Invoicing:",
    "Isplata otkupa:":
        "COD payout:",
    "Od:":
        "From:",
    "Do:":
        "To:",
    "« Prva":
        "« First",
    "‹ Prethodna":
        "‹ Previous",
    "Sledeća ›":
        "Next ›",
    "Poslednja »":
        "Last »",
    "Uvoz pošiljaka iz Excel-a…":
        "Import shipments from Excel…",
    "Uvoz primalaca (partnera)…":
        "Import recipients (partners)…",
    "Uvoz artikala…":
        "Import articles…",
    "Rezervne kopije i vraćanje baze…":
        "Backups and database restore…",
    "Izgled":
        "Appearance",
    "Podešavanja…\tCtrl+,":
        "Settings…\tCtrl+,",
    "Izlaz":
        "Exit",
    "Nova pošiljka\tCtrl+N":
        "New shipment\tCtrl+N",
    "Izmeni pošiljku":
        "Edit shipment",
    "Kopiraj pošiljku\tCtrl+D":
        "Copy shipment\tCtrl+D",
    "Obriši pošiljku":
        "Delete shipment",
    "Obrisane pošiljke…":
        "Deleted shipments…",
    "Istorija pošiljke":
        "Shipment history",
    "Kopiraj broj pošiljke":
        "Copy tracking number",
    "Otvori stranicu za praćenje":
        "Open tracking page",
    "Provera statusa kod kurira…":
        "Courier status check…",
    "Firme…":
        "Companies…",
    "Primaoci…":
        "Recipients…",
    "Artikli…":
        "Articles…",
    "Kurirske službe…":
        "Couriers…",
    "Cenovnik kurira…":
        "Courier price list…",
    "Fakturiši označene pošiljke…":
        "Invoice selected shipments…",
    "Isplata otkupa za označene pošiljke…":
        "COD payout for selected shipments…",
    "Fakture…":
        "Invoices…",
    "Isplate otkupa…":
        "COD payouts…",
    "Statistika…":
        "Statistics…",
    "PDF izveštaj…":
        "PDF report…",
    "Excel izvoz…":
        "Excel export…",
    "Izvoz primalaca u Excel…":
        "Export recipients to Excel…",
    "Šablon za uvoz pošiljaka…":
        "Shipment import template…",
    "Pretraga\tCtrl+F":
        "Search\tCtrl+F",
    "Kućice za označavanje":
        "Selection checkboxes",
    "Prikaz po stranama":
        "Show in pages",
    "Datoteka":
        "File",
    "Šifarnici":
        "Lists",
    "Prikaz":
        "View",
    "Korisničko uputstvo\tF1":
        "User manual\tF1",
    "Izmene po verzijama…":
        "Version history (in Serbian)…",
    "Proveri ažuriranja…":
        "Check for updates…",
    "Proveravaj ažuriranja pri pokretanju":
        "Check for updates at startup",
    "O programu…":
        "About…",
    "Izveštaji":
        "Reports",
    "Pomoć":
        "Help",
    " (arhivirana)":
        " (archived)",
    "Svi kuriri":
        "All couriers",
    "Pošiljaka: {0}":
        "Shipments: {0}",
    "Poštarina: {0} RSD, nefakturisano {1}   ·   Otkup: {2} RSD, neisplaćeno {3}":
        "Postage: {0} RSD, not invoiced {1}   ·   COD: {2} RSD, not paid out {3}",
    "pošiljke {0}–{1} od {2}":
        "shipments {0}–{1} of {2}",
    "nema pošiljaka":
        "no shipments",
    "Strana {0} od {1}  ·  {2}":
        "Page {0} of {1}  ·  {2}",
    "Označite pošiljku u tabeli.":
        "Select a shipment in the table.",
    "Za ovu radnju označite samo jednu pošiljku.":
        "Select only one shipment for this action.",
    "Prvo dodajte firmu (Šifarnici → Firme).":
        "Add a company first (Lists → Companies).",
    "Obrisati pošiljku za „{0}“ od {1}?":
        "Delete the shipment for “{0}” of {1}?",
    "Obrisati {0} označenih pošiljaka?":
        "Delete the {0} selected shipments?",
    "Brisanje pošiljke":
        "Delete shipment",
    "Postaviti „{0}“ za {1} pošiljaka?":
        "Set “{0}” for {1} shipments?",
    "Pošiljka je već označena kao preuzeta od kurira.\n\nAko je to greška, ispravite je kroz Izmenu pošiljke (dvoklik na red) ili meni Pošiljke → Čeka kurira.":
        "The shipment is already marked as picked up by the courier.\n\nIf this is a mistake, correct it in Edit shipment (double-click the row) or in the menu Shipments → Waiting for courier.",
    "Označene pošiljke nemaju broj pošiljke.":
        "The selected shipments have no tracking number.",
    "Clipboard je zauzet, broj nije kopiran — pokušajte ponovo.":
        "The clipboard is busy, the number was not copied — try again.",
    "Broj pošiljke je kopiran.":
        "The tracking number is copied.",
    "Brojevi su kopirani.":
        "The numbers are copied.",
    "Podrazumevani redosled kolona":
        "Default column order",
    "Podrazumevana širina kolona":
        "Default column widths",
    "Kopiraj pošiljku…":
        "Copy shipment…",
    "Pregled pošiljaka":
        "Shipment overview",
    "Sačuvaj kao":
        "Save as",
    "Nema pošiljaka za izvoz u trenutnom prikazu.":
        "There are no shipments to export in the current view.",
    "PDF izveštaj — kolone":
        "PDF report — columns",
    "Excel izvoz — kolone":
        "Excel export — columns",
    "Pravim izveštaj...":
        "Creating the report...",
    "Izvoz nije uspeo:\n{0}":
        "The export failed:\n{0}",
    "PDF izveštaj je sačuvan:":
        "The PDF report is saved:",
    "Excel izvoz je sačuvan:":
        "The Excel export is saved:",
    "Izvezeno primalaca: {0}":
        "Recipients exported: {0}",
    "Šablon nije sačuvan:\n{0}":
        "The template was not saved:\n{0}",
    "Šablon je sačuvan:":
        "The template is saved:",
    "Pravim automatsku rezervnu kopiju...":
        "Making an automatic backup...",
    "Automatska rezervna kopija nije napravljena:\n{0}\n\nZatvoriti program bez kopije?":
        "The automatic backup was not made:\n{0}\n\nClose the program without a backup?",
    "Rezervna kopija":
        "Backup",
    " (poslednja objavljena: {0})":
        " (last published: {0})",
    "Imate najnoviju verziju programa: {0}{1}.":
        "You have the latest version of the program: {0}{1}.",
    "Provera ažuriranja":
        "Update check",
    "Program će vas ponovo podsetiti na verziju {0} od {1} (pri pokretanju). Ranije je možete preuzeti preko Pomoć → Proveri ažuriranja…":
        "The program will remind you about version {0} again from {1} (at startup). You can download it earlier from Help → Check for updates…",
    "Nova verzija":
        "The new version",
    "Novu verziju možete instalirati kasnije pokretanjem fajla:\n{0}":
        "You can install the new version later by running the file:\n{0}",
    "Novu verziju možete pokrenuti kasnije:\n{0}":
        "You can start the new version later:\n{0}",
    "Instalacija nove verzije":
        "The new version's installer",
    "{0} nije mogla da se pokrene:\n{1}\n{2}\n\nPokrenite je ručno.":
        "{0} could not be started:\n{1}\n{2}\n\nStart it manually.",
    "Paket po težini („do X kg“)":
        "Package by weight (“up to X kg”)",
    "Posebna stavka (jedinstvena cena, npr. putnička guma)":
        "Special entry (fixed price, e.g. a car tyre)",
    "Nova stavka cenovnika":
        "New price list entry",
    "Izmena stavke cenovnika":
        "Edit price list entry",
    "Težina do (kg) *":
        "Weight up to (kg) *",
    "npr. 2 ili 0,5":
        "e.g. 2 or 0,5",
    "Cena (RSD) *":
        "Price (RSD) *",
    "npr. 450,00":
        "e.g. 450,00",
    "Sačuvaj stavku":
        "Save entry",
    "Cenovnik kurira":
        "Courier price list",
    "Težina / naziv":
        "Weight / name",
    "Dodaj stavku…":
        "Add entry…",
    "Izmeni stavku…":
        "Edit entry…",
    "Obriši stavku":
        "Delete entry",
    "Sačuvaj Excel šablon…":
        "Save Excel template…",
    "Uvezi cenovnik…":
        "Import price list…",
    "Obriši cenovnik kurira":
        "Delete courier price list",
    "Stavki u cenovniku: {0}":
        "Entries in the price list: {0}",
    "Kurir nema cenovnik. Dodajte stavke (Dodaj stavku…) ili uvezite popunjen Excel šablon.":
        "The courier has no price list. Add entries (Add entry…) or import a filled-in Excel template.",
    "Obrisati stavku cenovnika „{0}“?\n\nVeć unete pošiljke ostaju kakve jesu.":
        "Delete the price list entry “{0}”?\n\nShipments already entered stay as they are.",
    "Sačuvaj šablon cenovnika":
        "Save price list template",
    "Šablon cenovnika je sačuvan (sa trenutnim cenama, ako ih ima):":
        "The price list template is saved (with the current prices, if any):",
    "Izaberite popunjen šablon cenovnika":
        "Choose a filled-in price list template",
    "Cenovnik nije uvezen; ispravite fajl:":
        "The price list was not imported; correct the file:",
    "Uvesti cenovnik?\n\n{0}\n\nPostojeći cenovnik ovih kurira se zamenjuje.":
        "Import the price list?\n\n{0}\n\nThe existing price list of these couriers will be replaced.",
    "Obrisati ceo cenovnik kurira {0}?\n\nVrsta i težina već unetih pošiljaka ostaju kakve jesu.":
        "Delete the whole price list of courier {0}?\n\nThe type and weight of shipments already entered stay as they are.",
    "Stanje":
        "State",
    "Firme (pošiljaoci)":
        "Companies (senders)",
    "Nova firma…":
        "New company…",
    "Arhiviraj":
        "Archive",
    "Arhivirana":
        "Archived",
    "Vrati iz arhive":
        "Restore from archive",
    "Arhivirana firma se više ne nudi za nove pošiljke.\nNjene postojeće pošiljke ostaju u evidenciji. Arhivirati firmu?":
        "An archived company is no longer offered for new shipments.\nIts existing shipments stay in the records. Archive the company?",
    "Dužina":
        "Length",
    "Kurirske službe i formati brojeva":
        "Couriers and number formats",
    "Nova služba…":
        "New courier…",
    "Da":
        "Yes",
    "Ne":
        "No",
    "Pretraga: ime, naziv, telefon, PIB":
        "Search: name, phone, PIB",
    "Novi primalac…":
        "New recipient…",
    "Pošiljke primaoca…":
        "Recipient's shipments…",
    "Uvoz iz fajla…":
        "Import from file…",
    "Prikazano prvih {0} — suzite pretragu.":
        "Showing the first {0} — narrow the search.",
    "Primalaca: {0}":
        "Recipients: {0}",
    "Pretraga: šifra ili naziv":
        "Search: code or name",
    "Novi artikal…":
        "New article…",
    "Prikazano prvih {0} od {1} — suzite pretragu.":
        "Showing the first {0} of {1} — narrow the search.",
    "Artikala: {0}":
        "Articles: {0}",
    " od {0}":
        " of {0}",
    "Obrisati artikal „{0}“ iz spiska artikala?\n\nVeć unete pošiljke sa tim artiklom ostaju iste.":
        "Delete the article “{0}” from the list of articles?\n\nShipments already entered with this article stay the same.",
    "Pošiljke primaoca: {0}":
        "Recipient's shipments: {0}",
    "Podešavanja":
        "Settings",
    "Izgled i prikaz":
        "Appearance and view",
    "Izgled:":
        "Appearance:",
    "Kućice za označavanje redova u tabeli pošiljaka":
        "Selection checkboxes for rows in the shipment table",
    "Prikaz pošiljaka po stranama (umesto jedne duge tabele)":
        "Show shipments in pages (instead of one long table)",
    "Automatska rezervna kopija":
        "Automatic backup",
    "kopija, i po jednu za 7 dana i 4 nedelje":
        "backups, plus one for each of 7 days and 4 weeks",
    "Ažuriranja":
        "Updates",
    "Pri svakom pokretanju proveri da li postoji nova verzija":
        "Check for a new version every time the program starts",
    "Poništi podsećanje":
        "Cancel reminder",
    "Ručna provera je uvek u meniju Pomoć → Proveri ažuriranja…":
        "You can always check manually in the menu Help → Check for updates…",
    "Vrati podrazumevana podešavanja":
        "Restore default settings",
    "Podsećanje: za verziju {0} program ponovo pita od {1}":
        "Reminder: the program will ask about version {0} again from {1}",
    "Podsećanje će biti poništeno (pita se pri sledećem pokretanju).":
        "The reminder will be cancelled (you will be asked at the next start).",
    "Nema odloženog podsećanja.":
        "There is no postponed reminder.",
    "Izaberite folder za automatske rezervne kopije.":
        "Choose a folder for automatic backups.",
    "Izmene podešavanja nisu sačuvane. Sačuvati ih?":
        "The settings changes are not saved. Save them?",
    "Ne čuvaj":
        "Don't save",
    "Vrati se":
        "Go back",
    "Statistika":
        "Statistics",
    "Klik: prikaži ove pošiljke":
        "Click: show these shipments",
    "Prikaz po:":
        "Show by:",
    "Dvoklik na red ili klik na zbirnu vrednost prikazuje te pošiljke u glavnoj tabeli. Poštarina i otkup se vode odvojeno.":
        "Double-click a row or click a total to show those shipments in the main table. Postage and COD are tracked separately.",
    "Prikaži pošiljke":
        "Show shipments",
    "Za ovaj red ne postoji filter u glavnoj tabeli.":
        "There is no filter for this row in the main table.",
    "na stranici kurira izaberite {0}, pa ":
        "on the courier's page choose {0}, then ",
    "Broj {0} je kopiran — {1}nalepite ga":
        "Number {0} is copied — {1}paste it",
    " na stranici kurira":
        " on the courier's page",
    " (Ctrl+V).":
        " (Ctrl+V).",
    "Clipboard je zauzet, broj nije kopiran — {0}prepišite ga ručno: {1}":
        "The clipboard is busy, the number was not copied — {0}type it in manually: {1}",
    "Pregledač nije mogao da se otvori.\nAdresa: {0}\n":
        "The browser could not be opened.\nAddress: {0}\n",
    "Provera statusa: bez promena ({0} proverenih).":
        "Status check: no changes ({0} checked).",
    "Provera statusa: nema pošiljaka.":
        "Status check: no shipments.",
    "Provera statusa: promenjeno {0} od {1} pošiljaka.":
        "Status check: {0} of {1} shipments changed.",
    "Upiši i sledeća":
        "Save and next",
    "Upiši i zatvori":
        "Save and close",
    "Sledeća bez izmene":
        "Next without change",
    "Zatvori bez izmene":
        "Close without change",
    "Izabrana pošiljka":
        "Selected shipment",
    "Kopiraj broj":
        "Copy number",
    "Program otvara zvaničnu stranicu kurira i kopira broj pošiljke — na stranici ga nalepite (Ctrl+V).\nZa sledeću pošiljku stranica ne mora ponovo da se otvara: „Kopiraj broj“ (broj se kopira i pri izboru).\nStatus koji vidite na stranici označite ovde i kliknite „Upiši i sledeća“. Promena se upisuje u istoriju.":
        "The program opens the courier's official page and copies the tracking number — paste it on the page (Ctrl+V).\nThe page does not have to be opened again for the next shipment: “Copy number” (the number is also copied when you select a shipment).\nMark here the status you see on the page and click “Save and next”. The change is written to the history.",
    "Nema pošiljaka za proveru.":
        "There are no shipments to check.",
    "Pošiljaka: {0} | promenjeno: {1}":
        "Shipments: {0} | changed: {1}",
    "bez broja":
        "no number",
    "— ne uvozi se —":
        "— do not import —",
    "Fajl nije izabran (Excel .xlsx ili .xls, CSV).":
        "No file selected (Excel .xlsx or .xls, CSV).",
    "Sačuvaj šablon…":
        "Save template…",
    "Izaberite šablon programa ili bilo koji Excel/CSV fajl. Program sam pronalazi kolone po nazivu;\nako nije pogodio, izaberite kolonu fajla za svaki podatak. Ništa se ne upisuje dok ne potvrdite uvoz.":
        "Choose the program's template or any Excel/CSV file. The program finds the columns by name;\nif it guessed wrong, choose the file column for each field. Nothing is written until you confirm the import.",
    "Izaberite fajl za uvoz":
        "Choose a file to import",
    "list „{0}“, ":
        "sheet “{0}”, ",
    "{0}nazivi kolona u redu {1}, redova sa podacima: {2}":
        "{0}column names in row {1}, rows with data: {2}",
    "Izaberite kolonu za: ":
        "Choose a column for: ",
    "Ista kolona fajla je izabrana za dva podatka.":
        "The same file column is selected for two fields.",
    "Redova: {0}   ·   ":
        "Rows: {0}   ·   ",
    "Upisati {0} {1}?":
        "Import {0} {1}?",
    "\n{0} redova (bez izmene i greške) se preskače.":
        "\n{0} rows (no change and errors) will be skipped.",
    "Sačuvaj šablon":
        "Save template",
    "Uvoz artikala":
        "Article import",
    "artikala":
        "articles",
    "Uvezeno: {0} novih artikala, {1} izmenjenih.":
        "Imported: {0} new articles, {1} changed.",
    "Uvoz primalaca (partnera)":
        "Recipient (partner) import",
    "primalaca":
        "recipients",
    "Uvezeno: {0} novih primalaca, {1} dopunjenih.":
        "Imported: {0} new recipients, {1} filled in.",
    "{0} dan":
        "{0} day",
    "{0} dana":
        "{0} days",
    "Proveravam da li postoji nova verzija...":
        "Checking for a new version...",
    "Nova verzija programa":
        "New version of the program",
    "Dostupna je verzija {0} (objavljena {1}). Vi imate {2}.":
        "Version {0} is available (published {1}). You have {2}.",
    "(bez opisa izmena)":
        "(no description of changes)",
    "„Preuzmi i instaliraj“ preuzima {0} ({1}) i proverava da je fajl ispravan.\nPosle toga se ova verzija zatvara (uz automatsku rezervnu kopiju), nova verzija se instalira umesto nje i sama pokreće. Baza i podešavanja ostaju ista.":
        "“Download and install” downloads {0} ({1}) and checks that the file is correct.\nThen this version closes (with an automatic backup), the new version is installed in its place and starts by itself. The database and settings stay the same.",
    "„Preuzmi i pokreni“ preuzima {0} ({1}) i proverava da je fajl ispravan.\nPosle toga se ova verzija zatvara (uz automatsku rezervnu kopiju), pokreće se nova, a stara se briše sa diska. Baza ostaje ista.":
        "“Download and run” downloads {0} ({1}) and checks that the file is correct.\nThen this version closes (with an automatic backup), the new one starts, and the old one is deleted from the disk. The database stays the same.",
    "Na stranici izdanja preuzmite {0} i raspakujte ga umesto postojećeg programa.\nBaza ostaje ista.":
        "Download {0} from the releases page and unpack it in place of the existing program.\nThe database stays the same.",
    "Za vašu platformu u ovom izdanju nema programa — pogledajte stranicu izdanja.":
        "This release has no program for your platform — see the releases page.",
    "Preuzmi i instaliraj":
        "Download and install",
    "Preuzmi i pokreni":
        "Download and run",
    "Otvori stranicu izdanja":
        "Open releases page",
    "Ne sada":
        "Not now",
    "Podseti me za":
        "Remind me in",
    "Proveravaj da li postoji nova verzija pri svakom pokretanju":
        "Check for a new version every time the program starts",
    "„Ne sada“ — program pita ponovo pri sledećem pokretanju.":
        "“Not now” — the program asks again at the next start.",
    "Šta je novo:":
        "What's new:",
    "Pregledač nije mogao da se otvori.\nAdresa: {0}":
        "The browser could not be opened.\nAddress: {0}",
    "Preuzimanje nove verzije":
        "Downloading the new version",
    "Preuzimam {0}":
        "Downloading {0}",
    "Prekini":
        "Cancel",
    "{0} od {1} ({2} %)":
        "{0} of {1} ({2} %)",
    "Prekidam preuzimanje...":
        "Cancelling the download...",
    "Izaberite datum":
        "Choose a date",
    "Izaberi":
        "Choose",
    "Kalendar — izaberite datum":
        "Calendar — choose a date",
    "Kalendar…":
        "Calendar…",
    "januar":
        "January",
    "februar":
        "February",
    "mart":
        "March",
    "april":
        "April",
    "maj":
        "May",
    "jun":
        "June",
    "jul":
        "July",
    "avgust":
        "August",
    "septembar":
        "September",
    "oktobar":
        "October",
    "novembar":
        "November",
    "decembar":
        "December",
    "Ručno":
        "Manual",
    "Uvoz iz Excel-a":
        "Excel import",
    "Pojedinačni paket":
        "Single package",
    "Dokument / koverta":
        "Document / envelope",
    "Glomazna pošiljka":
        "Bulky shipment",
    "Paleta":
        "Pallet",
    "Putnička guma":
        "Car tyre",
    "Ostalo":
        "Other",
    "Nefakturisano":
        "Not invoiced",
    "Neisplaćeno":
        "Not paid out",
    "dd.mm.gggg.":
        "dd.mm.yyyy.",
    "(program se ponovo pokreće)":
        "(the program restarts)",
    "Izmena je sačuvana. Da bi se primenila, program treba ponovo da se pokrene.":
        "The change is saved. To apply it, the program needs to restart.",
    "Pokreni ponovo":
        "Restart",
    "Kasnije":
        "Later",
    "Program nije mogao ponovo da se pokrene:\n{0}\n\nPokrenite ga ručno.":
        "The program could not be restarted:\n{0}\n\nStart it manually.",
    "Broj pošiljaka: {0}":
        "Number of shipments: {0}",
    "Ukupan otkup: {0} RSD":
        "Total COD: {0} RSD",
    "Paketa":
        "Packages",
    "Predao (potpis):":
        "Handed over by (signature):",
    "Preuzeo kurir (ime i potpis):":
        "Received by courier (name and signature):",
    "Datum predaje:":
        "Handover date:",
    "Spisak pošiljaka predatih kuriru":
        "List of shipments handed to the courier",
    "Označite bar jednu pošiljku.":
        "Select at least one shipment.",
    "Pošiljke moraju biti iste firme i istog kurira.":
        "The shipments must be from the same company and with the same courier.",
    "Predaja kuriru":
        "Courier handover",
    "Predaja kuriru…":
        "Courier handover…",
    "Kasne sa isporukom":
        "Late delivery",
    "Otkup kasni":
        "COD payout late",
    "Broj pošiljke odgovara ovom kuriru — klik ga bira":
        "The tracking number matches this courier — click to choose it",
    "Kurir: {0}?":
        "Courier: {0}?",
    "Označeno {0} od {1}":
        "Selected {0} of {1}",
    "   ·   otkup {0} RSD":
        "   ·   COD {0} RSD",
    "   ·   težina {0} kg":
        "   ·   weight {0} kg",
    "Označi sve":
        "Select all",
    "Poništi oznake":
        "Clear selection",
    "PDF spisak…":
        "PDF list…",
    "Nema pošiljaka koje čekaju kurira.":
        "No shipments are waiting for the courier.",
    "Označiti kao „Kurir preuzeo“ (broj pošiljaka: {0})?\n\nDatum slanja biće današnji.":
        "Mark as “Picked up” (number of shipments: {0})?\n\nThe ship date will be today.",
    "Pošiljke su označene kao preuzete.\n\nDa li želite PDF spisak sa mestom za potpis kurira?":
        "The shipments are marked as picked up.\n\nDo you want a PDF list with space for the courier's signature?",
    "Pošiljke koje čekaju kurira. Štiklirajte one koje kurir nosi.":
        "Shipments waiting for the courier. Tick the ones the courier is taking.",
    "Kasni — {0}":
        "Late — {0}",
    "isporuka: {0}":
        "delivery: {0}",
    "otkup: {0}":
        "COD: {0}",
    "Predato kuriru: {0}":
        "Handed over: {0}",
    "Rokovi":
        "Deadlines",
    "Pošiljka kasni ako nije isporučena posle:":
        "A shipment is late if not delivered after:",
    "dana od slanja":
        "days from the ship date",
    "Otkup kasni ako nije isplaćen posle:":
        "COD is late if not paid out after:",
    "dana od isporuke":
        "days from delivery",
    "Druga kopija":
        "Second backup",
    "Izaberite folder za drugu kopiju.":
        "Choose a folder for the second backup.",
    "Druga kopija mora biti u drugom folderu (najbolje na USB-u ili drugom disku).":
        "The second backup must be in a different folder (preferably on a USB drive or another disk).",
    "Druga kopija nije napravljena (da li je USB priključen?):\n{0}":
        "The second backup was not made (is the USB drive connected?):\n{0}",
    "{0}\n\nDruga kopija je napravljena: {1}":
        "{0}\n\nThe second backup was made: {1}",
    "vraćeno: {0}, trošak upisan za {1}":
        "returned: {0}, cost entered for {1}",
    "Mesečni izveštaj — {0}":
        "Monthly report — {0}",
    "Trošak povrata":
        "Return cost",
    "Vraćeno":
        "Returned",
    "U toku":
        "In progress",
    "Iznosi su u RSD. Poštarina je ona koju plaća pošiljalac. Poštarina i otkup se vode odvojeno.":
        "Amounts are in RSD. Postage is the postage paid by the sender. Postage and COD are kept separately.",
    "Pošiljka pripada mesecu po datumu slanja, a dok ga nema — po datumu unosa. Fakturisano i isplaćeno je stanje na dan pravljenja izveštaja.":
        "A shipment belongs to a month by its ship date or, until it has one, by its entry date. Invoiced and paid out amounts are as of the day the report was made.",
    "Savet: izaberite folder na drugom disku ili USB-u — kopija na istom disku ne štiti od kvara diska.\nDruga kopija na još jednom mestu uključuje se u Datoteka → Podešavanja…":
        "Tip: choose a folder on another disk or a USB drive — a backup on the same disk does not protect against disk failure.\nA second backup in another place is turned on in File → Settings…",
    "Trošak povrata (RSD)":
        "Return cost (RSD)",
    "koliko vas je povrat koštao (može i kasnije)":
        "what the return cost you (can be added later)",
    "Trošak povrata po pošiljci (RSD)":
        "Return cost per shipment (RSD)",
    "Mesečni izveštaj…":
        "Monthly report…",
    "Glavna rezervna kopija je napravljena.\n\n{0}\n\nZatvoriti program bez druge kopije?":
        "The main backup was made.\n\n{0}\n\nClose the program without the second backup?",
    "Mesečni izveštaj":
        "Monthly report",
    "Sačuvaj PDF…":
        "Save PDF…",
    "Mesec:":
        "Month:",
    "Pošiljke, poštarina, otkup i povrati po kuriru. Pošiljka pripada mesecu po datumu slanja, a dok ga nema — po datumu unosa.":
        "Shipments, postage, COD and returns by courier. A shipment belongs to a month by its ship date or, until it has one, by its entry date.",
    "Folder za drugu kopiju":
        "Folder for the second backup",
    "Napravi i drugu kopiju na drugom mestu (USB ili drugi disk)":
        "Also make a second backup in another place (USB drive or another disk)",
    "Folder za drugu kopiju ne postoji (da li je USB priključen?): {0}":
        "The folder for the second backup does not exist (is the USB drive connected?): {0}",
    "Ranije vraćeno: {0} od {1} pošiljaka":
        "Returned before: {0} of {1} shipments",
    "Vraćene bez troška":
        "Returned without cost",
    # 1.2.9: pregled PDF-a pre čuvanja, poštarinu snosi kurir
    "Štampaj…":
        "Print…",
    "Poslato na štampač.":
        "Sent to the printer.",
    "Dokument nije odštampan. Proverite da li je štampač uključen i podešen na ovom računaru.":
        "The document was not printed. Check that a printer is turned on and set up on this computer.",
    "Pregled — {0}":
        "Preview — {0}",
    "Širina prozora":
        "Window width",
    "Cela strana":
        "Whole page",
    "← Prethodna":
        "← Previous",
    "Sledeća →":
        "Next →",
    "Strana {0} od {1}":
        "Page {0} of {1}",
    "Prikaz:":
        "View:",
    "Dokument još nije sačuvan.":
        "The document has not been saved yet.",
    "PDF nije sačuvan:\n{0}":
        "The PDF was not saved:\n{0}",
    "Pregled i PDF…":
        "Preview and PDF…",
    "Poštarina koju snosi kurir":
        "Postage covered by the courier",
    "ne fakturiše se":
        "not invoiced",
    "poštarinu snosi kurir":
        "the postage is covered by the courier",
    "Pošiljalac, Primalac ili Kurir (prazno = pošiljalac; Kurir = kasni ili greška, ne fakturiše se)":
        "Sender, Recipient or Courier (empty = sender; Courier = late or a mistake, not invoiced)",
    "Plaća poštarinu: nepoznata vrednost „{0}“ (Pošiljalac, Primalac ili Kurir).":
        "Postage paid by: unknown value “{0}” (Sender, Recipient or Courier).",
    "Poštarina ovih pošiljaka je već na fakturi: ":
        "The postage of these shipments is already on an invoice: ",
    "Prvo ih uklonite sa fakture (Finansije). Nijedna pošiljka nije promenjena.":
        "First remove them from the invoice (Finance). No shipment was changed.",
    "Poštarina (ne fakturiše se)":
        "Postage (not invoiced)",
    "Kurir (kasni ili greška)":
        "Courier (late or mistake)",
    "Poštarinu snosi kurir…":
        "Courier covers the postage…",
    "Poštarinu snosi kurir, jer kasni ili je pogrešio (broj pošiljaka: {0})?\n\nIznos ostaje upisan, ali se ne fakturiše i ne računa u vaš trošak. Vraća se u izmeni pošiljke, polje „Poštarinu plaća“.":
        "Does the courier cover the postage because of a delay or a mistake (number of shipments: {0})?\n\nThe amount stays entered, but it is not invoiced and not counted in your costs. To undo this, edit the shipment, field “Postage paid by”.",
    # 1.2.8: izbor verzije pri ažuriranju
    "{0} (najnovija, preporučeno)":
        "{0} (latest, recommended)",
    "{0} (objavljena {1})":
        "{0} (published {1})",
    "Nema ispravke iz kasnijih verzija.":
        "Does not include fixes from later versions.",
    "Verzija:":
        "Version:",
    # 1.2.8: provera označenih i pristup po firmi
    "Program pita kurira samo kada vi to zatražite. Podaci se čuvaju posebno za svakog kurira i firmu, u bazi\nna ovom računaru (i u rezervnim kopijama), nešifrovani. Bez njih provera ide preko stranice kurira.":
        "The program asks the courier only when you request it. The data is kept separately for each courier and company,\nin the database on this computer (and in backups), unencrypted. Without it, checking works through the courier's page.",
    "Sve firme (zajednički pristup)":
        "All companies (shared access)",
    "Koristi se zajednički pristup.":
        "The shared access is used.",
    "Proveri označene kod kurira…":
        "Check selected with the courier…",
    "Provera označenih kod kurira":
        "Checking the selected shipments with the courier",
    "Program pita kurira za svaku pošiljku sa spiska. Štiklirani predlozi se upisuju tek na „Upiši štiklirane“.":
        "The program asks the courier about every shipment in the list. Checked suggestions are saved only when you click “Save checked”.",
    "U programu":
        "In the program",
    "Predlog":
        "Suggestion",
    "Kod kurira":
        "At the courier",
    "Upiši štiklirane":
        "Save checked",
    "Čeka se…":
        "Waiting…",
    "Slaže se":
        "Matches",
    "Upisano":
        "Saved",
    "Nije provereno (prekinuto).":
        "Not checked (stopped).",
    "Nema nijedne pošiljke za koju program može da pita kurira.":
        "There is no shipment for which the program can ask the courier.",
    "Provereno: {0} od {1} | predloga: {2} | grešaka: {3} | upisano: {4}":
        "Checked: {0} of {1} | suggestions: {2} | errors: {3} | saved: {4}",
    "Ne proverava se: već je završena.":
        "Not checked: already finished.",
    "Za ovog kurira nema provere u programu.":
        "The program has no check for this courier.",
    "Pristup kuriru nije upisan (Podešavanja, kartica API).":
        "Courier access is not entered (Settings, API tab).",
    "Neočekivana greška ({0}).":
        "Unexpected error ({0}).",
    # 1.2.7: Post Express i kartica „API“
    "Post Express: {0}{1}":
        "Post Express: {0}{1}",
    "Post Express: pošiljka još nema nijedan status.":
        "Post Express: the shipment has no status yet.",
    "Post Express je vratio neočekivan odgovor.":
        "Post Express returned an unexpected response.",
    "Post Express nije dao status. Njihova poruka: {0}":
        "Post Express did not give a status. Their message: {0}",
    "Post Express je vratio grešku{0}. Pokušajte kasnije.":
        "Post Express returned an error{0}. Please try again later.",
    " (privremen status)":
        " (temporary status)",
    "Nisu upisani korisničko ime i lozinka za Post Express (Podešavanja).":
        "No user name and password are entered for Post Express (Settings).",
    "Broj pošiljke nije u obliku Post Express-a (PE123456789RS), pa ne može da se proveri preko API-ja.":
        "The shipment number is not in the Post Express form (PE123456789RS), so it cannot be checked through the API.",
    "Post Express je vratio pošiljku sa drugim brojem ({0}). Proverite broj pošiljke.":
        "Post Express returned a shipment with a different number ({0}). Check the shipment number.",
    "Nema veze sa Post Express-om. Proverite internet vezu i pokušajte ponovo.\n({0})":
        "No connection to Post Express. Check the internet connection and try again.\n({0})",
    "Post Express nije prihvatio korisničko ime i lozinku. Proverite ih u Podešavanjima.":
        "Post Express did not accept the user name and password. Check them in Settings.",
    "Statuse kod kurira program za sada može da pita samo City Express i Post Express. Za kurira {0} koristite „Otvori stranicu za praćenje“.":
        "For now the program can ask only City Express and Post Express for courier statuses. For the courier {0} use “Open tracking page”.",
    "Korisničko ime:":
        "User name:",
    "Lozinka:":
        "Password:",
    "API":
        "API",
    "Pristup je upisan.":
        "Access is entered.",
    "Pristup nije upisan.":
        "Access is not entered.",
    "Ključ daje City Express svojim korisnicima (uz ugovor).":
        "City Express gives the key to its customers (with a contract).",
    "Pristup daje Pošta Srbije firmama sa ugovorom (b2b@posta.rs). Provera je napravljena po njihovoj\ndokumentaciji, ali još nije isprobana sa pravim nalogom.":
        "Pošta Srbije gives access to companies with a contract (b2b@posta.rs). The check was built from their\ndocumentation, but it has not been tried with a real account yet.",
    "Za Post Express upišite i korisničko ime i lozinku (ili oba polja ostavite prazna).":
        "For Post Express enter both the user name and the password (or leave both fields empty).",
    "Za statuse kod City Express-a upišite API ključ koji ste dobili od njih: Datoteka → Podešavanja → API.":
        "For City Express statuses, enter the API key you received from them: File → Settings → API.",
    "Za statuse kod Post Express-a upišite korisničko ime i lozinku koje ste dobili od Pošte Srbije: Datoteka → Podešavanja → API.":
        "For Post Express statuses, enter the user name and password you received from Pošta Srbije: File → Settings → API.",
    "Proveri kod Post Express-a":
        "Check with Post Express",
    "Čeka se odgovor kurira…":
        "Waiting for the courier to answer…",
    "Do tada status možete proveriti na njihovoj stranici („Otvori stranicu za praćenje“).":
        "Until then you can check the status on their page (“Open tracking page”).",
    # 1.2.5: provera statusa preko API-ja City Express-a
    "City Express: {0}{1}":
        "City Express: {0}{1}",
    "Broj pošiljke nije u obliku City Express-a (688 001/12345678), pa ne može da se proveri preko API-ja.":
        "The shipment number is not in the City Express form (688 001/12345678), so it cannot be checked through the API.",
    "City Express je vratio grešku{0}. Pokušajte kasnije.":
        "City Express returned an error{0}. Please try again later.",
    "City Express: pošiljka postoji, ali još nema nijedan status.":
        "City Express: the shipment exists but has no status yet.",
    " — pošiljka je otkazana":
        " — the shipment is canceled",
    "City Express je vratio neočekivan odgovor.":
        "City Express returned an unexpected response.",
    "City Express je vratio pošiljku sa drugim brojem ({0}). Proverite broj pošiljke.":
        "City Express returned a shipment with a different number ({0}). Check the shipment number.",
    "City Express nije prihvatio API ključ. Proverite ključ u Podešavanjima.":
        "City Express did not accept the API key. Check the key in Settings.",
    "City Express ne pronalazi pošiljku sa tim brojem (možda još nije uneta kod njih ili ključ nije za vašu firmu).":
        "City Express cannot find a shipment with this number (it may not be entered on their side yet, or the key is not for your company).",
    "City Express kaže da broj pošiljke nije ispravan.":
        "City Express says the shipment number is not valid.",
    "Nije upisan API ključ za City Express (Podešavanja).":
        "No API key is entered for City Express (Settings).",
    "Nema veze sa City Express-om. Proverite internet vezu i pokušajte ponovo.\n({0})":
        "No connection to City Express. Check the internet connection and try again.\n({0})",
    "Provera statusa preko kurira":
        "Status check through the courier",
    "ključ koji ste dobili od City Express-a":
        "the key you received from City Express",
    "API ključ za City Express:":
        "City Express API key:",
    "Proveri kod City Express-a":
        "Check with City Express",
    "Predlog statusa je označen ispod — proverite ga i kliknite „{0}“.":
        "The suggested status is marked below — check it and click “{0}”.",
    # 1.2.5: prozor „Statusi kod kurira“
    "Statusi kod kurira…":
        "Courier statuses…",
    "Status pošiljke je upisan po statusima kurira.":
        "The shipment status was saved according to the courier's statuses.",
    "U programu: {0}, {1}.":
        "In the program: {0}, {1}.",
    "Vreme":
        "Time",
    "Status kod kurira":
        "Courier status",
    "Statusi kod kurira":
        "Courier statuses",
    "Osveži":
        "Refresh",
    "Upiši predlog":
        "Save suggestion",
    "Pošiljka nije pronađena.":
        "The shipment was not found.",
    "Status u programu se slaže sa kurirom.":
        "The status in the program matches the courier.",
    "Predlog po statusima kurira: {0}, {1}.":
        "Suggestion from the courier's statuses: {0}, {1}.",
    "Kurir još nema nijedan status za ovu pošiljku.":
        "The courier has no status for this shipment yet.",
    # 1.2.5: kartice u Podešavanjima
    "Opšte":
        "General",
    # 1.2.6
    "Kopija pre nadogradnje":
        "Backup before upgrade",
    "Baza nije nadograđena jer kopija pre nadogradnje nije mogla da se napravi (da li ima mesta na disku?):\n{0}":
        "The database was not upgraded because the backup before the upgrade could not be made (is there free disk space?):\n{0}",
    "GitHub nije poslao SHA-256 otisak za ovaj fajl, pa program iz bezbednosnih razloga ne nastavlja. Pokušajte kasnije ili preuzmite novu verziju sa stranice izdanja:\n{0}":
        "GitHub did not send a SHA-256 checksum for this file, so for security reasons the program will not continue. Try again later or download the new version from the releases page:\n{0}",
    "Provera je prekinuta.":
        "The check was stopped.",
    # 1.2.9: kasno isporučene, reklamacija, grafikoni
    "Reklamacija je samo za pošiljke čiju poštarinu snosi kurir. Prvo izaberite Pošiljke → Poštarinu snosi kurir… za: {0}":
        "A claim is only for shipments whose postage the courier covers. First choose Shipments → Courier covers the postage… for: {0}",
    "Za navedene pošiljke isporuka je kasnila ili je došlo do greške. Molimo da nam poštarinu za njih ne fakturišete, a ako je već fakturisana, da je odobrite (umanjite).":
        "The shipments listed were delivered late or handled incorrectly. Please do not invoice us for their postage or, if it has already been invoiced, issue a credit for it.",
    "Ukupna poštarina: {0} RSD":
        "Total postage: {0} RSD",
    "Za firmu (ime i potpis):":
        "For the company (name and signature):",
    "Dana":
        "Days",
    "Datum:":
        "Date:",
    "Isporučene sa zakašnjenjem":
        "Delivered late",
    "Tačan iznos se vidi kada mišem pređete preko grafikona. Kašnjenje se računa samo za pošiljke za koje je zapisan dan isporuke i za one koje još kasne.":
        "Move the mouse over a chart to see the exact amount. Lateness is calculated only for shipments with a recorded delivery day and for those that are still late.",
    "Nema podataka za prikaz.":
        "No data to show.",
    "Grafikoni — {0}":
        "Charts — {0}",
    "Poštarina po mesecima (RSD, plaća pošiljalac)":
        "Postage by month (RSD, paid by sender)",
    "Otkup po mesecima (RSD)":
        "COD by month (RSD)",
    "Prosečna poštarina po pošiljci":
        "Average postage per shipment",
    "Kasni sa isporukom (duže od {0} dana)":
        "Late delivery (more than {0} days)",
    "Prikazano je poslednjih {0} meseci.":
        "The last {0} months are shown.",
    "Prikazano je {0} kurira sa najviše pošiljaka.":
        "The {0} couriers with the most shipments are shown.",
    "Pošiljaka sa poštarinom: {0}":
        "Shipments with postage: {0}",
    "kasnilo {0} od {1}":
        "{0} of {1} late",
    "Reklamacija kuriru…":
        "Claim to the courier…",
    "Grafikoni…":
        "Charts…",
    # 1.2.10: datum isporuke
    "Datum isporuke":
        "Delivery date",
    "Datum slanja ne može biti u budućnosti.":
        "The ship date cannot be in the future.",
    "Datum isporuke ne može biti u budućnosti.":
        "The delivery date cannot be in the future.",
    "Datum isporuke ({0}) je pre datuma slanja ({1}).":
        "The delivery date ({0}) is before the ship date ({1}).",
    "… i još {0}.":
        "… and {0} more.",
    "samo za isporučene; prazno = ne zna se":
        "only for delivered shipments; empty = not known",
    "danas":
        "today",
    "Prazno = današnji datum":
        "Empty = today's date",
    "Ako datum ne izaberete, upisuje se današnji. Pošiljkama koje su već isporučene datum se menja samo ako ga izaberete.":
        "If you do not choose a date, today's date is saved. For shipments already delivered, the date changes only if you choose one.",
    # 1.2.11: praćenje reklamacija
    "Čeka odgovor":
        "Waiting for answer",
    "Priznata":
        "Approved",
    "Odbijena":
        "Rejected",
    "Reklamacija":
        "Claim",
    "Reklamacija:":
        "Claim:",
    "Za reklamaciju":
        "To be claimed",
    "Reklamacije bez odgovora":
        "Claims without an answer",
    "Bez odgovora posle roka":
        "No answer after the deadline",
    "Ove pošiljke su u reklamaciji i ne mogu se obrisati: ":
        "These shipments are on a claim and cannot be deleted: ",
    "Prvo obrišite reklamaciju (Finansije → Reklamacije…).":
        "Delete the claim first (Finance → Claims…).",
    "Reklamacija poštarine br. {0}":
        "Postage claim no. {0}",
    "br. {0} od {1}":
        "no. {0} of {1}",
    "Reklamacija ne postoji.":
        "The claim does not exist.",
    "Datum odgovora ne može biti u budućnosti.":
        "The answer date cannot be in the future.",
    "Datum odgovora je pre datuma reklamacije ({0}).":
        "The answer date is before the claim date ({0}).",
    "Priznati iznos":
        "Approved amount",
    "Priznati iznos mora biti veći od nule. Ako kurir ništa ne priznaje, izaberite „Odbijena“.":
        "The approved amount must be greater than zero. If the courier approves nothing, choose “Rejected”.",
    "{0}: poštarina nije bila upisana, pa upišite priznati iznos.":
        "{0}: the postage was not entered, so enter the approved amount.",
    "{0}: priznati iznos je veći od traženog ({1}).":
        "{0}: the approved amount is higher than the claimed amount ({1}).",
    "obrisano":
        "deleted",
    "Odgovor kurira — reklamacija {0} ({1})":
        "Courier's answer — claim {0} ({1})",
    "Traženo":
        "Claimed",
    "Odgovor":
        "Answer",
    "Priznato":
        "Approved",
    "Datum odgovora":
        "Answer date",
    "Odgovor za označene pošiljke":
        "Answer for the selected shipments",
    "ceo iznos":
        "full amount",
    "Deo iznosa se upisuje za jednu po jednu pošiljku.":
        "Enter a partial amount one shipment at a time.",
    "Upiši odgovor":
        "Save answer",
    "Priznati iznos (RSD)":
        "Approved amount (RSD)",
    "Kurir je odbio reklamaciju (broj pošiljaka: {0}).\n\nVratiti poštarinu na onoga ko ju je plaćao pre? Ako je to pošiljalac, pošiljke ponovo mogu na fakturu. Ako izaberete „Ne“, ostaje da poštarinu snosi kurir.":
        "The courier rejected the claim (shipments: {0}).\n\nShould the postage go back to whoever paid it before? If that is the sender, the shipments can be invoiced again. If you choose “No”, the courier still covers the postage.",
    "Poštarina nije upisana, pa ove pošiljke ostaju na „Kurir“: {0}. Upišite je u izmeni pošiljke.":
        "The postage is not entered, so these shipments stay on “Courier”: {0}. Enter it when editing the shipment.",
    "Reklamacije kuriru":
        "Claims to couriers",
    "Broj":
        "Number",
    "Odbijeno":
        "Rejected",
    "Čeka":
        "Waiting",
    "Odgovor kurira…":
        "Courier's answer…",
    "Nova reklamacija: označite pošiljke u glavnoj tabeli → „Finansije → Reklamacija kuriru…“.":
        "New claim: select shipments in the main table → “Finance → Claim to the courier…”.",
    "Reklamacija: {0}   ·   Traženo: {1}   ·   Priznato: {2}   ·   Odbijeno: {3}   ·   Čeka: {4} RSD":
        "Claims: {0}   ·   Claimed: {1}   ·   Approved: {2}   ·   Rejected: {3}   ·   Waiting: {4} RSD",
    "Obrisati reklamaciju {0}? Brišu se i upisani odgovori kurira. Pošiljke ostaju, a poštarinu i dalje plaća onaj ko je sada upisan. Brisanje se upisuje u istoriju.":
        "Delete claim {0}? The courier's saved answers are deleted too. The shipments stay, and the postage is still paid by whoever is entered now. The deletion is recorded in the history.",
    "Ove pošiljke su već reklamirane:\n\n{0}\n\nNapraviti još jednu reklamaciju?":
        "These shipments have already been claimed:\n\n{0}\n\nMake another claim?",
    "Reklamacija {0} je zapisana (Finansije → Reklamacije…).":
        "Claim {0} has been saved (Finance → Claims…).",
    "odgovor na reklamaciju: {0}":
        "claim answer: {0}",
    "Reklamacije…":
        "Claims…",
    "Reklamacija kasni ako nema odgovora posle:":
        "A claim is late if there is no answer after:",
    "dana od reklamacije":
        "days from the claim",
    "Artikli u paketu":
        "Articles in the package",
    "Bez provere: ":
        "Not checked: ",
    "Broj paketa (komada)":
        "Number of packages (pieces)",
    "Broj paketa mora biti od 1 do {0}.":
        "The number of packages must be from 1 to {0}.",
    "Broj paketa":
        "Number of packages",
    "Cena ovog paketa; prazno = iz cenovnika kurira":
        "Price of this package; empty = from the courier price list",
    "Datum unosa ne može biti u budućnosti.":
        "The entry date cannot be in the future.",
    "Datum unosa":
        "Entry date",
    "Dodaj artikal":
        "Add article",
    "Donja traka":
        "Status bar",
    "Izmeni paket…":
        "Edit package…",
    "Nema pošiljaka u toku: sve su isporučene ili vraćene.":
        "No shipments in progress: all are delivered or returned.",
    "Očitaj statuse":
        "Read statuses",
    "Očitaj sve statuse kod kurira…":
        "Read all statuses from couriers…",
    "Očitavanje svih statusa":
        "Reading all statuses",
    "Paketi":
        "Packages",
    "Pošiljaka u tom mesecu: {0}, paketa: {1}":
        "Shipments in that month: {0}, packages: {1}",
    "Pošiljka bez upisanog broja paketa računa se kao jedan paket.":
        "A shipment without an entered number of packages counts as one package.",
    "Poštarina i otkup":
        "Postage and COD",
    "Prikaži donju traku":
        "Show status bar",
    "Program pita kurira za sve pošiljke koje su još u toku, a ovde prikazuje samo one kod kojih se status promenio.\nŠtiklirane promene se upisuju tek na „Upiši štiklirane“.":
        "The program asks the courier about all shipments still in progress and shows here only those whose status has changed.\nChecked changes are saved only when you click “Save checked”.",
    "Provera redova":
        "Checking rows",
    "Provereno: {0} od {1} | promenjeno: {2} | bez promene: {3} | grešaka: {4} | upisano: {5}":
        "Checked: {0} of {1} | changed: {2} | unchanged: {3} | errors: {4} | saved: {5}",
    "Redosled po unosu (najnovije prvo)":
        "Order of entry (newest first)",
    "Redosled i izbor…":
        "Order and selection…",
    "Podaci u donjoj traci":
        "Items in the status bar",
    "Zaključaj redosled":
        "Lock the order",
    "Redosled se menja i povlačenjem mišem u samoj traci, dok nije zaključan.":
        "You can also change the order by dragging items in the bar itself, unless it is locked.",
    "Pomeri gore":
        "Move up",
    "Pomeri dole":
        "Move down",
    "Štiklirano se vidi u traci, prvi sa spiska je skroz levo:":
        "Checked items are shown in the bar; the first in the list is on the far left:",
    "Sačuvaj paket":
        "Save package",
    "Težina (kg) *":
        "Weight (kg) *",
    "Upisivanje":
        "Saving",
    "Uz praznu težinu otvara prozor za paket: težina, cena i artikli":
        "With an empty weight it opens the package window: weight, price and articles",
    "Zapisati reklamaciju {0} kuriru {1}?\n\nPošiljaka: {2}, traženi iznos: {3} RSD\n\nVideće se u Finansije → Reklamacije…, a PDF možete da sačuvate ili odštampate odmah ili kasnije.":
        "Record claim {0} to courier {1}?\n\nShipments: {2}, amount claimed: {3} RSD\n\nIt will be listed under Finance → Claims…, and you can save or print the PDF now or later.",
    "cena (RSD)":
        "price (RSD)",
    "kucajte šifru ili naziv, pa izaberite":
        "type a code or name, then choose",
    "po cenovniku: {0} × {1}":
        "from the price list: {0} × {1}",
    "prazno = po cenovniku: {0}":
        "empty = from the price list: {0}",
    "zbir cena paketa ({0})":
        "sum of package prices ({0})",
    "{0}. paket — neispravna cena":
        "package {0} — invalid price",
    "{0}. paket":
        "Package {0}",
    "{0}: {1} od {2} ({3}%)":
        "{0}: {1} of {2} ({3}%)",
    "Čitanje fajla":
        "Reading file",
    "Šta kasni":
        "What is late",
    "Najčešće slani artikli":
        "Most shipped articles",
    "Najčešće slani artikli…":
        "Most shipped articles…",
    "Najčešće slani artikli — {0}":
        "Most shipped articles — {0}",
    "Poslato (kom.)":
        "Sent (pcs)",
    "Vraćeno (kom.)":
        "Returned (pcs)",
    "Cela godina":
        "Whole year",
    "Period:":
        "Period:",
    "Excel…":
        "Excel…",
    "Sačuvaj Excel":
        "Save Excel file",
    "Artikala: {0}, poslato komada: {1}, pošiljaka: {2}":
        "Articles: {0}, pieces sent: {1}, shipments: {2}",
    "  ·  bez upisanog artikla: {0}":
        "  ·  without an article: {0}",
    "Pošiljaka bez upisanog artikla: {0}.":
        "Shipments without an article: {0}.",
    "Obriši sve…":
        "Delete all…",
    "Obrisati označene artikle ({0}) iz spiska artikala? Brisanje ne može da se poništi.\n\nVeć unete pošiljke ostaju iste.":
        "Delete the selected articles ({0}) from the list? This cannot be undone.\n\nShipments already entered stay the same.",
    "Obrisati SVE artikle ({0}) iz spiska, i one koji trenutno nisu prikazani? Brisanje ne može da se poništi.\n\nVeć unete pošiljke ostaju iste.":
        "Delete ALL articles ({0}) from the list, including those not shown now? This cannot be undone.\n\nShipments already entered stay the same.",
    "Excel fajl nije napravljen:\n{0}":
        "The Excel file was not created:\n{0}",
    "Excel fajl je sačuvan:":
        "The Excel file is saved:",
    "Ovu bazu je koristila novija verzija programa, pa ova verzija ne može da je otvori. Podaci nisu oštećeni. Pokrenite noviju verziju programa.\n\nBaza: {0}":
        "This database was used by a newer version of the program, so this version cannot open it. The data is not damaged. Run the newer version of the program.\n\nDatabase: {0}",
    "Firma i kurir se ne mogu promeniti dok je pošiljka na dokumentu: {0}. Prvo je uklonite sa njega.":
        "The company and courier cannot be changed while the shipment is on a document: {0}. Remove it from there first.",
    "Red nema datum slanja, a pošiljka sa istom firmom, kurirom, primaocem i iznosima je već uneta {0} — preskače se. Ako je ovo nova pošiljka, upišite joj datum slanja.":
        "The row has no ship date, and a shipment with the same company, courier, recipient and amounts was already entered on {0} — skipped. If this is a new shipment, enter its ship date.",
    "Primalac je promenjen, a iz fajla se ne uvozi: {0}. Ostaje podatak ranijeg primaoca — proverite.":
        "The recipient has changed, but the file does not import: {0}. The previous recipient's details stay — please check.",
}
