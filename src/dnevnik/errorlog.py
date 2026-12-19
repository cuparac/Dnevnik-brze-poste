"""Dnevnik grešaka (FAZA 5e): neočekivana greška se upisuje u `greske.log` u folderu podataka (pored baze), a
korisniku se prikazuje prozor sa porukom i dugmetom „Otvori folder“.

- Upisuje se samo tehnički opis: vreme, verzija programa, sistem i tok poziva (fajl, red, naziv funkcije). Vrednosti
  promenljivih se ne upisuju, a poruka greške se skraćuje i iz nje se uklanjaju SQL parametri — tako u dnevnik ne
  ulaze podaci iz pošiljaka (imena, telefoni, adrese).
- Veličina je ograničena: kad fajl pređe MAX_BYTES, preimenuje se u `greske.1.log` (stariji se briše).
- Program ne šalje dnevnik nikome; korisnik ga može sam poslati autoru.
"""

from __future__ import annotations

import platform
import re
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

from dnevnik.i18n import tr

LOG_NAME = "greske.log"
OLD_LOG_NAME = "greske.1.log"
MAX_BYTES = 256 * 1024
MAX_MESSAGE = 300
_REPEAT_S = 3.0  # ista greška u nizu (npr. pri svakom crtanju) ne otvara prozor iznova

_state: dict = {"folder": None, "last_dialog": 0.0, "showing": False}


def log_path(folder: Path | None = None) -> Path | None:
    folder = folder or _state["folder"]
    return Path(folder) / LOG_NAME if folder else None


def safe_message(exc: BaseException) -> str:
    """Poruka greške bez SQL naredbe i parametara (mogu sadržati podatke iz pošiljaka), skraćena."""
    text = str(exc).replace("\r", " ").replace("\n", " ")
    text = re.split(r"\[(?:SQL|parameters):", text, maxsplit=1)[0].strip()
    if len(text) > MAX_MESSAGE:
        text = text[:MAX_MESSAGE] + "…"
    return text


def format_entry(exc_type, exc, tb) -> str:
    from dnevnik import __version__

    frames = traceback.extract_tb(tb)
    lines = [
        f"=== {datetime.now():%d.%m.%Y. %H:%M:%S} | verzija {__version__} | Python {platform.python_version()} "
        f"({platform.architecture()[0]}) | {platform.platform()}",
        f"Greška: {exc_type.__name__}: {safe_message(exc)}" if exc is not None else f"Greška: {exc_type.__name__}",
        "Tok poziva (najnoviji poslednji):",
    ]
    for f in frames:
        lines.append(f"  {Path(f.filename).name}, red {f.lineno}, u {f.name}")
    cause = exc.__cause__ or exc.__context__ if exc is not None else None
    if cause is not None:
        lines.append(f"Uzrok: {type(cause).__name__}: {safe_message(cause)}")
    return "\n".join(lines) + "\n\n"


def write_entry(exc_type, exc, tb, folder: Path | None = None) -> Path | None:
    """Upisuje grešku u dnevnik; vraća putanju ili None ako upis nije moguć (greška u upisu se ignoriše)."""
    path = log_path(folder)
    if path is None:
        return None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > MAX_BYTES:
            old = path.with_name(OLD_LOG_NAME)
            old.unlink(missing_ok=True)
            path.rename(old)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(format_entry(exc_type, exc, tb))
        return path
    except OSError:
        return None


def _show_dialog(path: Path | None, exc_type) -> None:
    import wx

    from dnevnik import APP_NAME
    from dnevnik.ui import dialogs
    from dnevnik.ui.about import CONTACT_EMAIL

    now = time.monotonic()
    if _state["showing"] or now - _state["last_dialog"] < _REPEAT_S:
        return
    _state["showing"] = True
    try:
        where = tr("Opis greške je upisan u dnevnik grešaka:\n{0}", path) if path else tr("Opis greške nije mogao da se upiše.")
        text = (tr("Desila se neočekivana greška ({0}).\n\n{1}\n\nSačuvajte izmene koje radite i, ako "
                   "se greška ponavlja, ponovo pokrenite program. Ako želite da prijavite grešku, "
                   "pošaljite fajl greske.log na {2} (sadrži samo tehnički opis greške).", exc_type.__name__, where, CONTACT_EMAIL))
        parent = wx.GetActiveWindow() or (wx.GetTopLevelWindows() or [None])[0]
        dlg = wx.MessageDialog(parent, text, tr("{0} — greška", APP_NAME), wx.YES_NO | wx.ICON_ERROR)
        dlg.SetYesNoLabels(tr("Otvori folder"), tr("Zatvori"))
        answer = dlg.ShowModal()
        dlg.Destroy()
        if answer == wx.ID_YES and path:
            dialogs.open_file(str(path.parent))
    finally:
        _state["showing"] = False
        _state["last_dialog"] = time.monotonic()


def handle(exc_type, exc, tb) -> None:
    """Obrada neuhvaćene greške: upis u dnevnik i prozor (samo u glavnoj niti, dok radi wx aplikacija)."""
    if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
        sys.__excepthook__(exc_type, exc, tb)
        return
    path = write_entry(exc_type, exc, tb)
    try:
        sys.__excepthook__(exc_type, exc, tb)  # i na konzolu (razvoj, dijagnostika)
    except Exception:  # noqa: BLE001
        pass
    try:
        import wx

        if wx.GetApp() is None:
            return
        if threading.current_thread() is threading.main_thread():
            _show_dialog(path, exc_type)
        else:
            wx.CallAfter(_show_dialog, path, exc_type)
    except Exception:  # noqa: BLE001 - prozor o grešci ne sme da izazove novu grešku
        pass


def install(folder: Path) -> None:
    """Uključuje dnevnik grešaka: greške u glavnoj niti (i u obradi događaja wxPython-a) i u pomoćnim nitima."""
    _state["folder"] = Path(folder)
    sys.excepthook = handle
    threading.excepthook = lambda args: handle(args.exc_type, args.exc_value, args.exc_traceback)
