"""Grafikoni statistike (1.2.9): poštarina i otkup po mesecima, poređenje kurira po ceni i kašnjenju.

Svaki grafikon ima jednu veličinu, pa i jednu boju i jednu osu. Tačni brojevi su u oblačiću i u tabeli statistike."""

from __future__ import annotations

import math
from dataclasses import dataclass

import wx

from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.money import format_amount
from dnevnik.services.shipments import ShipmentFilter, late_limits
from dnevnik.services.stats import MAX_CHART_MONTHS, courier_comparison, monthly_series
from dnevnik.ui.appearance import pick
from dnevnik.ui.widgets import fit_to_screen

MAX_COURIERS = 8


@dataclass(frozen=True)
class Bar:
    label: str
    value: float
    text: str  # vrednost kako se ispisuje
    tip: str


def axis_ticks(top: float, count: int = 4) -> list[float]:
    """Okrugle vrednosti ose (1, 2 ili 5 puta stepen broja 10) od nule do prve iznad `top`."""
    if top <= 0:
        return [0.0, 1.0]
    raw = top / count
    power = 10 ** math.floor(math.log10(raw))
    step = next(m * power for m in (1, 2, 5, 10) if m * power >= raw * 0.999999)
    return [i * step for i in range(math.ceil(top / step - 1e-9) + 1)]


class BarChart(wx.Panel):
    """Stubići (meseci) ili vodoravne trake (kuriri) sa oblačićem iznad svake vrednosti."""

    def __init__(self, parent: wx.Window, title: str, bars: list[Bar], horizontal: bool = False):
        super().__init__(parent, style=wx.FULL_REPAINT_ON_RESIZE)
        self.title, self.bars, self.horizontal = title, bars, horizontal
        self.areas: list[wx.Rect] = []
        self.hovered = -1
        self.SetName(title)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetMinSize(self.FromDIP(wx.Size(300, 140)))
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_MOTION, lambda e: self.hover(self.bar_at(e.GetPosition())))
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda e: self.hover(-1))

    def bar_at(self, point: wx.Point) -> int:
        return next((i for i, area in enumerate(self.areas) if area.Contains(point)), -1)

    def hover(self, index: int) -> None:
        if index == self.hovered:
            return
        self.hovered = index
        if index < 0:
            self.UnsetToolTip()
        else:
            self.SetToolTip(self.bars[index].tip)
        self.Refresh()

    def _on_paint(self, _event) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)))
        dc.Clear()
        gc = wx.GraphicsContext.Create(dc)
        if gc is not None:
            self.draw(gc, *self.GetClientSize())

    def draw(self, gc: wx.GraphicsContext, width: int, height: int) -> None:
        d = self.FromDIP
        ink, muted = pick(wx.Colour("#191919"), wx.Colour("#efefef")), pick(wx.Colour("#666666"), wx.Colour("#9c9c9c"))
        fonts = {"title": self.GetFont().Bold(), "text": self.GetFont().Scaled(0.88)}
        pad = d(10)
        gc.SetFont(fonts["title"], ink)
        gc.DrawText(self.title, pad, d(6))
        top = int(d(6) + gc.GetTextExtent(self.title)[1] + d(8))
        gc.SetFont(fonts["text"], muted)
        self.areas = []
        if not self.bars:
            gc.DrawText(tr("Nema podataka za prikaz."), pad, top)
            return
        area = wx.Rect(pad, top, width - 2 * pad, height - top - d(6))
        if self.horizontal:
            self._draw_rows(gc, area, fonts["text"], ink)
        else:
            self._draw_columns(gc, area, fonts["text"], ink, muted)

    def _fill(self, gc: wx.GraphicsContext, index: int) -> None:
        normal, hover = pick(wx.Colour("#257de0"), wx.Colour("#338ced")), pick(wx.Colour("#1b64be"), wx.Colour("#84b9f3"))
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(hover if index == self.hovered else normal))

    def _draw_columns(self, gc, area: wx.Rect, font: wx.Font, ink: wx.Colour, muted: wx.Colour) -> None:
        d = self.FromDIP
        line = gc.GetTextExtent("0")[1]
        plot_top, plot_bottom = area.y + line + d(4), area.y + area.height - line - d(4)
        tall = max(1, plot_bottom - plot_top)
        highest = max(b.value for b in self.bars)
        ticks = axis_ticks(highest, max(2, min(4, tall // (2 * line))))
        names = [f"{t:,.0f}".replace(",", ".") for t in ticks]
        left = area.x + max(gc.GetTextExtent(n)[0] for n in names) + d(6)
        for tick, name in zip(ticks, names):
            y = plot_bottom - tall * tick / ticks[-1]
            gc.SetPen(wx.Pen(pick(wx.Colour("#e4e4e4"), wx.Colour("#3a3a3a")), 1))
            gc.StrokeLine(left, y, area.x + area.width, y)
            w, h = gc.GetTextExtent(name)
            gc.DrawText(name, left - d(6) - w, y - h / 2)
        slot = (area.x + area.width - left) / len(self.bars)
        thick, radius = min(d(24), slot * 0.7), d(4)
        every = max(1, math.ceil((max(gc.GetTextExtent(b.label)[0] for b in self.bars) + d(4)) / slot))
        peak = max(range(len(self.bars)), key=lambda i: self.bars[i].value)
        for i, bar in enumerate(self.bars):
            x, h = left + slot * i + (slot - thick) / 2, tall * bar.value / ticks[-1]
            self.areas.append(wx.Rect(int(left + slot * i), area.y, max(1, int(slot)), area.height))
            if h > 0:
                self._fill(gc, i)
                r = min(radius, h / 2)
                gc.DrawRoundedRectangle(x, plot_bottom - h, thick, h, r)
                gc.DrawRectangle(x, plot_bottom - h + r, thick, h - r)  # ravno pri dnu
            gc.SetFont(font, muted)
            if i % every == 0:
                w = gc.GetTextExtent(bar.label)[0]
                gc.DrawText(bar.label, left + slot * (i + 0.5) - w / 2, plot_bottom + d(4))
            if i == peak:  # samo najveća vrednost je ispisana; ostale su u oblačiću
                gc.SetFont(font, ink)
                w, th = gc.GetTextExtent(bar.text)
                gc.DrawText(bar.text, min(max(left, left + slot * (i + 0.5) - w / 2), area.x + area.width - w),
                            plot_bottom - h - th - d(1))

    def _draw_rows(self, gc, area: wx.Rect, font: wx.Font, ink: wx.Colour) -> None:
        d = self.FromDIP
        gc.SetFont(font, ink)
        names = max(gc.GetTextExtent(b.label)[0] for b in self.bars) + d(8)
        values = max(gc.GetTextExtent(b.text)[0] for b in self.bars) + d(8)
        left, room = area.x + names, max(1, area.width - names - values)
        slot = min(d(30), area.height / len(self.bars))
        thick, radius = min(d(16), slot * 0.7), d(4)
        highest = max(b.value for b in self.bars) or 1  # sve nule (npr. niko ne kasni) su isto podatak
        for i, bar in enumerate(self.bars):
            y, w = area.y + slot * i, room * bar.value / highest
            self.areas.append(wx.Rect(area.x, int(y), area.width, max(1, int(slot))))
            if w > 0:
                self._fill(gc, i)
                r = min(radius, w / 2, thick / 2)
                gc.DrawRoundedRectangle(left, y + (slot - thick) / 2, w, thick, r)
                gc.DrawRectangle(left, y + (slot - thick) / 2, w - r, thick)
            th = gc.GetTextExtent(bar.label)[1]
            gc.DrawText(bar.label, area.x, y + (slot - th) / 2)
            gc.DrawText(bar.text, left + w + d(6), y + (slot - th) / 2)


class ChartsDialog(wx.Dialog):
    """Grafikoni za firmu i godinu izabrane u statistici."""

    def __init__(self, parent: wx.Window, db: Database, flt: ShipmentFilter, scope: str):
        super().__init__(parent, title=tr("Grafikoni — {0}", scope), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 1040, 620)
        with db.session() as s:
            days = late_limits(s)[0]
            months = monthly_series(s, flt)
            couriers = courier_comparison(s, flt, days)
        shown = couriers[:MAX_COURIERS]

        def money(value) -> str:
            return f"{format_amount(value)} RSD"

        def monthly(title: str, field: str) -> BarChart:
            return BarChart(self, title, [
                Bar(f"{m.month:02d}/{m.year % 100:02d}", float(getattr(m.figures, field)), money(getattr(m.figures, field)),
                    f"{m.label}: {money(getattr(m.figures, field))}\n{tr('Pošiljaka: {0}', m.figures.count)}")
                for m in months])

        self.charts = [
            monthly(tr("Poštarina po mesecima (RSD, plaća pošiljalac)"), "postage_sender"),
            monthly(tr("Otkup po mesecima (RSD)"), "cod_total"),
            BarChart(self, tr("Prosečna poštarina po pošiljci"), [
                Bar(c.name, float(c.average_postage), money(c.average_postage),
                    f"{c.name}: {money(c.average_postage)}\n{tr('Pošiljaka sa poštarinom: {0}', c.priced)}")
                for c in shown if c.priced], horizontal=True),
            BarChart(self, tr("Kasni sa isporukom (duže od {0} dana)", days), [
                Bar(c.name, c.late_share, f"{c.late_share * 100:.0f}%",
                    f"{c.name}: {tr('kasnilo {0} od {1}', c.late, c.measured)}")
                for c in shown if c.measured], horizontal=True),
        ]
        grid = wx.GridSizer(cols=2, vgap=self.FromDIP(8), hgap=self.FromDIP(8))
        for chart in self.charts:
            grid.Add(chart, 1, wx.EXPAND)
        notes = [tr("Tačan iznos se vidi kada mišem pređete preko grafikona. Kašnjenje se računa samo za pošiljke za koje "
                    "je zapisan dan isporuke i za one koje još kasne.")]
        if len(months) == MAX_CHART_MONTHS:
            notes.append(tr("Prikazano je poslednjih {0} meseci.", MAX_CHART_MONTHS))
        if len(couriers) > MAX_COURIERS:
            notes.append(tr("Prikazano je {0} kurira sa najviše pošiljaka.", MAX_COURIERS))
        hint = wx.StaticText(self, label=" ".join(notes))
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        hint.Wrap(self.GetClientSize().width - close.GetBestSize().width - self.FromDIP(40))
        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.Add(hint, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        bottom.Add(close, 0, wx.ALIGN_CENTER_VERTICAL)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(grid, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(bottom, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizer(sizer)
        self.CentreOnParent()
