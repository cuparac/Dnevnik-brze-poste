# 06 — Build na GitHub-u i v0 verzije

Workflow: `.github/workflows/build.yml` (GitHub Actions).

## Kada se pokreće

| Događaj | Šta radi |
|---|---|
| Push na `main` (ili ručno: *Actions → Build → Run workflow*) | Testovi i build za Windows x86, Windows x64, Windows ARM64, macOS arm64 i macOS Intel; dijagnostika zapakovanog programa. Fajlovi su u *Actions → izabrani build → Artifacts* (vidljivi prijavljenim korisnicima GitHub-a, čuvaju se 90 dana). |
| Tag `v0.x.y` | Isto, pa pravi **GitHub Release** označen kao *pre-release*, sa programima (javno dostupni na stranici *Releases*). |

## Šta se pravi

- `DnevnikBrzePoste-<verzija>-windows-x86.exe` — Windows 32-bit (radi i na 64-bit); **jedan portable fajl, bez instalacije**
- `DnevnikBrzePoste-<verzija>-windows-x64.exe` — Windows 64-bit; portable
- `DnevnikBrzePoste-<verzija>-windows-arm64.exe` — Windows na ARM procesoru (gradi se na GitHub-ovom ARM64 Windows-u); portable
- `pokreni-dijagnostiku.bat` — tehnička provera (staviti u isti folder kao `.exe`)
- `DnevnikBrzePoste-<verzija>-macos-arm64.zip`, `...-macos-x64.zip`
- `dijagnostika-*.txt` — rezultat tehničke provere na GitHub-ovim mašinama

Windows build koristi iste skripte kao ručni build (`packaging/build_windows_x86.bat`, `build_windows_x64.bat`, `build_windows_arm64.bat`).

## Pravila za verzije

- Do kompletne aplikacije verzije su **0.x.y** (v0) i izdaju se kao *pre-release*. Verzija 1.0.0 je stabilna verzija na kraju razvoja.
- Verzija se menja u `src/dnevnik/__init__.py` (`__version__`). Tag mora biti isti: verzija `0.1.0` → tag `v0.1.0` (workflow inače prekida izdanje).
- Predlog numeracije: `0.0.x` za FAZU 0, `0.1.x` za FAZU 1, `0.2.x` za FAZU 2 itd.
- Izdanje se pravi samo kada vlasnik to zatraži.

## Ograničenja

- GitHub nema 32-bitne Windows mašine. 32-bitni program se tamo gradi i pokreće kao 32-bitni proces na 64-bitnom Windows Server-u. To proverava pakete i program, ali **ne zamenjuje test na stvarnom Windows 10 32-bit računaru**.
- Programi nisu digitalno potpisani (Windows SmartScreen i macOS upozoravaju pri prvom pokretanju).
