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
    datas=[(str(SRC / "dnevnik" / "migrations"), "dnevnik/migrations")],
    hiddenimports=["dnevnik.diagnostics", "sqlalchemy.dialects.sqlite", "logging.config"],
    excludes=["tkinter", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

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
        info_plist={"CFBundleDisplayName": "Dnevnik brze pošte", "NSHighResolutionCapable": True},
    )
