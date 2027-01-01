"""Pregled dokumenta (1.2.9, zahtev vlasnika): PDF se prvo vidi u programu, pa se tek onda štampa ili čuva."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from dnevnik.i18n import tr
from dnevnik.ui import printing
from dnevnik.ui.widgets import fit_to_screen

if TYPE_CHECKING:  # ReportLab se učitava tek kad se pravi PDF (brže pokretanje programa)
    from dnevnik.services.pdf_preview import Page

FIT_WIDTH, FIT_PAGE = -1, 0
ZOOMS = [(tr("Širina prozora"), FIT_WIDTH), (tr("Cela strana"), FIT_PAGE), ("100%", 100), ("150%", 150), ("200%", 200)]
MARGIN = 12


class PageView(wx.ScrolledWindow):
    """Jedna strana na sivoj podlozi; crta se samo kad se promeni strana, uvećanje ili veličina prozora."""

    def __init__(self, parent, pages: list[Page]):
        super().__init__(parent, style=wx.BORDER_THEME | wx.HSCROLL | wx.VSCROLL)
        self.pages, self.index, self.zoom = pages, 0, FIT_WIDTH
        self.bitmap: wx.Bitmap | None = None
        self._drawn = None
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetScrollRate(16, 16)
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_SIZE, lambda e: (self.draw(), e.Skip()))

    def page_scale(self) -> float:
        """Tačaka prozora po pt."""
        page = self.pages[self.index]
        if self.zoom > 0:
            return self.zoom / 100 * self.FromDIP(96) / 72
        # Ceo prostor bez klizača (umanjen za klizač), da se pri menjanju veličine ne bi stalno pojavljivao i nestajao.
        bar = max(wx.SystemSettings.GetMetric(wx.SYS_VSCROLL_X, self), 0)
        width = max(self.GetSize().width - bar - 2 * MARGIN - 4, 50)
        height = max(self.GetSize().height - bar - 2 * MARGIN - 4, 50)
        fit = width / page.width
        return fit if self.zoom == FIT_WIDTH else min(fit, height / page.height)

    def draw(self) -> None:
        from dnevnik.services.pdf_preview import render

        scale = self.page_scale()
        if self._drawn == (self.index, scale):
            self.Refresh()
            return
        self._drawn = (self.index, scale)
        dense = self.GetContentScaleFactor() if wx.Platform == "__WXMAC__" else 1.0  # Retina: oštra slova
        image = render(self.pages[self.index], scale * dense)
        self.bitmap = wx.Bitmap.FromBuffer(image.width, image.height, image.tobytes())
        if dense != 1.0:
            self.bitmap.SetScaleFactor(dense)
        size = self._size()
        self.SetVirtualSize(size.width + 2 * MARGIN, size.height + 2 * MARGIN)
        self.Refresh()

    def _size(self) -> wx.Size:
        return wx.Size(*(round(x) for x in self.bitmap.GetLogicalSize()))

    def _on_paint(self, _event) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(wx.Colour(128, 132, 138)))
        dc.Clear()
        if self.bitmap is None:
            return
        self.DoPrepareDC(dc)
        size = self._size()
        x = max((self.GetClientSize().width - size.width) // 2, MARGIN)
        dc.DrawBitmap(self.bitmap, x, MARGIN)


class PreviewDialog(wx.Dialog):
    """`save` pita gde se čuva i čuva; vraća False ako je korisnik odustao ili nije uspelo — pregled tada ostaje otvoren."""

    def __init__(self, parent, title: str, pages: list[Page], save: Callable[[wx.Window], bool],
                 on_print: Callable[[], None] | None = None):
        super().__init__(parent, title=tr("Pregled — {0}", title),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX)
        self.pages, self.save, self.on_print, self.title = pages, save, on_print, title
        self.view = PageView(self, pages)
        self.prev_btn = wx.Button(self, label=tr("← Prethodna"))
        self.next_btn = wx.Button(self, label=tr("Sledeća →"))
        self.page_label = wx.StaticText(self, label=tr("Strana {0} od {1}", len(pages), len(pages)))
        self.zoom = wx.Choice(self, choices=[label for label, _z in ZOOMS])
        self.zoom.SetMinSize(self.FromDIP(wx.Size(150, -1)))
        self.zoom.SetSelection(0)
        self.save_btn = wx.Button(self, label=tr("Sačuvaj PDF…"))
        self.save_btn.SetDefault()
        self.print_btn = wx.Button(self, label=tr("Štampaj…"))
        self.info = wx.StaticText(self, label=tr("Dokument još nije sačuvan."))
        close = wx.Button(self, wx.ID_CANCEL, tr("Zatvori"))
        self.SetEscapeId(wx.ID_CANCEL)

        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(self.prev_btn, 0, wx.RIGHT, 6)
        top.Add(self.next_btn, 0, wx.RIGHT, 12)
        top.Add(self.page_label, 0, wx.ALIGN_CENTER_VERTICAL)
        top.AddStretchSpacer()
        top.Add(wx.StaticText(self, label=tr("Prikaz:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        top.Add(self.zoom, 0, wx.ALIGN_CENTER_VERTICAL)
        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.Add(self.info, 1, wx.ALIGN_CENTER_VERTICAL)
        bottom.Add(close, 0, wx.RIGHT, 6)
        bottom.Add(self.print_btn, 0, wx.RIGHT, 6)
        bottom.Add(self.save_btn, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 0, wx.EXPAND | wx.ALL, 12)
        sizer.Add(self.view, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(bottom, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.prev_btn.Bind(wx.EVT_BUTTON, lambda e: self.show_page(self.view.index - 1))
        self.next_btn.Bind(wx.EVT_BUTTON, lambda e: self.show_page(self.view.index + 1))
        self.zoom.Bind(wx.EVT_CHOICE, lambda e: self._on_zoom())
        self.save_btn.Bind(wx.EVT_BUTTON, lambda e: self.on_save())
        self.print_btn.Bind(wx.EVT_BUTTON, lambda e: self.print_document())
        self.show_page(0)
        self.SetMinSize(self.FromDIP(wx.Size(520, 320)))
        fit_to_screen(self, 1060, 860)
        self.CentreOnParent()

    def show_page(self, index: int) -> None:
        self.view.index = min(max(index, 0), len(self.pages) - 1)
        self.page_label.SetLabel(tr("Strana {0} od {1}", self.view.index + 1, len(self.pages)))
        self.prev_btn.Enable(self.view.index > 0)
        self.next_btn.Enable(self.view.index < len(self.pages) - 1)
        self.view.draw()
        self.view.Scroll(0, 0)

    def _on_zoom(self) -> None:
        self.view.zoom = ZOOMS[self.zoom.GetSelection()][1]
        self.view.draw()

    def print_document(self) -> bool:
        """Pregled posle štampe ostaje otvoren, pa dokument može i da se sačuva."""
        if not printing.print_pages(self, self.title, self.pages):
            return False
        self.info.SetLabel(tr("Poslato na štampač."))
        if self.on_print:
            self.on_print()
        return True

    def on_save(self) -> None:
        if self.save(self):
            self.EndModal(wx.ID_OK)


show_modal = PreviewDialog.ShowModal  # zamenjivo u testovima


def ask_pdf_path(parent: wx.Window, name: str) -> Path | None:
    """Gde se čuva PDF; prozori je koriste kao svoju metodu `ask_path`."""
    with wx.FileDialog(parent, tr("Sačuvaj PDF"), defaultFile=name, wildcard="PDF (*.pdf)|*.pdf",
                       style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
        return Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None


def preview_and_save(parent: wx.Window, title: str, make: Callable[[Path, list[Page]], bool], name: str,
                     ask_path: Callable[[str], Path | None],
                     on_print: Callable[[], None] | None = None) -> Path | None:
    """Pravi PDF u privremenom folderu, prikazuje ga i na „Sačuvaj PDF…“ čuva baš taj fajl. Vraća gde je sačuvan
    ili None. `make` sam javlja svoju grešku i tada vraća False."""
    saved: list[Path] = []
    with tempfile.TemporaryDirectory(prefix="dnevnik-pregled-", ignore_cleanup_errors=True) as folder:
        draft, pages = Path(folder) / "pregled.pdf", []
        if not make(draft, pages):
            return None

        def save(dialog: wx.Window) -> bool:
            path = ask_path(name)
            if path is None:
                return False
            try:
                shutil.copyfile(draft, path)
            except OSError as err:  # npr. stari fajl istog naziva je otvoren u drugom programu
                wx.MessageBox(tr("PDF nije sačuvan:\n{0}", err), title, wx.OK | wx.ICON_ERROR, dialog)
                return False
            saved.append(path)
            return True

        with PreviewDialog(parent, title, pages, save, on_print) as dlg:
            show_modal(dlg)
    return saved[0] if saved else None
