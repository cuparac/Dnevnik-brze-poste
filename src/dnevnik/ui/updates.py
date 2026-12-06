"""FAZA 4b: „Proveri ažuriranja…“ — provera na klik, prikaz nove verzije, preuzimanje sa napretkom."""

from __future__ import annotations

from pathlib import Path

import wx

from dnevnik import __version__
from dnevnik.services import updates
from dnevnik.services.updates import Asset, UpdateError, UpdateInfo

# Zamenjivo u testovima (bez mreže i bez otvaranja pregledača).
check_for_update = updates.check_for_update
download_asset = updates.download_asset
launch_browser = wx.LaunchDefaultBrowser

ID_DOWNLOAD = wx.NewIdRef()
ID_PAGE = wx.NewIdRef()


def run_check(parent: wx.Window) -> UpdateInfo | None:
    """Pita GitHub (dok traje, prikazuje obaveštenje); None ako provera nije uspela (poruka je prikazana)."""
    try:
        with wx.BusyInfo("Proveravam da li postoji nova verzija..."):
            return check_for_update()
    except UpdateError as err:
        wx.MessageBox(str(err), "Provera ažuriranja", wx.OK | wx.ICON_WARNING, parent)
        return None


def megabytes(size: int) -> str:
    return f"{size / (1024 * 1024):.1f} MB"


class UpdateDialog(wx.Dialog):
    """Nova verzija: opis izmena i izbor — preuzmi i pokreni (Windows .exe) ili otvori stranicu izdanja."""

    def __init__(self, parent, info: UpdateInfo, self_update: bool):
        super().__init__(parent, title="Nova verzija programa", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        release = info.latest
        assert release is not None
        self.info = info
        asset = info.asset
        head = wx.StaticText(self, label=f"Dostupna je verzija {release.version_text} "
                                         f"(objavljena {self._date(release.published)}). Vi imate {__version__}.")
        head.SetFont(head.GetFont().Bold())
        notes = wx.TextCtrl(self, value=release.notes.strip() or "(bez opisa izmena)",
                            style=wx.TE_MULTILINE | wx.TE_READONLY, size=self.FromDIP(wx.Size(620, 260)))
        if self_update and asset:
            hint = (f"„Preuzmi i pokreni“ preuzima {asset.name} ({megabytes(asset.size)}) i proverava da je fajl "
                    "ispravan.\nPosle toga se ova verzija zatvara (uz automatsku rezervnu kopiju) i pokreće nova. "
                    "Baza ostaje ista.")
        elif asset:
            hint = (f"Na stranici izdanja preuzmite {asset.name} i raspakujte ga umesto postojećeg programa.\n"
                    "Baza ostaje ista.")
        else:
            hint = "Za vašu platformu u ovom izdanju nema programa — pogledajte stranicu izdanja."
        self.hint = wx.StaticText(self, label=hint)

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        self.download_button = None
        if self_update and asset:
            self.download_button = wx.Button(self, ID_DOWNLOAD, "Preuzmi i pokreni")
            self.download_button.SetDefault()
            self.download_button.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(ID_DOWNLOAD))
            buttons.Add(self.download_button, 0, wx.RIGHT, 6)
        self.page_button = wx.Button(self, ID_PAGE, "Otvori stranicu izdanja")
        self.page_button.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(ID_PAGE))
        buttons.Add(self.page_button, 0, wx.RIGHT, 6)
        close = wx.Button(self, wx.ID_CANCEL, "Zatvori")
        buttons.Add(close, 0)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(head, 0, wx.ALL, 12)
        sizer.Add(wx.StaticText(self, label="Šta je novo:"), 0, wx.LEFT | wx.RIGHT, 12)
        sizer.Add(notes, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(self.hint, 0, wx.LEFT | wx.RIGHT, 12)
        sizer.Add(buttons, 0, wx.ALIGN_RIGHT | wx.ALL, 12)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    @staticmethod
    def _date(iso: str) -> str:
        parts = iso.split("-")
        return f"{parts[2]}.{parts[1]}.{parts[0]}." if len(parts) == 3 else (iso or "?")


def open_release_page(parent: wx.Window, info: UpdateInfo) -> bool:
    url = info.latest.url if info.latest else updates.RELEASES_PAGE
    if launch_browser(url):
        return True
    wx.MessageBox(f"Pregledač nije mogao da se otvori.\nAdresa: {url}", "Nova verzija",
                  wx.OK | wx.ICON_WARNING, parent)
    return False


def download_with_progress(parent: wx.Window, asset: Asset, folder: Path) -> Path | None:
    """Preuzimanje uz prozor napretka (može se prekinuti); None ako nije uspelo ili je prekinuto."""
    progress = wx.ProgressDialog("Preuzimanje nove verzije", f"Preuzimam {asset.name}...", maximum=1000,
                                 parent=parent, style=wx.PD_APP_MODAL | wx.PD_CAN_ABORT | wx.PD_AUTO_HIDE
                                 | wx.PD_ELAPSED_TIME | wx.PD_REMAINING_TIME)

    def report(done: int, total: int) -> bool:
        keep_going, _ = progress.Update(min(1000, done * 1000 // max(total, 1)),
                                        f"Preuzimam {asset.name}... {megabytes(done)} od {megabytes(total)}")
        return keep_going

    try:
        return download_asset(asset, folder, progress=report)
    except UpdateError as err:
        progress.Destroy()
        progress = None
        wx.MessageBox(str(err), "Preuzimanje nove verzije", wx.OK | wx.ICON_WARNING, parent)
        return None
    finally:
        if progress:
            progress.Destroy()
