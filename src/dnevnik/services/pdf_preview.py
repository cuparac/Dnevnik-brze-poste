"""Pregled PDF-a pre čuvanja (1.2.9, zahtev vlasnika).

Dok ReportLab pravi PDF, `PageRecorder` beleži sve što se crta (tekst, linije, pravougaonike), pa se strane u programu
crtaju iz istog prolaza iz kog je nastao fajl. Za crtanje se koristi Pillow, koji ReportLab već zahteva: nema nove
biblioteke ni programa za PDF, isto na svim platformama. Pokriveno je ono što izveštaji programa koriste (bez slika).
"""

from __future__ import annotations

import marshal
import zlib
from dataclasses import dataclass
from functools import lru_cache

from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfgen.textobject import PDFTextObject


def _rgb(color) -> tuple[int, int, int]:
    c = colors.toColor(color if color is not None else colors.black)
    return round(c.red * 255), round(c.green * 255), round(c.blue * 255)


@dataclass
class Page:
    width: float  # pt
    height: float
    data: bytes  # sažeto: izveštaj sa 50.000 pošiljaka ima preko hiljadu strana

    def items(self) -> list[tuple]:
        return marshal.loads(zlib.decompress(self.data))

    def text(self) -> str:
        return "\n".join(item[6] for item in self.items() if item[0] == "t")


class _Text(PDFTextObject):
    """Prati stvarni položaj teksta (`_line_*` je početak reda, `_at` mesto sledećeg slova)."""

    def setTextOrigin(self, x, y):
        super().setTextOrigin(x, y)
        self._line_x = self._at = x
        self._line_y = y

    def moveCursor(self, dx, dy):
        super().moveCursor(dx, dy)
        self._line_x += dx
        self._line_y -= dy
        self._at = self._line_x

    def _next_line(self) -> None:
        self._line_y -= self._leading
        self._at = self._line_x

    def textLine(self, text=""):
        super().textLine(text)
        self._next_line()

    def _textOut(self, text, TStar=0):
        super()._textOut(text, TStar)
        if TStar:
            self._next_line()

    def _formatText(self, text):
        if text:
            width = self._canvas.stringWidth(text, self._fontname, self._fontsize)
            color = getattr(self, "_fillColorObj", None) or self._canvas._fillColorObj
            self._canvas.record_text(self._at, self._line_y + self._rise, self._fontname, self._fontsize, _rgb(color),
                                     str(text), width)
            self._at += width
        return super()._formatText(text)


class PageRecorder(Canvas):
    """Pravi isti PDF kao `Canvas`, a strane dodaje u `pages`."""

    pages: list[Page]

    def __init__(self, *args, **kwargs):
        self._items: list[tuple] = []
        super().__init__(*args, **kwargs)

    def beginText(self, x=0, y=0, direction=None):
        return _Text(self, x, y, direction=direction)

    def record_text(self, x, y, font, size, rgb, text, width) -> None:
        self._items.append(("t", *self.absolutePosition(x, y), font, size, rgb, text, width))

    def _record_line(self, x1, y1, x2, y2) -> None:
        self._items.append(("l", *self.absolutePosition(x1, y1), *self.absolutePosition(x2, y2),
                            _rgb(self._strokeColorObj), self._lineWidth))

    def line(self, x1, y1, x2, y2):
        super().line(x1, y1, x2, y2)
        self._record_line(x1, y1, x2, y2)

    def lines(self, linelist):
        linelist = list(linelist)
        super().lines(linelist)
        for one in linelist:
            self._record_line(*one)

    def rect(self, x, y, width, height, stroke=1, fill=0):
        super().rect(x, y, width, height, stroke, fill)
        self._items.append(("r", *self.absolutePosition(x, y), *self.absolutePosition(x + width, y + height),
                            _rgb(self._strokeColorObj) if stroke else None,
                            _rgb(self._fillColorObj) if fill else None, self._lineWidth))

    def showPage(self):
        width, height = self._pagesize
        self.pages.append(Page(float(width), float(height), zlib.compress(marshal.dumps(self._items), 1)))
        self._items = []
        super().showPage()


def recorder(pages: list[Page]):
    """Klasa za `doc.build(canvasmaker=…)` koja strane upisuje u `pages`."""
    return type("Recorder", (PageRecorder,), {"pages": pages})


@lru_cache(maxsize=64)
def _font(name: str, size: float):
    from PIL import ImageFont

    path = pdfmetrics.getFont(name).face.filename  # isti sistemski font koji je upisan u PDF
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)


def render(page: Page, scale: float):
    """Strana kao Pillow slika; `scale` je broj tačaka ekrana po pt. Crta se dvostruko veća, pa smanji (glatka slova)."""
    from PIL import Image, ImageDraw

    size = max(1, round(page.width * scale)), max(1, round(page.height * scale))
    over = 2 if size[0] * size[1] < 4_000_000 else 1
    z = scale * over
    image = Image.new("RGB", (size[0] * over, size[1] * over), "white")
    draw = ImageDraw.Draw(image)

    def at(x, y):
        return x * z, (page.height - y) * z

    for item in page.items():
        if item[0] == "t":
            _t, x, y, font, points, rgb, text, _width = item
            face = _font(font, round(points * z, 2))
            left, base = at(x, y)
            # Slova na ekranu su za delić šira ili uža nego u PDF-u, pa se svaka reč crta na svom tačnom mestu:
            # razlika se ne sabira, a početak reda i brojevi poravnati desno ostaju poravnati.
            metrics, start = pdfmetrics.getFont(font), 0
            for word in text.split(" "):
                if word:
                    place = left + metrics.stringWidth(text[:start], points) * z
                    place += (metrics.stringWidth(word, points) * z - face.getlength(word)) / 2
                    draw.text((place, base), word, font=face, fill=rgb, anchor="ls")
                start += len(word) + 1
        elif item[0] == "l":
            _t, x1, y1, x2, y2, rgb, width = item
            draw.line([at(x1, y1), at(x2, y2)], fill=rgb, width=max(over, round(width * z)))
        else:
            _t, x1, y1, x2, y2, stroke, fill, width = item
            (a, b), (c, d) = at(x1, y1), at(x2, y2)
            draw.rectangle([min(a, c), min(b, d), max(a, c), max(b, d)], fill=fill, outline=stroke,
                           width=max(over, round(width * z)) if stroke else 0)
    return image if over == 1 else image.resize(size, Image.Resampling.BOX)
