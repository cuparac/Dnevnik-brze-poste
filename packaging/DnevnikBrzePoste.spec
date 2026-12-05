# PyInstaller specifikacija — ista za Windows (x86 i x64) i macOS (arm64 i x86_64).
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

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DnevnikBrzePoste",
    console=False,  # klasična aplikacija, bez konzolnog prozora
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="DnevnikBrzePoste", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="DnevnikBrzePoste.app",
        bundle_identifier="rs.dnevnikbrzeposte.app",
        info_plist={"CFBundleDisplayName": "Dnevnik brze pošte", "NSHighResolutionCapable": True},
    )
