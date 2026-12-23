"""Štampa dokumenta iz pregleda (1.2.9, zahtev vlasnika): isti sadržaj kao u PDF-u, preko sistemskog prozora za štampu.

Tekst se šalje štampaču kao tekst (ne kao slika), pa je oštar, a i dugačak izveštaj je mali posao za štampač.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import wx

from dnevnik.i18n import tr

if TYPE_CHECKING:
    from dnevnik.services.pdf_preview import Page

UNITS = 20  # logičkih jedinica po pt: položaji i veličine slova su celi brojevi, a ovo je dovoljno precizno


class PagePainter:
    """Crta strane na bilo koji wx.DC (štampač, a u testovima slika)."""

    def __init__(self, dc: wx.DC):
        self.dc = dc
        self.fonts: dict[tuple[str, float], wx.Font] = {}

    def _font(self, name: str, points: float) -> wx.Font:
        key = (name, points)
        if key not in self.fonts:
            from reportlab.pdfbase import pdfmetrics

            metrics = pdfmetrics.getFont(name)
            family = metrics.face.familyName  # sistemski font iz PDF-a: Arial, Tahoma ili Segoe UI
            family = family.decode("latin-1") if isinstance(family, bytes) else family
            weight = wx.FONTWEIGHT_BOLD if name.endswith("-Bold") else wx.FONTWEIGHT_NORMAL
            wanted = points * UNITS

            def make(height: float) -> wx.Font:
                return wx.Font(wx.Size(0, max(1, round(height))), wx.FONTFAMILY_SWISS, wx.FONTSTYLE_NORMAL, weight,
                               False, family)

            # Sistemi različito tumače veličinu slova na štampaču, pa se proveri na uzorku i po potrebi ispravi.
            sample = "Broj pošiljke 0123456789"
            font = make(wanted)
            self.dc.SetFont(font)
            measured = self.dc.GetTextExtent(sample).width
            if measured > 0:
                font = make(wanted * metrics.stringWidth(sample, points) * UNITS / measured)
            self.fonts[key] = font
        return self.fonts[key]

    def paint(self, page: Page, x: float, y: float, scale: float) -> None:
        """`x`, `y` — gornji levi ugao strane u tačkama uređaja; `scale` — tačaka uređaja po pt."""
        from reportlab.pdfbase import pdfmetrics

        dc = self.dc
        dc.SetDeviceOrigin(round(x), round(y))
        dc.SetUserScale(scale / UNITS, scale / UNITS)
        dc.SetBackgroundMode(wx.BRUSHSTYLE_TRANSPARENT)

        def at(px: float, py: float) -> tuple[int, int]:
            return round(px * UNITS), round((page.height - py) * UNITS)

        def pen(rgb, width: float) -> wx.Pen:
            return wx.Pen(wx.Colour(*rgb), max(1, round(width * UNITS))) if rgb else wx.TRANSPARENT_PEN

        for item in page.items():
            if item[0] == "t":
                _t, tx, ty, name, points, rgb, text, _width = item
                dc.SetFont(self._font(name, points))
                dc.SetTextForeground(wx.Colour(*rgb))
                metrics, start = pdfmetrics.getFont(name), 0
                for word in text.split(" "):  # svaka reč na svom mestu, kao u pregledu
                    if word:
                        width, height, descent, _lead = dc.GetFullTextExtent(word)
                        left, base = at(tx + metrics.stringWidth(text[:start], points), ty)
                        left += round((metrics.stringWidth(word, points) * UNITS - width) / 2)
                        dc.DrawText(word, left, base - (height - descent))
                    start += len(word) + 1
            elif item[0] == "l":
                _t, x1, y1, x2, y2, rgb, width = item
                dc.SetPen(pen(rgb, width))
                dc.DrawLine(*at(x1, y1), *at(x2, y2))
            else:
                _t, x1, y1, x2, y2, stroke, fill, width = item
                (a, b), (c, d) = at(x1, y1), at(x2, y2)
                dc.SetPen(pen(stroke, width))
                dc.SetBrush(wx.Brush(wx.Colour(*fill)) if fill else wx.TRANSPARENT_BRUSH)
                dc.DrawRectangle(min(a, c), min(b, d), abs(c - a), abs(d - b))


class PagesPrintout(wx.Printout):
    def __init__(self, title: str, pages: list[Page]):
        super().__init__(title)
        self.pages = pages

    def HasPage(self, page):
        return 1 <= page <= len(self.pages)

    def GetPageInfo(self):
        return 1, len(self.pages), 1, len(self.pages)

    def OnPrintPage(self, number):
        page, dc, paper = self.pages[number - 1], self.GetDC(), self.GetPaperRectPixels()
        # Strana se uklapa u papir (na papiru A4 je 1:1) i po potrebi centrira.
        scale = min(paper.width / page.width, paper.height / page.height)
        PagePainter(dc).paint(page, paper.x + (paper.width - page.width * scale) / 2,
                              paper.y + (paper.height - page.height * scale) / 2, scale)
        return True


def print_settings(pages: list[Page]) -> wx.PrintDialogData:
    data = wx.PrintData()
    data.SetPaperId(wx.PAPER_A4)
    data.SetOrientation(wx.LANDSCAPE if pages[0].width > pages[0].height else wx.PORTRAIT)
    settings = wx.PrintDialogData(data)
    settings.SetMinPage(1)
    settings.SetMaxPage(len(pages))
    settings.SetFromPage(1)
    settings.SetToPage(len(pages))
    settings.EnablePageNumbers(len(pages) > 1)
    settings.SetAllPages(True)
    return settings


def print_pages(parent: wx.Window, title: str, pages: list[Page]) -> bool:
    """Sistemski prozor (izbor štampača, strana i broja primeraka), pa štampa. False ako korisnik odustane ili ne uspe."""
    printer = wx.Printer(print_settings(pages))
    printout = PagesPrintout(title, pages)
    try:
        if printer.Print(parent, printout, True):
            return True
    finally:
        printout.Destroy()
    if printer.GetLastError() == wx.PRINTER_ERROR:
        wx.MessageBox(tr("Dokument nije odštampan. Proverite da li je štampač uključen i podešen na ovom računaru."),
                      title, wx.OK | wx.ICON_WARNING, parent)
    return False
