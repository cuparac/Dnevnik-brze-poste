"""Lokacije podataka aplikacije na svakom operativnom sistemu."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dnevnik import APP_DIR_NAME

DB_FILE_NAME = "dnevnik.sqlite3"


def data_dir() -> Path:
    """Folder sa bazom. Promenljiva DNEVNIK_DATA_DIR ima prednost (testovi, dijagnostika)."""
    override = os.environ.get("DNEVNIK_DATA_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_DIR_NAME


def database_path() -> Path:
    return data_dir() / DB_FILE_NAME


def resource_dir() -> Path:
    """Folder paketa `dnevnik` (radi i u PyInstaller build-u)."""
    return Path(__file__).resolve().parent


def icon_path() -> Path:
    """Ikona prozora (više veličina u jednom .ico fajlu)."""
    return resource_dir() / "resources" / "icon.ico"


def changelog_path() -> Path:
    """Spisak izmena po verzijama (IZMENE.md). U zapakovanom programu je među resursima, iz izvornog koda je u
    korenu projekta (isti fajl od kog se pravi opis izdanja na GitHub-u)."""
    bundled = resource_dir() / "resources" / "IZMENE.md"
    return bundled if bundled.is_file() else resource_dir().parent.parent / "IZMENE.md"


def manual_path(language: str | None = None) -> Path:
    """Korisničko uputstvo (HTML sa slikama), isporučuje se uz program — na jeziku programa ili na zadatom jeziku.
    Ako engleskog nema, vraća srpsko."""
    from dnevnik import i18n

    folder = resource_dir() / "resources" / "uputstvo"
    english = folder / "index-en.html"
    if (language or i18n.language()) == i18n.ENGLISH and english.is_file():
        return english
    return folder / "index.html"
