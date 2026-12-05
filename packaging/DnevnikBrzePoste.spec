# PyInstaller specifikacija.
#   Windows (x86 i x64): JEDAN portable .exe (bez instalacije).
#   macOS (arm64 i x86_64): DnevnikBrzePoste.app.
# Pokretanje iz korena projekta:  pyinstaller --noconfirm --clean packaging/DnevnikBrzePoste.spec
# Arhitektura build-a = arhitektura Python-a kojim se pokreće (32-bitni Python -> 32-bitni program).
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
SRC = ROOT / "src"

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(SRC)],
    datas=[
        (str(SRC / "dnevnik" / "migrations"), "dnevnik/migrations"),
        (str(SRC / "dnevnik" / "resources"), "dnevnik/resources"),  # ikona prozora
    ],
    hiddenimports=["dnevnik.diagnostics", "sqlalchemy.dialects.sqlite", "logging.config"],
    # numpy stiže samo kao zavisnost wxPython-a; programu ne treba. Mora ostati isključen: openpyxl ga
    # učitava ako postoji, a numpy 2.x traži procesor sa SSE4.2 (x86-64-v2) i ruši program na starijim
    # procesorima pri pokretanju (prijava sa Windows 10 32-bit, v0.2.0).
    excludes=["tkinter", "pytest", "numpy"],
    noarchive=False,
)
pyz = PYZ(a.pure)
ICONS = ROOT / "packaging" / "icons"  # pravi ih packaging/make_icons.py iz izvor-ikone.png

if sys.platform == "win32":
    # Jedan fajl: pri pokretanju se raspakuje u privremeni folder i po izlasku briše.
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="DnevnikBrzePoste",
        console=False,  # klasična aplikacija, bez konzolnog prozora
        upx=False,
        icon=str(ICONS / "DnevnikBrzePoste.ico"),
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="DnevnikBrzePoste",
        console=False,
        upx=False,
    )
    coll = COLLECT(exe, a.binaries, a.datas, name="DnevnikBrzePoste", upx=False)
    app = BUNDLE(
        coll,
        name="DnevnikBrzePoste.app",
        bundle_identifier="rs.dnevnikbrzeposte.app",
        icon=str(ICONS / "DnevnikBrzePoste.icns"),
        info_plist={"CFBundleDisplayName": "Dnevnik brze pošte", "NSHighResolutionCapable": True},
    )
