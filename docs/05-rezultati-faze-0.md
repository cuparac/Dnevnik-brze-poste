# 05 — Rezultati FAZE 0 (tehnička provera)

_Datum: 2026-12-05. Razvojni računar: Mac Apple Silicon, macOS 27.2.1, Python 3.15.2._

## Pregled

| Platforma | Build | Automatski testovi | Dijagnostika | Normalno pokretanje | Status |
|---|---|---|---|---|---|
| **Windows 10 32-bit** | ✅ portable `.exe` v0.0.1 (GitHub Actions) | ✅ 44/44 (na GitHub-u) | ✅ **sve prošlo na stvarnom Windows 10 32-bit** (build 19045, 32-bitni Windows i proces), 173 MB | ✅ vlasnik isprobao | **Potvrđeno** 2026-12-05; vlasnik prijavio 2 primedbe (ispravljene u 0.0.2, vidi dole) |
| Windows 64-bit | ✅ portable `.exe` (GitHub Actions) | ✅ 44/44 | ✅ sve prošlo, 265 MB | ⏳ | Potvrđeno na GitHub-ovom Windows Server-u; ručno pokretanje nije provereno |
| macOS Apple Silicon | ✅ PyInstaller `.app`, 86 MB | ✅ 44/44 | ✅ sve prošlo | ✅ otvara se, pravi bazu | Potvrđeno |
| macOS Intel (x86_64) | ✅ PyInstaller `.app` | ✅ 44/44 | ✅ sve prošlo | ✅ | Potvrđeno preko Rosetta-e i na stvarnom Intel runner-u na GitHub-u (44/44, dijagnostika prošla, 315 MB) |

## Šta je potvrđeno za Windows 32-bit bez Windows računara

- Sve zavisnosti postoje kao gotovi 32-bitni paketi za Python 3.15: `pip download --platform win32 --python-version 3.15 --only-binary=:all:` je uspešno razrešio sve pakete (wxPython, SQLAlchemy, Pillow, numpy, MarkupSafe, charset-normalizer kao `cp315-win32`; ostali su čist Python). Nijedan paket se ne kompajlira.
- Zvanični 32-bitni Python 3.15.2 instaler postoji na python.org.
- PyInstaller 6.22.3 ima win32 paket.

**Ovo nije dokaz da program radi na 32-bitnom Windows-u.** Dokaz je samo test po protokolu.

## Test na stvarnom Windows 10 32-bit (vlasnik, 2026-12-05, v0.0.1)

Ceo izveštaj: `docs/rezultati/dijagnostika-windows10-32bit-v0.0.1.txt`.

| Provera | Vreme |
|---|---|
| Kreiranje baze i migracija | 0,09 s |
| Upis 50.000 test zapisa | 1,04 s |
| Učitavanje svih 50.000 i zbirovi | 0,40 s |
| Filter firma + godina, pretraga | 0,15 s |
| PDF, 2000 redova | 3,39 s |
| Excel, 50.000 redova | 11,55 s |
| Rezervna kopija i integritet | 0,29 s |
| Glavni prozor sa 50.000 redova | otvoren za 0,86 s |
| **Najveća upotreba memorije** | **173 MB** (granica 32-bitnog procesa je 2 GB) |

Primedbe vlasnika posle ručnog isprobavanja:
1. **Datum nije bio dan.mesec.godina** u formi „Nova pošiljka“: Windows polje za datum (DatePickerCtrl) prati regionalna podešavanja sistema (npr. engleski: mesec/dan/godina). Ispravljeno u 0.0.2: datum je tekstualno polje koje uvek koristi `dd.mm.gggg.` (prihvata i `5.12.`, `5.12.26`), uz dugme „Kalendar…“ za izbor mišem. Tabela, PDF i Excel su već prikazivali `dd.mm.gggg.`.
2. **City Express broj pošiljke** počinje samo sa 688001, 688002 ili 688005. Ispravljeno u 0.0.2: kada se izabere City Express, pored polja „Broj pošiljke“ bira se početak (688001/688002/688005), a kuca se ostatak broja; servis odbija City Express broj sa drugim početkom. Početci se čuvaju u bazi uz kurirsku službu (migracija `0002`), pa se isto pravilo kasnije može zadati i drugim kuririma.

Napomena: snimak prozora koji pravi dijagnostika (`dijagnostika_prozor.png`) na Windows-u ispada skoro prazan, jer se prozor snima pre nego što ga Windows iscrta. To je ograničenje načina snimanja u dijagnostici, ne programa; vlasnik je prozor stvarno koristio.

## Automatski testovi (pytest) — 75 testova u verziji 0.0.2, svi prolaze (v0.0.1: 44)

| Oblast | Testovi |
|---|---|
| Novac | parsiranje srpskog formata, zaokruživanje na pare, odbijanje float-a i neispravnog unosa, tačan zbir (0,10 + 0,20 = 0,30), prikaz `1.250,50` |
| Baza | kreiranje pri prvom pokretanju, Alembic migracija, početne kurirske službe, trajnost posle ponovnog otvaranja, novac kao `INTEGER` u parama, strani ključevi |
| Pošiljke | obavezna polja, poštarina obavezna kada plaća pošiljalac, otkup prazno → 0, negativni iznosi odbijeni, arhivirana firma odbijena, filter po firmi i „Sve firme“, filter po godini, pretraga, numeričko sortiranje iznosa, zbirovi (poštarina i otkup odvojeno) |
| Opterećenje | 50.000 zapisa: upis 0,31 s, učitavanje svih 0,16 s, filter + zbir 0,03 s (Apple Silicon) |
| PDF / Excel | PDF više strana sa ugrađenim fontom koji ima č ć š ž đ; Excel sa zaglavljem, brojevnim formatom iznosa i srpskim slovima |
| Backup | ispravna kopija sa proverom integriteta; greška za nepostojeći folder |
| Datum (0.0.2) | uvek dan.mesec.godina, kratki oblici, odbijanje nepostojećih datuma i američkog redosleda |
| City Express (0.0.2) | dozvoljeni početci 688001/688002/005, odbijanje drugih, broj bez razmaka, pretraga sa razmacima, nadogradnja baze iz 0.0.1 bez gubitka podataka |
| Prozor (wxPython) | polje datuma, kalendar, izbor početka broja, prazan start, unos firme i pošiljke kroz prave forme, validacija ne čuva ništa, promena firme osvežava tabelu, sortiranje klikom na zaglavlje, podešavanje aplikacije pri startu |

## Dijagnostika zapakovanog programa (macOS arm64)

```
[OK] Kreiranje SQLite baze i migracija (0.01 s)
[OK] Upis test zapisa (opterećenje) (0.35 s) — 50000 test zapisa
[OK] Učitavanje svih pošiljaka i zbirova (0.15 s)
[OK] Filter po firmi i godini, pretraga (0.05 s)
[OK] PDF izveštaj (ReportLab) (0.78 s) — 2000 redova
[OK] Excel izvoz (openpyxl) (2.36 s) — 50000 redova
[OK] Rezervna kopija i provera integriteta (0.08 s)
[OK] Glavni prozor (wxPython) sa svim zapisima — otvoren za 0.24 s, 50000 redova
REZULTAT: SVE PROVERE SU PROŠLE
```

## Problemi pronađeni i ispravljeni tokom FAZE 0

1. **Memorija:** prva verzija dijagnostike je imala vrh od 663 MB. Excel izvoz je prebačen na pisanje red po red (write-only), redovi tabele koriste `slots`, test zapisi se upisuju u delovima. Dijagnostika sada: oko 470 MB (macOS arm64, više koraka sa 50.000 zapisa u istom procesu). Sama aplikacija sa 50.000 zapisa: oko 315 MB na macOS-u, od čega je oko 164 MB osnovna potrošnja wxPython-a na macOS-u. Na 32-bitnom Windows-u očekuje se manje; **stvarni broj daje dijagnostika na tom računaru** (granica 32-bitnog procesa je 2 GB).
2. **Pad pri pokretanju zapakovanog programa:** `wx.UILocale` ne postoji u wxPython 4.3.2. Ispravljeno na `wx.Locale(wx.LANGUAGE_DEFAULT)` i dodat automatski test za podešavanje aplikacije pri startu. Otkriveno samo zato što je zapakovani program pokrenut ručno, ne samo dijagnostika.
3. **UI testovi na Windows-u (GitHub):** 4 testa su visila/padala jer su otvarala modalne dijaloge. Forme sada imaju `save()` koji testovi zovu direktno; posle toga 44/44 na svim platformama.
4. **Memorija na Windows x64:** dijagnostika je prikazivala „0 MB“ jer ctypes poziv nije imao zadate tipove za 64-bitni HANDLE. Ispravljeno i potvrđeno na GitHub-u (Windows x64: 265 MB).
5. **Test za PDF font:** ReportLab ugrađuje font pod pravim imenom (Arial); test je ispravljen da proverava ugrađen TrueType font.

## Poznata ograničenja i rizici

| # | Ograničenje | Uticaj | Predlog |
|---|---|---|---|
| 2 | PDF koristi sistemski font (Windows: Arial/Tahoma/Segoe UI; macOS: Arial) | Ako fonta nema, PDF javlja grešku umesto pogrešnih slova | Na standardnom Windows 10 Arial uvek postoji; u FAZI 1 razmotriti ugrađen font slobodne licence |
| 3 | Windows program je jedan portable `.exe`: pri svakom pokretanju se raspakuje u privremeni folder, pa je start nešto sporiji nego kod instalirane verzije | Mali | Izmeriti na 32-bitnom računaru; ako je start spor, alternativa je portable folder (zip) umesto jednog fajla |
| 4 | macOS build nije potpisan (Apple Developer nalog) | Na drugom Mac-u sistem upozorava pri prvom pokretanju | Potpisivanje u završnoj fazi, ako postoji nalog |
| 5 | Intel Mac proveren preko Rosetta-e i na GitHub Intel runner-u, ne na ličnom računaru | Mali | — |
| 6 | Program nije digitalno potpisan | Windows SmartScreen upozorava pri prvom pokretanju | Potpisivanje sertifikatom u završnoj fazi, ako vlasnik nabavi sertifikat |

## Zaključak

Na macOS-u (arm64 i x86_64) prototip radi kao samostalna aplikacija. GitHub pravi portable `.exe` za Windows 32 i 64-bit; 32-bitni program prolazi testove i dijagnostiku kao 32-bitni proces na 64-bitnom Windows-u (176 MB). **Na stvarnom Windows 10 32-bit računaru sve provere su prošle (173 MB, sve operacije sa 50.000 zapisa ispod 12 s).** Predlog: wxPython 4.3.2 + Python 3.15 kao konačna tehnologija; čeka se odobrenje vlasnika.
