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
from dnevnik.i18n import tr
from dnevnik.paths import changelog_path, manual_path, resource_dir
from dnevnik.services.backup import auto_settings
from dnevnik.ui.widgets import shrink_to_screen

AUTHOR = "Milan Janković"
CONTACT_EMAIL = "crazy.cuparac@gmail.com"  # kontakt autora (zahtev vlasnika 2026-12-06)
POSTAL_SOURCE = tr("Poštanski brojevi u predlozima za mesto: spisak pošta Pošte Srbije (jun 2026).")
COPYRIGHT_YEAR = 2026
ICON_SIZE = 96


def copyright_text(today: date | None = None) -> str:
    year = (today or date.today()).year
    years = str(COPYRIGHT_YEAR) if year <= COPYRIGHT_YEAR else f"{COPYRIGHT_YEAR}–{year}"
    return tr("© {0} {1}. Sva prava zadržana.", years, AUTHOR)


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
        super().__init__(parent, title=tr("O programu"))
        with db.session() as s:
            backup_folder = auto_settings(s, db.path).folder
        self.icon = wx.StaticBitmap(self, bitmap=icon_bitmap(self.FromDIP(ICON_SIZE)))
        name = wx.StaticText(self, label=APP_NAME)
        name.SetFont(name.GetFont().Bold().Scaled(1.6))
        mode = tr("zapakovan program") if getattr(sys, "frozen", False) else tr("pokrenut iz izvornog koda")
        self.version = wx.StaticText(self, label=tr("Verzija {0} — {1} ({2})", __version__, platform_text(), mode))
        self.author = wx.StaticText(self, label=tr("Autor: {0}", AUTHOR))
        self.author.SetFont(self.author.GetFont().Bold())
        self.copyright = wx.StaticText(self, label=copyright_text())
        contact = wx.BoxSizer(wx.HORIZONTAL)
        contact.Add(wx.StaticText(self, label=tr("Kontakt:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.contact = wx.adv.HyperlinkCtrl(self, label=CONTACT_EMAIL, url=f"mailto:{CONTACT_EMAIL}")
        self.contact.Bind(wx.adv.EVT_HYPERLINK, lambda e: self.write_email())
        contact.Add(self.contact, 0, wx.ALIGN_CENTER_VERTICAL)

        # Putanje su linkovi: klik otvara folder u Exploreru (Windows) ili Finder-u (macOS).
        details = wx.FlexGridSizer(cols=2, vgap=4, hgap=10)
        self.folder_links: dict[str, wx.adv.HyperlinkCtrl] = {}
        for key, label, value, folder in (("db", tr("Baza podataka:"), db.path, Path(db.path).parent),
                                          ("backup", tr("Automatske kopije:"), backup_folder, Path(backup_folder))):
            details.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            link = wx.adv.HyperlinkCtrl(self, label=str(value), url=folder.as_uri())
            link.SetToolTip(tr("Otvori folder"))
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

        close = wx.Button(self, wx.ID_OK, tr("Zatvori"))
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
            wx.MessageBox(tr("Folder još ne postoji (pravi se pri prvoj automatskoj kopiji, kad zatvorite "
                             "program):\n{0}", folder), tr("O programu"), wx.OK | wx.ICON_INFORMATION, self)
            return False
        if self.launch_folder(str(folder)):
            return True
        wx.MessageBox(tr("Folder nije mogao da se otvori:\n{0}", folder), tr("O programu"), wx.OK | wx.ICON_WARNING, self)
        return False

    def write_email(self) -> bool:
        """Klik na adresu otvara novu poruku u programu za e-poštu; ako ga nema, adresa se kopira."""
        if self.launch(f"mailto:{CONTACT_EMAIL}"):
            return True
        copied = (self.copy_text or _copy_to_clipboard)(CONTACT_EMAIL)
        message = (tr("Program za e-poštu nije mogao da se otvori. Adresa je kopirana — nalepite je u svoju e-poštu:")
                   if copied else tr("Program za e-poštu nije mogao da se otvori. Pišite na adresu:"))
        wx.MessageBox(f"{message}\n{CONTACT_EMAIL}", tr("Kontakt"), wx.OK | wx.ICON_INFORMATION, self)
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
        wx.MessageBox(tr("Korisničko uputstvo nije pronađeno:\n{0}", path), tr("Korisničko uputstvo"),
                      wx.OK | wx.ICON_WARNING, parent)
        return False
    if (launch or wx.LaunchDefaultBrowser)(path.as_uri()):
        return True
    wx.MessageBox(tr("Pregledač nije mogao da se otvori. Uputstvo je ovde:\n{0}", path), tr("Korisničko uputstvo"),
                  wx.OK | wx.ICON_WARNING, parent)
    return False


class ChangelogDialog(wx.Dialog):
    """Pomoć → Izmene po verzijama: spisak izmena svih verzija (iz programa, radi i bez interneta)."""

    def __init__(self, parent, path: Path | None = None):
        from dnevnik.services.changes import all_changes_text

        super().__init__(parent, title=tr("Izmene po verzijama"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        path = path or changelog_path()
        try:
            self.text = all_changes_text(path.read_text(encoding="utf-8")) or tr("(spisak izmena je prazan)")
        except OSError:
            self.text = tr("Spisak izmena nije pronađen uz program.")
        heading = wx.StaticText(self, label=tr("{0} — instalirana verzija {1}", APP_NAME, __version__))
        heading.SetFont(heading.GetFont().Bold())
        self.view = wx.TextCtrl(self, value=self.text, style=wx.TE_MULTILINE | wx.TE_READONLY,
                                size=self.FromDIP(wx.Size(680, 420)))
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(heading, 0, wx.ALL, 12)
        sizer.Add(self.view, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(close, 0, wx.ALIGN_RIGHT | wx.ALL, 12)
        self.SetSizerAndFit(sizer)
        shrink_to_screen(self, self.view)
        self.CentreOnParent()
