# 04 — Protokol testa: Windows 32-bit (obavezno) i Windows 64-bit

Cilj: potvrditi **stvarnim pokretanjem** da prototip radi na Windows 10 32-bit. Build sam po sebi nije dokaz.

## Korak 1 — Build (na bilo kom Windows 10/11 računaru)

PyInstaller ne može da napravi Windows program na Mac-u, pa se build radi na Windows-u.

1. Instalirati **Python 3.15 za Windows, 32-bit** sa python.org („Windows installer (32-bit)“). Za x64 build dodatno i 64-bitni.
2. Instalirati **Inno Setup 6** (jrsoftware.org) — za instalacioni paket.
3. Kopirati na taj računar `build/prenos/DnevnikBrzePoste-FAZA0-za-Windows.zip` (izvorni kod bez lokalnih okruženja i build-ova) i raspakovati ga, npr. u `C:\DnevnikBrzePoste`. Putanja ne treba da sadrži zagrade.
   - Ako komanda `py` ne postoji, pre pokretanja skripte u istom Command Prompt prozoru zadati: `set BASE_PYTHON=C:\Putanja\do\python.exe` (putanja do 32-bitnog Python-a 3.15, bez razmaka).
4. U folderu projekta pokrenuti:
   - `packaging\build_windows_x86.bat` → 32-bitni program i instaler
   - `packaging\build_windows_x64.bat` → 64-bitni program i instaler
5. Skripta sama: pravi virtuelno okruženje, instalira zavisnosti, **pokreće sve automatske testove** (prekida build ako ne prođu), pravi program i instaler.
6. Rezultat: `build\installer\DnevnikBrzePoste-0.0.1-x86-setup.exe` (i `-x64-setup.exe`).

Zabeležiti: da li su testovi prošli (broj na kraju, npr. „44 passed“) i da li je instaler napravljen.

## Korak 2 — Test na stvarnom Windows 10 32-bit računaru

0. Potvrditi da je sistem 32-bitni: *Settings → System → About → System type: „32-bit operating system“*.
1. Pokrenuti `DnevnikBrzePoste-0.0.1-x86-setup.exe` i instalirati.
2. Iz Start menija pokrenuti **„Dnevnik brze pošte – tehnička provera (FAZA 0)“**.
   - Radi nad posebnom test bazom; korisnička baza se ne dira.
   - Traje do nekoliko minuta (50.000 test zapisa, PDF, Excel, backup, prozor).
   - Rezultat je u `Dokumenti\DnevnikBrzePoste-dijagnostika\`: `dijagnostika.txt`, `dijagnostika.pdf`, `dijagnostika.xlsx`, `dijagnostika_prozor.png` i rezervna kopija.
   - U `dijagnostika.txt` red „Windows arhitektura“ mora pokazati **„32-bitni Windows“**, a red „Python“ — **„proces je 32-bitni“**.
3. Pokrenuti običnu aplikaciju **„Dnevnik brze pošte“** i ručno proveriti:

| # | Provera | Očekivano | Rezultat |
|---|---|---|---|
| 1 | Pokretanje | Glavni prozor se otvara bez prijave, za nekoliko sekundi | |
| 2 | Nova firma | „Nova firma“ → naziv „Test Šabac“ → Sačuvaj; firma izabrana u polju „Firma“ | |
| 3 | Validacija | „Nova firma“ sa PIB „123“ → poruka „PIB mora imati tačno 9 cifara.“ | |
| 4 | Nova pošiljka | Primalac „Đura Jakšić“, poštarina „350,00“, otkup „1.000,00“, broj „688 001/12345678“ → red u tabeli | |
| 5 | Enter | U formi pošiljke Enter prelazi na sledeće polje | |
| 6 | Datum | Datum slanja je u srpskom formatu (ako je Windows podešen na srpski) | |
| 7 | Primalac plaća | Izbor „Primalac“ → oznaka „Poštarina (ako je poznata)“; čuvanje bez poštarine uspeva | |
| 8 | Više firmi | Druga firma + pošiljka; izbor firme menja tabelu; „Sve firme“ prikazuje sve | |
| 9 | Pretraga | Kucanje „12345678“ u pretragu filtrira tabelu | |
| 10 | Sortiranje i kolone | Klik na zaglavlje sortira; kolone se mogu razvlačiti i premeštati | |
| 11 | PDF | „PDF izveštaj“ → fajl se otvara, srpska slova ispravna, landscape, „Strana 1“ | |
| 12 | Excel | „Excel izvoz“ → otvara se u Excel-u ili LibreOffice-u, iznosi su brojevi | |
| 13 | Rezervna kopija | „Rezervna kopija“ → izabrati folder → poruka o uspehu, fajl postoji | |
| 14 | Trajnost | Zatvoriti i ponovo pokrenuti aplikaciju → podaci su tu | |
| 15 | Deinstalacija | Deinstalacija radi; baza u `%APPDATA%\DnevnikBrzePoste` ostaje | |

4. Poslati: `dijagnostika.txt`, `dijagnostika_prozor.png`, popunjenu tabelu i eventualne poruke o greškama (snimak ekrana).

## Korak 3 — Windows 64-bit

Isti postupak sa `DnevnikBrzePoste-0.0.1-x64-setup.exe` na 64-bitnom Windows 10 ili 11 (dovoljni su dijagnostika i stavke 1, 4, 11, 12).

**Dodatno:** 32-bitni instaler (x86) treba da radi i na 64-bitnom Windows-u. Ako je moguće, pokrenuti i njega na 64-bitnom računaru (dijagnostika će pokazati „64-bitni Windows“ i „proces je 32-bitni“).
