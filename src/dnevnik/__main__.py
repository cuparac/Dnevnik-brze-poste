"""Pokretanje aplikacije: `python -m dnevnik` (ili DnevnikBrzePoste.exe).

`--dijagnostika FOLDER` pokreće tehničku proveru (FAZA 0) nad posebnom test bazom u
tom folderu i upisuje izveštaj; korisnička baza se ne dira.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

from dnevnik.i18n import tr

_T0 = time.perf_counter()  # početak rada Python dela programa (merenje pokretanja, FAZA 5)


def configure_app(app) -> None:
    """Naziv aplikacije i jezička podešavanja sistema za format datuma i brojeva u kontrolama
    (npr. 05.12.2026. na računaru sa srpskim podešavanjima)."""
    import wx

    from dnevnik import APP_NAME

    app.SetAppName(APP_NAME)
    app.locale = wx.Locale(wx.LANGUAGE_DEFAULT)  # referenca mora da živi dok radi aplikacija


def _finish_measure(path: Path, marks: dict, db) -> None:
    """Merenje pokretanja: upisuje vreme kada je glavni prozor prikazan i faze, pa odmah završava program
    (bez automatske kopije pri zatvaranju; koristi se samo nad test bazom dijagnostike)."""
    marks["prikazan"] = time.perf_counter() - _T0
    path.write_text(json.dumps({"ready_wall": time.time(), "faze": marks}), encoding="utf-8")
    db.close()
    os._exit(0)


def run_app(remove_old: Path | None = None, measure: Path | None = None, db_path: Path | None = None,
            after_update: bool = False) -> int:
    marks: dict[str, float] = {"start": 0.0}
    import wx

    marks["wx"] = time.perf_counter() - _T0
    from dnevnik import APP_NAME, i18n
    from dnevnik.paths import database_path

    db_path = db_path or database_path()
    i18n.set_language(i18n.saved_language(db_path))  # pre ostalih modula: nazivi se prave pri njihovom učitavanju
    from dnevnik.db.session import NewerDatabaseError, open_database
    from dnevnik.ui.main_window import MainFrame

    marks["kod"] = time.perf_counter() - _T0
    app = wx.App(False)
    configure_app(app)
    instance = None
    if measure is None:  # merenje dijagnostike radi nad svojom test bazom i samo se zatvara
        from dnevnik import single_instance

        # Posle ažuriranja stara verzija se još zatvara: sačekati je.
        wait = single_instance.UPDATE_WAIT_S if (remove_old or after_update) else single_instance.NORMAL_WAIT_S
        instance = single_instance.acquire(db_path, wait)
        if instance is None:
            wx.MessageBox(single_instance.ALREADY_RUNNING, APP_NAME, wx.OK | wx.ICON_INFORMATION)
            return 0
    from dnevnik import errorlog

    errorlog.install(Path(db_path).parent)  # neočekivane greške → greske.log pored baze + prozor
    try:
        db = open_database(db_path)
    except NewerDatabaseError as err:
        wx.MessageBox(str(err), APP_NAME, wx.OK | wx.ICON_ERROR)
        return 1
    except Exception:  # noqa: BLE001 - korisniku prikazujemo tačan uzrok
        wx.MessageBox(
            tr("Baza podataka ne može da se otvori:\n{0}\n\n{1}", db_path, traceback.format_exc(limit=3)),
            APP_NAME, wx.OK | wx.ICON_ERROR,
        )
        return 1
    marks["baza"] = time.perf_counter() - _T0
    from dnevnik.ui import appearance

    with db.session() as s:
        appearance.apply_at_startup(app, appearance.saved_appearance(s))  # pre prvog prozora (Windows)
    import threading

    from dnevnik.services.updates import is_installed, remove_downloaded_installers, remove_old_program

    if remove_old:  # posle ažuriranja: stara verzija se briše čim se potpuno zatvori
        threading.Thread(target=remove_old_program, args=(remove_old,), daemon=True).start()
    if is_installed() and measure is None:  # posle ažuriranja instalacijom: brisanje preuzete instalacije
        threading.Thread(target=remove_downloaded_installers, daemon=True).start()
    frame = MainFrame(db)
    frame.Show()
    marks["prozor"] = time.perf_counter() - _T0
    if measure is not None:
        wx.CallAfter(_finish_measure, measure, marks, db)
    else:
        frame.start_update_check()  # u pozadini, posle otvaranja prozora (može se isključiti u meniju Pomoć)
    app.MainLoop()
    db.close()
    del instance  # brava se pušta tek posle zatvaranja baze
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="DnevnikBrzePoste")
    parser.add_argument("--dijagnostika", metavar="FOLDER", type=Path,
                        help="tehnička provera; izveštaj i test baza se upisuju u FOLDER")
    parser.add_argument("--zapisa", metavar="N", type=int, default=None,
                        help=argparse.SUPPRESS)  # broj test pošiljaka u dijagnostici (GitHub: i 200.000)
    parser.add_argument("--obrisi-staru", metavar="EXE", type=Path, dest="remove_old",
                        help=argparse.SUPPRESS)  # stara verzija posle ažuriranja (zadaje je sam program)
    parser.add_argument("--posle-azuriranja", action="store_true", dest="after_update",
                        help=argparse.SUPPRESS)  # nova verzija čeka da se stara zatvori (jedno pokretanje)
    # Merenje pokretanja (koristi ga dijagnostika, samo nad svojom test bazom).
    parser.add_argument("--meri-pokretanje", metavar="FAJL", type=Path, dest="measure", help=argparse.SUPPRESS)
    parser.add_argument("--baza", metavar="FAJL", type=Path, dest="db_path", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.dijagnostika:
        from dnevnik.diagnostics import run_diagnostics

        return run_diagnostics(args.dijagnostika, *([args.zapisa] if args.zapisa else []))
    if args.measure and not args.db_path:
        parser.error("--meri-pokretanje traži --baza (merenje nikad ne radi nad korisničkom bazom)")
    return run_app(args.remove_old, args.measure, args.db_path, args.after_update)


if __name__ == "__main__":
    sys.exit(main())
