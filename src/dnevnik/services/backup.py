"""Rezervna kopija baze na lokaciju koju izabere korisnik."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path


class BackupError(RuntimeError):
    pass


def integrity_ok(db_file: Path) -> bool:
    con = sqlite3.connect(f"file:{Path(db_file).as_posix()}?mode=ro", uri=True)
    try:
        return con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        con.close()


def create_backup(db_file: Path, target_dir: Path) -> Path:
    """Pravi ispravnu kopiju i dok je baza otvorena (SQLite backup API) i proverava je."""
    db_file, target_dir = Path(db_file), Path(target_dir)
    if not db_file.is_file():
        raise BackupError(f"Baza ne postoji: {db_file}")
    if not target_dir.is_dir():
        raise BackupError(f"Folder za rezervnu kopiju ne postoji: {target_dir}")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = target_dir / f"dnevnik_backup_{stamp}.sqlite3"
    n = 1
    while target.exists():
        target = target_dir / f"dnevnik_backup_{stamp}_{n}.sqlite3"
        n += 1
    src = sqlite3.connect(str(db_file))
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    if not integrity_ok(target):
        target.unlink(missing_ok=True)
        raise BackupError("Provera integriteta rezervne kopije nije uspela; kopija je obrisana.")
    return target
