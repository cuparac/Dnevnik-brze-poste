"""Zajedničke kontrole: polje datuma sa automatskim tačkama, kalendar, lista predloga ispod polja."""

from __future__ import annotations

from datetime import date
from typing import Callable

import wx
import wx.adv

from dnevnik.dates import DateError, auto_dots, format_date, parse_date
from dnevnik.i18n import tr


class DateField(wx.TextCtrl):
    """Datum kao dan.mesec.godina. Dok se kucaju cifre, tačke se dodaju same (05122026 → 05.12.2026.)."""

    def __init__(self, parent, value: date | None = None, allow_empty: bool = False, size=wx.DefaultSize):
        super().__init__(parent, value=format_date(value) if value else "", size=size)
        self.allow_empty = allow_empty
        self.SetHint(tr("dd.mm.gggg."))
        self._last = self.GetValue()
        self.Bind(wx.EVT_TEXT, self._on_text)
        self.Bind(wx.EVT_SET_FOCUS, self._on_focus)

    def _on_text(self, event) -> None:
        new = self.GetValue()
        # Samo pri dodavanju znakova na kraj (brisanje i izmena u sredini ostaju kako ih korisnik radi).
        if len(new) > len(self._last) and self.GetInsertionPoint() >= len(new) - 1:
            formatted = auto_dots(new)
            if formatted != new:
                self.ChangeValue(formatted)
                self.SetInsertionPointEnd()
        self._last = self.GetValue()
        event.Skip()

    def _on_focus(self, event) -> None:
        # Ceo datum se označi, pa novi unos odmah zamenjuje stari.
        wx.CallAfter(self._select_all)
        event.Skip()

    def _select_all(self) -> None:
        if self:
            self.SelectAll()

    def type_text(self, text: str) -> None:
        """Unos znak po znak kao sa tastature (koristi se u testovima)."""
        for ch in text:
            self.AppendText(ch)

    def get_date(self) -> date | None:
        text = self.GetValue().strip()
        if not text and self.allow_empty:
            return None
        return parse_date(text)

    def set_date(self, value: date | None) -> None:
        self.ChangeValue(format_date(value) if value else "")
        self._last = self.GetValue()


class CalendarDialog(wx.Dialog):
    """Izbor datuma mišem; dupli klik ili „Izaberi“ potvrđuje."""

    def __init__(self, parent, current: date):
        super().__init__(parent, title=tr("Izaberite datum"))
        self.selected = current
        self.calendar = wx.adv.CalendarCtrl(
            self, date=wx.DateTime.FromDMY(current.day, current.month - 1, current.year),
            style=wx.adv.CAL_MONDAY_FIRST | wx.adv.CAL_SHOW_HOLIDAYS,
        )
        self.calendar.Bind(wx.adv.EVT_CALENDAR, self._on_ok)
        buttons = wx.StdDialogButtonSizer()
        ok = wx.Button(self, wx.ID_OK, tr("Izaberi"))
        ok.SetDefault()
        ok.Bind(wx.EVT_BUTTON, self._on_ok)
        buttons.AddButton(ok)
        buttons.AddButton(wx.Button(self, wx.ID_CANCEL, tr("Otkaži")))
        buttons.Realize()
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.calendar, 0, wx.ALL | wx.ALIGN_CENTER, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    def pick(self) -> date:
        dt = self.calendar.GetDate()
        return date(dt.GetYear(), dt.GetMonth() + 1, dt.GetDay())

    def _on_ok(self, _event) -> None:
        self.selected = self.pick()
        self.EndModal(wx.ID_OK)


def calendar_bitmap(size: int) -> wx.Bitmap:
    """Sličica kalendara (crta se u programu, bez fajla): beli list sa plavim zaglavljem i poljima dana."""
    # Crta se u wx.Image sa providnom pozadinom (pouzdano na Windows-u i macOS-u), pa se pretvara u bitmapu.
    image = wx.Image(size, size)
    image.InitAlpha()
    image.SetAlpha(bytes(size * size))
    gc = wx.GraphicsContext.Create(image)
    u = size / 16  # crta se na mreži 16 × 16
    blue, grey = wx.Colour(37, 99, 175), wx.Colour(110, 110, 110)
    gc.SetPen(wx.Pen(grey, max(1, round(u))))
    gc.SetBrush(wx.Brush(wx.WHITE))
    gc.DrawRoundedRectangle(1.5 * u, 2.5 * u, 13 * u, 12 * u, 1.5 * u)
    gc.SetPen(wx.TRANSPARENT_PEN)
    gc.SetBrush(wx.Brush(blue))
    gc.DrawRectangle(2 * u, 3 * u, 12 * u, 3 * u)
    gc.SetBrush(wx.Brush(grey))
    for x in (4.5, 10.5):  # „karike“ na vrhu
        gc.DrawRectangle(x * u, 1 * u, 1.2 * u, 3 * u)
    gc.SetBrush(wx.Brush(blue))
    for row in range(3):
        for col in range(4):
            gc.DrawRectangle((3.2 + col * 2.6) * u, (7.4 + row * 2.2) * u, 1.6 * u, 1.4 * u)
    del gc  # tek tada se nacrtano upisuje u sliku
    return wx.Bitmap(image)


def calendar_button(parent: wx.Window) -> wx.BitmapButton:
    """Malo dugme sa sličicom kalendara (oštra i na ekranima sa uvećanjem)."""
    base = 16
    bundle = wx.BitmapBundle.FromBitmaps([calendar_bitmap(base), calendar_bitmap(base * 2)])
    button = wx.BitmapButton(parent, bitmap=bundle, style=wx.BU_EXACTFIT)
    button.SetToolTip(tr("Kalendar — izaberite datum"))
    return button


def date_row(parent: wx.Window, field: DateField, on_change=None, compact: bool = False) -> wx.BoxSizer:
    """Polje datuma i dugme za kalendar jedno pored drugog; `on_change()` se poziva posle izbora u kalendaru.

    `compact`: umesto dugmeta „Kalendar…“ mala sličica kalendara (npr. u traci sa filterima).
    """
    button = calendar_button(parent) if compact else wx.Button(parent, label=tr("Kalendar…"), style=wx.BU_EXACTFIT)

    def on_calendar(_event) -> None:
        try:
            current = field.get_date() or date.today()
        except DateError:
            current = date.today()
        with CalendarDialog(field.GetTopLevelParent(), current) as dlg:
            chosen = dlg.ShowModal() == wx.ID_OK
            if chosen:
                field.set_date(dlg.selected)
        field.SetFocus()
        if chosen and on_change is not None:
            on_change()

    button.Bind(wx.EVT_BUTTON, on_calendar)
    field.calendar_button = button
    row = wx.BoxSizer(wx.HORIZONTAL)
    row.Add(field, 1, wx.EXPAND | wx.RIGHT, 4)
    row.Add(button, 0)
    return row


class SuggestionPopup:
    """Lista predloga ispod tekstualnog polja (npr. primaoci dok se kuca ime).

    `fetch(text)` vraća listu (oznaka, vrednost); `on_pick(vrednost)` se poziva pri izboru.
    Tastatura: strelice gore/dole biraju, Enter potvrđuje, Esc zatvara.
    """

    MIN_CHARS = 2

    def __init__(self, field: wx.TextCtrl, fetch: Callable[[str], list[tuple[str, object]]],
                 on_pick: Callable[[object], None]):
        self.field = field
        self.fetch = fetch
        self.on_pick = on_pick
        self.values: list[object] = []
        self.enabled = True
        self.accepted: str | None = None  # već upisana vrednost: za nju se predlozi ne nude (vidi `accept`)
        self.popup = wx.PopupWindow(field.GetTopLevelParent(), wx.BORDER_SIMPLE)
        self.listbox = wx.ListBox(self.popup, style=wx.LB_SINGLE)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.listbox, 1, wx.EXPAND)
        self.popup.SetSizer(sizer)
        # Na Windows-u lista u ovakvom prozoru ne dobija fokus, pa je klik ne označi (izbor je radio samo strelicama;
        # prijavio vlasnik, 1.2.12). Zato se red pod mišem traži po položaju, već pri pritisku.
        self.listbox.Bind(wx.EVT_LEFT_DOWN, self._on_click)
        self.listbox.Bind(wx.EVT_LEFT_UP, self._on_click)
        field.Bind(wx.EVT_TEXT, self._on_text)
        field.Bind(wx.EVT_KILL_FOCUS, self._on_kill_focus)

    def is_shown(self) -> bool:
        return self.popup.IsShown()

    def _on_text(self, event) -> None:
        event.Skip()
        if self.enabled:
            self.update()

    def accept(self) -> None:
        """Sadašnji tekst polja je već izabran ili sačuvan: lista se otvara tek kad ga korisnik promeni."""
        self.accepted = self.field.GetValue().strip()

    def is_accepted(self) -> bool:
        return self.accepted is not None and self.field.GetValue().strip() == self.accepted

    def update(self) -> None:
        text = self.field.GetValue().strip()
        items = self.fetch(text) if len(text) >= self.MIN_CHARS and not self.is_accepted() else []
        if not items:
            self.hide()
            return
        self.values = [v for _label, v in items]
        self.listbox.Set([label for label, _v in items])
        self.listbox.SetSelection(wx.NOT_FOUND)
        width = max(self.field.GetSize().width, 360)
        row_h = self.listbox.GetCharHeight() + 6
        self.popup.SetSize((width, min(len(items), 8) * row_h + 8))
        self.popup.Layout()
        self.popup.Position(self.field.ClientToScreen((0, 0)), (0, self.field.GetSize().height))
        if not self.popup.IsShown():
            self.popup.Show()

    def hide(self) -> None:
        if self.popup.IsShown():
            self.popup.Hide()

    def move(self, step: int) -> None:
        count = self.listbox.GetCount()
        if count:
            current = self.listbox.GetSelection()
            new = 0 if current == wx.NOT_FOUND else max(0, min(count - 1, current + step))
            self.listbox.SetSelection(new)

    def has_selection(self) -> bool:
        return self.is_shown() and self.listbox.GetSelection() != wx.NOT_FOUND

    def pick(self) -> None:
        idx = self.listbox.GetSelection()
        if idx == wx.NOT_FOUND:
            return
        value = self.values[idx]
        self.hide()
        self.enabled = False  # popunjavanje polja ne sme ponovo da otvori listu
        try:
            self.on_pick(value)
            self.accept()
        finally:
            self.enabled = True

    def _on_click(self, event: wx.MouseEvent) -> None:
        row = self.listbox.HitTest(event.GetPosition())
        if row == wx.NOT_FOUND or not self.is_shown():
            event.Skip()
            return
        self.listbox.SetSelection(row)
        wx.CallAfter(self._pick_clicked)

    def _pick_clicked(self) -> None:
        if self.field and self.is_shown():  # pritisak i puštanje dugmeta su jedan izbor
            self.pick()

    def _on_kill_focus(self, event) -> None:
        event.Skip()
        # Kasnije, da klik mišem na listu stigne da se obradi.
        wx.CallLater(200, self._hide_if_unfocused)

    def _hide_if_unfocused(self) -> None:
        if self.field and wx.Window.FindFocus() not in (self.field, self.listbox):
            self.hide()

    def handle_key(self, key: int) -> bool:
        """Obrada tastera iz dijaloga; vraća True ako je taster iskorišćen."""
        if not self.is_shown():
            return False
        if key == wx.WXK_DOWN:
            self.move(1)
            return True
        if key == wx.WXK_UP:
            self.move(-1)
            return True
        if key == wx.WXK_ESCAPE:
            self.hide()
            return True
        if key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and self.has_selection():
            self.pick()
            return True
        return False

    def destroy(self) -> None:
        if self.popup:
            self.popup.Destroy()


def window_timer(win: wx.Window, handler: Callable[[], object]) -> wx.Timer:
    """Tajmer koji se zaustavlja sa prozorom. Običan `wx.Timer` okine i posle zatvaranja (npr. ukucana pretraga, pa
    odmah zatvoren prozor), a tada prozora više nema i ceo program se sruši (nađeno u testovima, 1.2.12)."""
    timer, ident = wx.Timer(win), win.GetId()  # pri gašenju događaj nosi drugi Python objekat, pa se poredi oznaka

    def on_destroy(event: wx.WindowDestroyEvent) -> None:
        if event.GetId() == ident:
            timer.Stop()
        event.Skip()

    win.Bind(wx.EVT_TIMER, lambda _e: handler(), timer)
    win.Bind(wx.EVT_WINDOW_DESTROY, on_destroy)
    return timer


def screen_area(win: wx.Window) -> wx.Rect:
    """Radna površina ekrana na kome je prozor (bez trake zadataka)."""
    idx = wx.Display.GetFromWindow(win)
    return wx.Display(idx if idx != wx.NOT_FOUND else 0).GetClientArea()


def fit_to_screen(win: wx.Window, width: int, height: int, margin: int = 40) -> bool:
    """Postavlja željenu veličinu (u logičkim pikselima, prati uvećanje ekrana), ali ne veću od ekrana.

    Vraća True ako je ekran manji od željene veličine.
    """
    area = screen_area(win)
    wanted = win.FromDIP(wx.Size(width, height))
    w = min(wanted.width, area.width - margin)
    h = min(wanted.height, area.height - margin)
    win.SetSize((w, h))
    return wanted.width > area.width - margin or wanted.height > area.height - margin


def small_screen(win: wx.Window) -> bool:
    """Nizak ekran (npr. laptop 1366x768 sa uvećanjem 125% i više): prozori sa mnogo sadržaja idu u zbijen raspored."""
    return screen_area(win).height < win.FromDIP(640)


def shrink_to_screen(win: wx.TopLevelWindow, ctrl: wx.Window, margin: int = 40) -> None:
    """Posle `SetSizerAndFit`: ako je prozor veći od ekrana, smanjuje `ctrl` (polje sa klizačem) da sve ostalo stane."""
    area, size = screen_area(win.GetParent() or win), win.GetSize()
    over_w, over_h = size.width - (area.width - margin), size.height - (area.height - margin)
    if over_w <= 0 and over_h <= 0:
        return
    now = ctrl.GetSize()
    ctrl.SetMinSize((max(now.width - max(over_w, 0), 100), max(now.height - max(over_h, 0), 60)))
    win.GetSizer().SetSizeHints(win)
    win.SetSize(win.GetBestSize())


def set_app_icon(frame: wx.TopLevelWindow) -> bool:
    """Ikona u naslovnoj traci i traci zadataka (Windows); na macOS-u ikonu daje .app paket."""
    from dnevnik.paths import icon_path

    path = icon_path()
    if not path.exists():
        return False
    bundle = wx.IconBundle(str(path), wx.BITMAP_TYPE_ICO)
    if bundle.IsEmpty():
        return False
    frame.SetIcons(bundle)
    return True

