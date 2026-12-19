"""„Proveri ažuriranja…“ i provera pri pokretanju (1.1.5): prikaz nove verzije, izbor (ažuriraj sada, podseti
me za N dana, ne sada), preuzimanje sa napretkom."""

from __future__ import annotations

from pathlib import Path

import wx

from dnevnik import __version__
from dnevnik.i18n import ENGLISH, language, tr
from dnevnik.services import updates
from dnevnik.services.changes import whats_new
from dnevnik.services.updates import Asset, UpdateError, UpdateInfo

# Zamenjivo u testovima (bez mreže i bez otvaranja pregledača).
check_for_update = updates.check_for_update
download_asset = updates.download_asset
launch_browser = wx.LaunchDefaultBrowser

ID_DOWNLOAD = wx.NewIdRef()
ID_PAGE = wx.NewIdRef()
ID_REMIND = wx.NewIdRef()


def days_label(days: int) -> str:
    if language() == ENGLISH:
        return tr("{0} dan", days) if days == 1 else tr("{0} dana", days)
    return tr("{0} dan", days) if days % 10 == 1 and days % 100 != 11 else tr("{0} dana", days)


def run_check(parent: wx.Window) -> UpdateInfo | None:
    """Pita GitHub (dok traje, prikazuje obaveštenje); None ako provera nije uspela (poruka je prikazana)."""
    try:
        with wx.BusyInfo(tr("Proveravam da li postoji nova verzija...")):
            return check_for_update()
    except UpdateError as err:
        wx.MessageBox(str(err), tr("Provera ažuriranja"), wx.OK | wx.ICON_WARNING, parent)
        return None


def megabytes(size: int) -> str:
    return f"{size / (1024 * 1024):.1f} MB"


class UpdateDialog(wx.Dialog):
    """Nova verzija: opis izmena i izbor — preuzmi i pokreni (Windows .exe) ili otvori stranicu izdanja."""

    def __init__(self, parent, info: UpdateInfo, self_update: bool, at_startup: bool = False):
        super().__init__(parent, title=tr("Nova verzija programa"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.at_startup = at_startup
        release = info.latest
        assert release is not None
        self.info = info
        asset = info.asset
        head = wx.StaticText(self, label=tr("Dostupna je verzija {0} (objavljena {1}). Vi imate {2}.", release.version_text, self._date(release.published), __version__))
        head.SetFont(head.GetFont().Bold())
        # Samo izmene verzija novijih od ove (i preskočenih), bez tabele fajlova i Markdown oznaka.
        self.changes_text = whats_new(release.notes, info.current) or tr("(bez opisa izmena)")
        notes = wx.TextCtrl(self, value=self.changes_text,
                            style=wx.TE_MULTILINE | wx.TE_READONLY, size=self.FromDIP(wx.Size(620, 260)))
        if self_update and asset and info.installed:
            hint = (tr("„Preuzmi i instaliraj“ preuzima {0} ({1}) i proverava da je fajl ispravan.\n"
                       "Posle toga se ova verzija zatvara (uz automatsku rezervnu kopiju), nova "
                       "verzija se instalira umesto nje i sama pokreće. Baza i podešavanja ostaju "
                       "ista.", asset.name, megabytes(asset.size)))
        elif self_update and asset:
            hint = (tr("„Preuzmi i pokreni“ preuzima {0} ({1}) i proverava da je fajl ispravan.\nPosle "
                       "toga se ova verzija zatvara (uz automatsku rezervnu kopiju), pokreće se nova, "
                       "a stara se briše sa diska. Baza ostaje ista.", asset.name, megabytes(asset.size)))
        elif asset:
            hint = (tr("Na stranici izdanja preuzmite {0} i raspakujte ga umesto postojećeg programa.\n"
                       "Baza ostaje ista.", asset.name))
        else:
            hint = tr("Za vašu platformu u ovom izdanju nema programa — pogledajte stranicu izdanja.")
        self.hint = wx.StaticText(self, label=hint)

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        self.download_button = None
        if self_update and asset:
            label = tr("Preuzmi i instaliraj") if info.installed else tr("Preuzmi i pokreni")
            self.download_button = wx.Button(self, ID_DOWNLOAD, label)
            self.download_button.SetDefault()
            self.download_button.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(ID_DOWNLOAD))
            buttons.Add(self.download_button, 0, wx.RIGHT, 6)
        self.page_button = wx.Button(self, ID_PAGE, tr("Otvori stranicu izdanja"))
        self.page_button.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(ID_PAGE))
        buttons.Add(self.page_button, 0, wx.RIGHT, 6)
        # Pri pokretanju: „Ne sada“ (pita se opet pri sledećem pokretanju) ili „Podseti me za N dana“.
        close = wx.Button(self, wx.ID_CANCEL, tr("Ne sada") if at_startup else tr("Zatvori"))
        buttons.Add(close, 0)
        self.remind_days = self.remind_button = self.auto_check = None
        later = None
        if at_startup:
            self.remind_days = wx.Choice(self, choices=[days_label(d) for d in updates.REMIND_DAYS])
            self.remind_days.SetSelection(updates.REMIND_DAYS.index(updates.DEFAULT_REMIND_DAYS))
            self.remind_button = wx.Button(self, ID_REMIND, tr("Podseti me za"))
            self.remind_button.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(ID_REMIND))
            self.auto_check = wx.CheckBox(self, label=tr("Proveravaj da li postoji nova verzija pri svakom pokretanju"))
            self.auto_check.SetValue(True)
            later = wx.BoxSizer(wx.HORIZONTAL)
            later.Add(self.remind_button, 0, wx.RIGHT, 6)
            later.Add(self.remind_days, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
            later.Add(wx.StaticText(self, label=tr("„Ne sada“ — program pita ponovo pri sledećem pokretanju.")), 0,
                      wx.ALIGN_CENTER_VERTICAL)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(head, 0, wx.ALL, 12)
        sizer.Add(wx.StaticText(self, label=tr("Šta je novo:")), 0, wx.LEFT | wx.RIGHT, 12)
        sizer.Add(notes, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(self.hint, 0, wx.LEFT | wx.RIGHT, 12)
        sizer.Add(buttons, 0, wx.ALIGN_RIGHT | wx.ALL, 12)
        if later is not None:
            sizer.Add(later, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
            sizer.Add(self.auto_check, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    def chosen_days(self) -> int:
        idx = self.remind_days.GetSelection() if self.remind_days else -1
        return updates.REMIND_DAYS[idx] if idx >= 0 else updates.DEFAULT_REMIND_DAYS

    @staticmethod
    def _date(iso: str) -> str:
        parts = iso.split("-")
        return f"{parts[2]}.{parts[1]}.{parts[0]}." if len(parts) == 3 else (iso or "?")


def open_release_page(parent: wx.Window, info: UpdateInfo) -> bool:
    url = info.latest.url if info.latest else updates.RELEASES_PAGE
    if launch_browser(url):
        return True
    wx.MessageBox(tr("Pregledač nije mogao da se otvori.\nAdresa: {0}", url), tr("Nova verzija"),
                  wx.OK | wx.ICON_WARNING, parent)
    return False


class DownloadProgress(wx.Dialog):
    """Prozor napretka stalne širine (sistemski prozor napretka je na Windows-u menjao veličinu dok traje
    preuzimanje — prijava vlasnika na v0.4.2)."""

    WIDTH = 460
    RANGE = 1000

    def __init__(self, parent, asset: Asset):
        super().__init__(parent, title=tr("Preuzimanje nove verzije"), style=wx.CAPTION | wx.CLOSE_BOX)
        self.total = asset.size
        self.cancelled = False
        width = self.FromDIP(self.WIDTH)
        name = wx.StaticText(self, label=tr("Preuzimam {0}", asset.name))
        self.gauge = wx.Gauge(self, range=self.RANGE, size=(width, -1))
        self.detail = wx.StaticText(self, label=self._detail(0), style=wx.ST_NO_AUTORESIZE)
        self.detail.SetMinSize((width, -1))
        self.cancel = wx.Button(self, wx.ID_CANCEL, tr("Prekini"))
        self.cancel.Bind(wx.EVT_BUTTON, lambda e: self._abort())
        self.Bind(wx.EVT_CLOSE, lambda e: self._abort())
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(name, 0, wx.LEFT | wx.RIGHT | wx.TOP, 16)
        sizer.Add(self.gauge, 0, wx.EXPAND | wx.ALL, 16)
        sizer.Add(self.detail, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 16)
        sizer.Add(self.cancel, 0, wx.ALIGN_RIGHT | wx.ALL, 16)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    def _detail(self, done: int) -> str:
        percent = done * 100 // max(self.total, 1)
        return tr("{0} od {1} ({2} %)", megabytes(done), megabytes(self.total), percent)

    def _abort(self) -> None:
        self.cancelled = True
        self.cancel.Disable()
        self.detail.SetLabel(tr("Prekidam preuzimanje..."))

    def report(self, done: int, total: int) -> bool:
        """Poziva se tokom preuzimanja; vraća False ako je korisnik prekinuo."""
        if not self.cancelled:
            self.gauge.SetValue(min(self.RANGE, done * self.RANGE // max(total, 1)))
            self.detail.SetLabel(self._detail(done))
        wx.YieldIfNeeded()  # prozor se osvežava i dugme „Prekini“ reaguje
        return not self.cancelled


def download_with_progress(parent: wx.Window, asset: Asset, folder: Path) -> Path | None:
    """Preuzimanje uz prozor napretka (može se prekinuti); None ako nije uspelo ili je prekinuto."""
    progress = DownloadProgress(parent, asset)
    disabler = wx.WindowDisabler(progress)  # ostali prozori ne reaguju dok traje preuzimanje
    progress.Show()
    try:
        return download_asset(asset, folder, progress=progress.report)
    except UpdateError as err:
        del disabler
        progress.Destroy()
        progress = None
        wx.MessageBox(str(err), tr("Preuzimanje nove verzije"), wx.OK | wx.ICON_WARNING, parent)
        return None
    finally:
        if progress:
            del disabler
            progress.Destroy()
