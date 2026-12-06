"""Pokretanje aplikacije: `python -m dnevnik` (ili DnevnikBrzePoste.exe).

`--dijagnostika FOLDER` pokreće tehničku proveru (FAZA 0) nad posebnom test bazom u
tom folderu i upisuje izveštaj; korisnička baza se ne dira.
"""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path


def configure_app(app) -> None:
    """Naziv aplikacije i jezička podešavanja sistema za format datuma i brojeva u kontrolama
    (npr. 05.12.2026. na računaru sa srpskim podešavanjima)."""
    import wx

    from dnevnik import APP_NAME

    app.SetAppName(APP_NAME)
    app.locale = wx.Locale(wx.LANGUAGE_DEFAULT)  # referenca mora da živi dok radi aplikacija


def run_app(remove_old: Path | None = None) -> int:
    import wx

    from dnevnik import APP_NAME
    from dnevnik.db.session import open_database
    from dnevnik.paths import database_path
    from dnevnik.ui.main_window import MainFrame

    app = wx.App(False)
    configure_app(app)
    try:
        db = open_database(database_path())
    except Exception:  # noqa: BLE001 - korisniku prikazujemo tačan uzrok
        wx.MessageBox(
            f"Baza podataka ne može da se otvori:\n{database_path()}\n\n{traceback.format_exc(limit=3)}",
            APP_NAME, wx.OK | wx.ICON_ERROR,
        )
        return 1
    from dnevnik.ui import appearance

    with db.session() as s:
        appearance.apply_at_startup(app, appearance.saved_appearance(s))  # pre prvog prozora (Windows)
    import threading

    from dnevnik.services.updates import is_installed, remove_downloaded_installers, remove_old_program

    if remove_old:  # posle ažuriranja: stara verzija se briše čim se potpuno zatvori
        threading.Thread(target=remove_old_program, args=(remove_old,), daemon=True).start()
    if is_installed():  # posle ažuriranja instalacijom: preuzeta instalacija se briše iz privremenog foldera
        threading.Thread(target=remove_downloaded_installers, daemon=True).start()
    frame = MainFrame(db)
    frame.Show()
    app.MainLoop()
    db.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="DnevnikBrzePoste")
    parser.add_argument("--dijagnostika", metavar="FOLDER", type=Path,
                        help="tehnička provera; izveštaj i test baza se upisuju u FOLDER")
    parser.add_argument("--obrisi-staru", metavar="EXE", type=Path, dest="remove_old",
                        help=argparse.SUPPRESS)  # stara verzija posle ažuriranja (zadaje je sam program)
    args = parser.parse_args(argv)
    if args.dijagnostika:
        from dnevnik.diagnostics import run_diagnostics

        return run_diagnostics(args.dijagnostika)
    return run_app(args.remove_old)


if __name__ == "__main__":
    sys.exit(main())
