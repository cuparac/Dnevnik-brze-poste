"""„Proveri ažuriranja…“ i provera pri pokretanju (1.1.5): prikaz nove verzije, izbor (ažuriraj sada, podseti
me za N dana, ne sada), preuzimanje sa napretkom."""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

import wx

from dnevnik import __version__
from dnevnik.i18n import ENGLISH, language, tr
from dnevnik.services import updates
from dnevnik.services.changes import whats_new
from dnevnik.services.updates import Asset, UpdateError, UpdateInfo
from dnevnik.ui.widgets import screen_area, shrink_to_screen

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
        self.self_update = self_update
        self.choices = info.choices or [release]
        head = wx.StaticText(self, label=tr("Dostupna je verzija {0} (objavljena {1}). Vi imate {2}.", release.version_text, self._date(release.published), __version__))
        head.SetFont(head.GetFont().Bold())
        # Izbor verzije (1.2.8, zahtev vlasnika): samo novije od ove; prikazuje se kad ih je više.
        self.version = self.older_note = None
        if len(self.choices) > 1:
            self.version = wx.Choice(self, choices=[
                tr("{0} (najnovija, preporučeno)", r.version_text) if i == 0 else
                tr("{0} (objavljena {1})", r.version_text, self._date(r.published))
                for i, r in enumerate(self.choices)])
            self.version.SetMinSize(self.FromDIP(wx.Size(280, -1)))  # na Mac-u je tekst bio odsečen
            self.version.SetSelection(0)
            self.version.Bind(wx.EVT_CHOICE, lambda e: self._show_version())
            self.older_note = wx.StaticText(self)
        self.notes = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY, size=self.FromDIP(wx.Size(620, 260)))
        self.hint = wx.StaticText(self)

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        self.download_button = None
        if self_update and any(replace(info, latest=r).asset for r in self.choices):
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
        if self.version:
            row = wx.BoxSizer(wx.HORIZONTAL)
            row.Add(wx.StaticText(self, label=tr("Verzija:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
            row.Add(self.version, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
            row.Add(self.older_note, 1, wx.ALIGN_CENTER_VERTICAL)
            sizer.Add(row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        sizer.Add(wx.StaticText(self, label=tr("Šta je novo:")), 0, wx.LEFT | wx.RIGHT, 12)
        sizer.Add(self.notes, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(self.hint, 0, wx.LEFT | wx.RIGHT, 12)
        sizer.Add(buttons, 0, wx.ALIGN_RIGHT | wx.ALL, 12)
        if later is not None:
            sizer.Add(later, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
            sizer.Add(self.auto_check, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self._show_version()
        self.SetSizerAndFit(sizer)
        shrink_to_screen(self, self.notes)
        self.CentreOnParent()

    def chosen_info(self) -> UpdateInfo:
        """Podaci o izabranoj verziji (bez izbora: najnovija)."""
        return replace(self.info, latest=self.choices[max(self.version.GetSelection(), 0) if self.version else 0])

    def _show_version(self) -> None:
        """Izmene do izabrane verzije (i preskočenih, bez tabele fajlova i Markdown oznaka) i šta se preuzima."""
        info = self.chosen_info()
        self.changes_text = whats_new(info.latest.notes, info.current) or tr("(bez opisa izmena)")
        self.notes.SetValue(self.changes_text)
        self.hint.SetLabel(self._hint_text(info))
        self.hint.Wrap(screen_area(self.GetParent() or self).width - self.FromDIP(80))  # na malom ekranu u više redova
        if self.older_note:
            newest = info.latest is self.choices[0]
            self.older_note.SetLabel("" if newest else tr("Nema ispravke iz kasnijih verzija."))
        if self.download_button:
            self.download_button.Enable(info.asset is not None)
        self.Layout()

    def _hint_text(self, info: UpdateInfo) -> str:
        asset = info.asset
        if self.self_update and asset and info.installed:
            return tr("„Preuzmi i instaliraj“ preuzima {0} ({1}) i proverava da je fajl ispravan.\n"
                      "Posle toga se ova verzija zatvara (uz automatsku rezervnu kopiju), nova "
                      "verzija se instalira umesto nje i sama pokreće. Baza i podešavanja ostaju "
                      "ista.", asset.name, megabytes(asset.size))
        if self.self_update and asset:
            return tr("„Preuzmi i pokreni“ preuzima {0} ({1}) i proverava da je fajl ispravan.\nPosle "
                      "toga se ova verzija zatvara (uz automatsku rezervnu kopiju), pokreće se nova, "
                      "a stara se briše sa diska. Baza ostaje ista.", asset.name, megabytes(asset.size))
        if asset:
            return tr("Na stranici izdanja preuzmite {0} i raspakujte ga umesto postojećeg programa.\n"
                      "Baza ostaje ista.", asset.name)
        return tr("Za vašu platformu u ovom izdanju nema programa — pogledajte stranicu izdanja.")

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
    preuzimanje — prijava vlasnika na v0.4.2). Od 1.2.8 je modalan, a fajl se preuzima u pomoćnoj niti: prozor
    reaguje i kada veza zastane."""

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
        """Prozor se zatvara kad nit obriše delimično preuzet fajl."""
        self.cancelled = True
        self.cancel.Disable()
        self.detail.SetLabel(tr("Prekidam preuzimanje..."))

    def report(self, done: int, total: int) -> bool:
        """Poziva se tokom preuzimanja, iz pomoćne niti; vraća False ako je korisnik prekinuo."""
        wx.CallAfter(self.show_progress, done, total)
        return not self.cancelled

    def show_progress(self, done: int, total: int) -> None:
        if self and not self.cancelled:
            self.gauge.SetValue(min(self.RANGE, done * self.RANGE // max(total, 1)))
            self.detail.SetLabel(self._detail(done))

    def finish(self) -> None:
        if self and self.IsModal():
            self.EndModal(wx.ID_OK)


def download_with_progress(parent: wx.Window, asset: Asset, folder: Path) -> Path | None:
    """Preuzimanje uz prozor napretka (može se prekinuti); None ako nije uspelo ili je prekinuto."""
    box: dict = {}
    dlg = DownloadProgress(parent, asset)

    def work() -> None:
        try:
            box["path"] = download_asset(asset, folder, progress=dlg.report)
        except BaseException as err:  # noqa: BLE001 - prenosi se u glavnu nit
            box["error"] = err
        wx.CallAfter(dlg.finish)  # izvršava se tek u petlji modalnog prozora, i kad je preuzimanje već gotovo

    thread = threading.Thread(target=work, daemon=True)
    try:
        thread.start()
        dlg.ShowModal()
        thread.join()
        if dlg.cancelled:  # i kad je „Prekini“ pritisnuto u trenutku kad je fajl već stigao
            box.setdefault("error", UpdateError(tr("Preuzimanje je prekinuto.")))
    finally:
        dlg.Destroy()
    error = box.get("error")
    if isinstance(error, UpdateError):
        wx.MessageBox(str(error), tr("Preuzimanje nove verzije"), wx.OK | wx.ICON_WARNING, parent)
        return None
    if error is not None:
        raise error
    return box["path"]
