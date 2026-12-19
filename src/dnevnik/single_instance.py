"""Program se na jednom računaru pokreće samo jednom (zahtev vlasnika, 1.1.8).

Dva otvorena programa nad istom bazom mogla bi da upisuju jedan preko drugog (npr. automatska kopija pri
zatvaranju jednog dok drugi još radi). Zato drugo pokretanje samo javi da je program već otvoren i završi se.

Brava važi za jednu bazu (folder podataka): instalirana i portable verzija istog korisnika dele bazu, pa i bravu.
Koristi se `wx.SingleInstanceChecker` (Windows: mutex u sesiji korisnika; macOS: zaključan fajl u početnom
folderu). Brava se oslobađa i kad se program sruši — operativni sistem je pušta sa procesom.

Posle ažuriranja nova verzija se pokreće dok se stara još zatvara (pravi automatsku kopiju), pa tada sačeka da se
stara zatvori umesto da odmah javi da je program otvoren.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Callable

import wx

from dnevnik.i18n import tr

NORMAL_WAIT_S = 1.5  # program upravo zatvoren (npr. ponovno pokretanje odmah posle zatvaranja)
UPDATE_WAIT_S = 120.0  # posle ažuriranja: stara verzija pravi kopiju i briše se
POLL_S = 0.25

ALREADY_RUNNING = (tr("Dnevnik brze pošte je već otvoren na ovom računaru.\n\n"
                   "Pređite na otvoren prozor programa (traka zadataka na Windows-u, Dock na Mac-u). "
                   "Program se ne pokreće dva puta, da se podaci u bazi ne bi pomešali."))


def lock_name(db_path: Path) -> str:
    """Naziv brave prema bazi (bez kosih crta i razmaka — Windows mutex i fajl u početnom folderu)."""
    key = str(Path(db_path).expanduser().resolve()).casefold()
    return "DnevnikBrzePoste-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def acquire(db_path: Path, wait_s: float = NORMAL_WAIT_S, sleep: Callable[[float], None] = time.sleep):
    """Vraća bravu (čuvati je dok program radi) ili None ako je program već otvoren i posle čekanja."""
    deadline = time.monotonic() + wait_s
    while True:
        checker = wx.SingleInstanceChecker(lock_name(db_path))
        if not checker.IsAnotherRunning():
            return checker
        del checker
        if time.monotonic() >= deadline:
            return None
        sleep(POLL_S)
