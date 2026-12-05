# 01 — Izbor GUI frameworka i Windows 32-bit kompatibilnost (FAZA 0)

_Provera: 2026-12-05, direktno iz PyPI metapodataka (koji paketi postoje za koju platformu) i python.org. Ovo je provera dostupnosti paketa; **stvarno pokretanje na 32-bitnom Windows-u još nije urađeno**._

## 1. Napomena o platformi

Windows 11 ne postoji u 32-bitnoj verziji. Ciljna 32-bitna platforma je zato u praksi **Windows 10 32-bit**. Windows 11 se pokriva 64-bitnom verzijom.

## 2. Python za Windows 32-bit

| Stavka | Nalaz |
|---|---|
| Zvanični 32-bitni Python instaler | Postoji za 3.14.10 i 3.15.2 (python.org) |
| Python na razvojnom Mac-u | 3.15.2, universal2 (arm64 + x86_64) — omogućava i Intel build na ovom Mac-u preko Rosetta-e |
| **Predlog** | **Python 3.15** na svim platformama (sve zavisnosti imaju 32-bitne pakete za 3.15; rezerva je 3.14) |

## 3. GUI frameworci — dostupnost za Windows 32-bit

| Framework | Poslednja verzija | Windows 32-bit paket | Zaključak |
|---|---|---|---|
| **PySide6** (Qt 6) | 6.12.1 | **Ne postoji — nijedna verzija nikad nije imala win32 paket** (samo win_amd64, win_arm64) | ❌ Ne ispunjava obavezan zahtev |
| PyQt6 (Qt 6) | 6.12.1 | Ne postoji | ❌ |
| PySide2 (Qt 5.15) | 5.15.2.1 (2021) | Da, ali samo za Python ≤ 3.10 (Python 3.10 je van podrške od oktobra 2026) | ❌ Zastarelo, bez održavanja |
| PyQt5 (Qt 5.15) | 5.15.11 | Da, ali Qt biblioteke za win32 postoje samo u verziji 5.15.2 iz 2020. Licenca GPL v3 ili komercijalna. | ⚠️ Zastarelo, licenca problematična za distribuciju |
| **wxPython** | 4.3.2 | **Da — za Python 3.10–3.15**; takođe macOS arm64 i x86_64, Windows 64-bit | ✅ **Preporuka** |
| Tkinter (ttk) | deo Python-a | Da (ugrađen u 32-bitni Python, nema dodatnih paketa) | ✅ Rezervna opcija |

Qt 6 kao osnova PySide6 ne podržava 32-bitni Windows, pa nijedna verzija PySide6 ne može da ispuni zahtev.

## 4. Ostale zavisnosti — Windows 32-bit

| Biblioteka | Verzija | Win32 | Napomena |
|---|---|---|---|
| SQLite | deo Python-a | ✅ | Bez posebnog servera |
| SQLAlchemy 2.x | 2.1.10 | ✅ (cp314, cp315 win32) | `greenlet` je potreban samo za asyncio, koji ne koristimo |
| Alembic | 1.20.1 | ✅ čist Python | |
| openpyxl | 3.1.5 | ✅ čist Python | |
| ReportLab | 5.1.3 | ✅ čist Python | Zavisi od Pillow (win32 ✅) i charset-normalizer (win32 ✅) |
| PyInstaller | 6.22.3 | ✅ win32 | **Ne pravi build za drugu platformu**: Windows 32-bit build mora da se napravi na Windows-u, sa 32-bitnim Python-om |
| pytest | 9.2.0 | ✅ čist Python | |

## 5. Poređenje kandidata

| Kriterijum | wxPython | Tkinter (ttk) |
|---|---|---|
| 1. Pouzdan rad na Windows 32-bit | Zvanični 32-bitni paketi, aktivno održavanje | Ugrađen u Python, najmanje zavisnosti |
| 2. Moderan, pregledan poslovni izgled | **Prave Windows (i macOS) kontrole** — izgleda kao klasična aplikacija tog sistema | Izgled je zastareo, osim uz dodatne teme |
| Velika tabela (desetine hiljada zapisa) | `wx.grid` sa virtuelnim modelom: prikazuje samo vidljive redove; podržava sortiranje, promenu širine i redosleda kolona | `ttk.Treeview` sporiji sa mnogo redova; virtualizacija se pravi ručno |
| 3. Rad sa SQLite | Nezavisno od GUI-ja (SQLAlchemy) | Isto |
| 4. Pakovanje (PyInstaller) | Podržano | Podržano |
| 5. Održavanje | Velika biblioteka gotovih kontrola (grid, datumi, autocomplete) | Mnogo kontrola se pravi ručno |
| 6. Windows 64-bit i macOS | Da (isti kod) | Da (isti kod) |
| Licenca | wxWindows Library Licence (dozvoljava distribuciju zatvorenog koda) | PSF |

**Predlog:** wxPython, sa Tkinter-om kao rezervom ako test na stvarnom 32-bitnom sistemu ne prođe. Ista biblioteka radi na svim platformama, pa nisu potrebni različiti frameworci. Poslovna logika i baza su i inače odvojeni od GUI-ja (vidi `02-arhitektura.md`), pa bi i eventualna promena GUI-ja zahvatila samo `ui` paket.

**Konačni izbor se donosi tek posle uspešnog testa prototipa na stvarnom Windows 10 32-bit sistemu i odobrenja vlasnika.**

## 6. Šta je potrebno za Windows 32-bit build i test

- PyInstaller ne može da napravi Windows build na Mac-u. Build se pravi na Windows računaru (32-bitni ili 64-bitni Windows) sa **32-bitnim Python-om**.
- Test mora da bude na **stvarnom Windows 10 32-bit** sistemu.
- Za to je pripremljen `packaging/build_windows_x86.bat` (u prototipu): instalira zavisnosti u virtuelno okruženje i pravi samostalni `.exe`.
