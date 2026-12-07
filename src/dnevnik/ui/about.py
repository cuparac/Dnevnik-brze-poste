"""FAZA 4b: prozor „O programu“ (ikona, verzija, autor, prava, gde su podaci)."""

from __future__ import annotations

import sys
import sysconfig
from datetime import date
from pathlib import Path

import wx
import wx.adv

from dnevnik import APP_NAME, __version__
from dnevnik.db.session import Database
from dnevnik.paths import manual_path, resource_dir
from dnevnik.services.backup import auto_settings

AUTHOR = "Milan Janković"
CONTACT_EMAIL = "crazy.cuparac@gmail.com"  # kontakt autora (zahtev vlasnika 2026-12-06)
POSTAL_SOURCE = "Poštanski brojevi u predlozima za mesto: spisak pošta Pošte Srbije (jun 2026)."
COPYRIGHT_YEAR = 2026
ICON_SIZE = 96


def copyright_text(today: date | None = None) -> str:
    year = (today or date.today()).year
    years = str(COPYRIGHT_YEAR) if year <= COPYRIGHT_YEAR else f"{COPYRIGHT_YEAR}–{year}"
    return f"© {years} {AUTHOR}. Sva prava zadržana."


def platform_text() -> str:
    names = {"win32": "Windows 32-bit (x86)", "win-amd64": "Windows 64-bit (x64)", "win-arm64": "Windows ARM64"}
    plat = sysconfig.get_platform()
    if plat in names:
        return names[plat]
    if plat.startswith("macosx"):
        import platform

        return "macOS Apple Silicon" if platform.machine().lower() in ("arm64", "aarch64") else "macOS Intel"
    return plat


def icon_bitmap(size: int) -> wx.Bitmap:
    image = wx.Image(str(resource_dir() / "resources" / "icon.png"), wx.BITMAP_TYPE_PNG)
    return wx.Bitmap(image.Scale(size, size, wx.IMAGE_QUALITY_HIGH))


class AboutDialog(wx.Dialog):
    def __init__(self, parent, db: Database):
        super().__init__(parent, title="O programu")
        with db.session() as s:
            backup_folder = auto_settings(s, db.path).folder
        self.icon = wx.StaticBitmap(self, bitmap=icon_bitmap(self.FromDIP(ICON_SIZE)))
        name = wx.StaticText(self, label=APP_NAME)
        name.SetFont(name.GetFont().Bold().Scaled(1.6))
        mode = "zapakovan program" if getattr(sys, "frozen", False) else "pokrenut iz izvornog koda"
        self.version = wx.StaticText(self, label=f"Verzija {__version__} — {platform_text()} ({mode})")
        self.author = wx.StaticText(self, label=f"Autor: {AUTHOR}")
        self.author.SetFont(self.author.GetFont().Bold())
        self.copyright = wx.StaticText(self, label=copyright_text())
        contact = wx.BoxSizer(wx.HORIZONTAL)
        contact.Add(wx.StaticText(self, label="Kontakt:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.contact = wx.adv.HyperlinkCtrl(self, label=CONTACT_EMAIL, url=f"mailto:{CONTACT_EMAIL}")
        self.contact.Bind(wx.adv.EVT_HYPERLINK, lambda e: self.write_email())
        contact.Add(self.contact, 0, wx.ALIGN_CENTER_VERTICAL)

        # Putanje su linkovi: klik otvara folder u Exploreru (Windows) ili Finder-u (macOS).
        details = wx.FlexGridSizer(cols=2, vgap=4, hgap=10)
        self.folder_links: dict[str, wx.adv.HyperlinkCtrl] = {}
        for key, label, value, folder in (("db", "Baza podataka:", db.path, Path(db.path).parent),
                                          ("backup", "Automatske kopije:", backup_folder, Path(backup_folder))):
            details.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            link = wx.adv.HyperlinkCtrl(self, label=str(value), url=folder.as_uri())
            link.SetToolTip("Otvori folder")
            link.Bind(wx.adv.EVT_HYPERLINK, lambda e, f=folder: self.open_folder(f))
            self.folder_links[key] = link
            details.Add(link, 0, wx.ALIGN_CENTER_VERTICAL)
        details.AddGrowableCol(1)
        self.sources = wx.StaticText(self, label=POSTAL_SOURCE)

        text_col = wx.BoxSizer(wx.VERTICAL)
        text_col.Add(name, 0, wx.BOTTOM, 4)
        text_col.Add(self.version, 0, wx.BOTTOM, 12)
        text_col.Add(self.author, 0, wx.BOTTOM, 4)
        text_col.Add(self.copyright, 0, wx.BOTTOM, 4)
        text_col.Add(contact, 0, wx.BOTTOM, 12)
        text_col.Add(details, 0, wx.EXPAND | wx.BOTTOM, 12)
        text_col.Add(self.sources, 0)

        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(self.icon, 0, wx.ALIGN_TOP | wx.RIGHT, 16)
        top.Add(text_col, 1, wx.EXPAND)

        close = wx.Button(self, wx.ID_OK, "Zatvori")
        close.SetDefault()
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 1, wx.EXPAND | wx.ALL, 16)
        sizer.Add(close, 0, wx.ALIGN_RIGHT | wx.LEFT | wx.RIGHT | wx.BOTTOM, 16)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    launch = staticmethod(wx.LaunchDefaultBrowser)  # zamenjivo u testovima
    launch_folder = staticmethod(wx.LaunchDefaultApplication)  # zamenjivo u testovima
    copy_text = None  # zamenjivo u testovima

    def open_folder(self, folder: Path) -> bool:
        """Otvara folder baze ili automatskih kopija u Exploreru / Finder-u."""
        if not folder.is_dir():
            wx.MessageBox(f"Folder još ne postoji (pravi se pri prvoj automatskoj kopiji, kad zatvorite program):"
                          f"\n{folder}", "O programu", wx.OK | wx.ICON_INFORMATION, self)
            return False
        if self.launch_folder(str(folder)):
            return True
        wx.MessageBox(f"Folder nije mogao da se otvori:\n{folder}", "O programu", wx.OK | wx.ICON_WARNING, self)
        return False

    def write_email(self) -> bool:
        """Klik na adresu otvara novu poruku u programu za e-poštu; ako ga nema, adresa se kopira."""
        if self.launch(f"mailto:{CONTACT_EMAIL}"):
            return True
        copied = (self.copy_text or _copy_to_clipboard)(CONTACT_EMAIL)
        message = ("Program za e-poštu nije mogao da se otvori. Adresa je kopirana — nalepite je u svoju e-poštu:"
                   if copied else "Program za e-poštu nije mogao da se otvori. Pišite na adresu:")
        wx.MessageBox(f"{message}\n{CONTACT_EMAIL}", "Kontakt", wx.OK | wx.ICON_INFORMATION, self)
        return False


def _copy_to_clipboard(text: str) -> bool:
    if not wx.TheClipboard.Open():
        return False
    try:
        return wx.TheClipboard.SetData(wx.TextDataObject(text))
    finally:
        wx.TheClipboard.Close()


def open_manual(parent: wx.Window, launch=None) -> bool:
    """Otvara korisničko uputstvo u podrazumevanom pregledaču."""
    path = manual_path()
    if not path.is_file():
        wx.MessageBox(f"Korisničko uputstvo nije pronađeno:\n{path}", "Korisničko uputstvo",
                      wx.OK | wx.ICON_WARNING, parent)
        return False
    if (launch or wx.LaunchDefaultBrowser)(path.as_uri()):
        return True
    wx.MessageBox(f"Pregledač nije mogao da se otvori. Uputstvo je ovde:\n{path}", "Korisničko uputstvo",
                  wx.OK | wx.ICON_WARNING, parent)
    return False
