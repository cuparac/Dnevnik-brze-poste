"""Donja traka glavnog prozora (1.2.12, zahtev vlasnika): koji podaci se vide i kojim redom.

Izbor je u Podešavanjima (kartica „Donja traka“), u meniju Prikaz → Donja traka i na desni klik na traku.
"""

from __future__ import annotations

import wx

from dnevnik.i18n import tr

STATUS_SETTING, STATUS_ORDER_SETTING = "donja_traka_skriveno", "donja_traka_redosled"
STATUS_LOCK = "donja_traka_zakljucana"  # redosled se ne menja (ni povlačenjem ni u Podešavanjima)
STATUS_ALL = "sve"  # cela traka isključena
STATUS_PARTS = [("broj", tr("Broj pošiljaka")), ("iznosi", tr("Poštarina i otkup")), ("tezina", tr("Ukupna težina")),
                ("kasni", tr("Šta kasni")), ("redosled", tr("Redosled tabele"))]
STATUS_KEYS = tuple(key for key, _label in STATUS_PARTS)
LABELS = dict(STATUS_PARTS)


def parse_order(text: str | None) -> tuple[str, ...]:
    """Sačuvan redosled; nepoznato se preskače, a podatak kojeg nema (npr. iz novije verzije) ide na kraj."""
    saved = [key for key in dict.fromkeys((text or "").split("|")) if key in LABELS]
    return tuple(saved + [key for key in STATUS_KEYS if key not in saved])


class StatusPartsEditor:
    """Kvačice i dugmad Gore / Dole za karticu u Podešavanjima; kontrole su u `parent`, raspored u `sizer`."""

    def __init__(self, parent: wx.Window):
        self.order: tuple[str, ...] = STATUS_KEYS
        self.enabled = wx.CheckBox(parent, label=tr("Prikaži donju traku"))
        self.enabled.Bind(wx.EVT_CHECKBOX, lambda e: self._update())
        self.list = wx.CheckListBox(parent, choices=[label for _key, label in STATUS_PARTS])
        self.list.SetMinSize(parent.FromDIP(wx.Size(260, 130)))
        self.list.Bind(wx.EVT_LISTBOX, lambda e: self._update())
        self.up = wx.Button(parent, label=tr("Pomeri gore"))
        self.up.Bind(wx.EVT_BUTTON, lambda e: self.move(-1))
        self.down = wx.Button(parent, label=tr("Pomeri dole"))
        self.down.Bind(wx.EVT_BUTTON, lambda e: self.move(1))
        self.locked = wx.CheckBox(parent, label=tr("Zaključaj redosled"))
        self.locked.Bind(wx.EVT_CHECKBOX, lambda e: self._update())
        side = wx.BoxSizer(wx.VERTICAL)
        side.Add(self.up, 0, wx.EXPAND | wx.BOTTOM, 6)
        side.Add(self.down, 0, wx.EXPAND)
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.list, 1, wx.EXPAND | wx.RIGHT, 8)
        row.Add(side, 0)
        self.sizer = wx.BoxSizer(wx.VERTICAL)
        self.sizer.Add(self.enabled, 0, wx.BOTTOM, 8)
        self.sizer.Add(wx.StaticText(parent, label=tr("Štiklirano se vidi u traci, prvi sa spiska je skroz levo:")),
                       0, wx.BOTTOM, 6)
        self.sizer.Add(row, 0, wx.EXPAND)
        self.sizer.Add(self.locked, 0, wx.TOP, 8)
        self.sizer.Add(wx.StaticText(parent, label=tr("Redosled se menja i povlačenjem mišem u samoj traci, dok nije zaključan.")),
                       0, wx.TOP, 6)

    def show(self, order: tuple[str, ...], hidden: frozenset[str], locked: bool) -> None:
        self.enabled.SetValue(STATUS_ALL not in hidden)
        self.locked.SetValue(locked)
        self._fill(order, hidden, 0)

    def hidden(self) -> frozenset[str]:
        off = {key for i, key in enumerate(self.order) if not self.list.IsChecked(i)}
        return frozenset(off if self.enabled.GetValue() else off | {STATUS_ALL})

    def move(self, step: int) -> None:
        index = self.list.GetSelection()
        target = index + step
        if index == wx.NOT_FOUND or not 0 <= target < len(self.order):
            return
        order = list(self.order)
        hidden = self.hidden()
        order[index], order[target] = order[target], order[index]
        self._fill(tuple(order), hidden, target)

    def _fill(self, order: tuple[str, ...], hidden: frozenset[str], selected: int) -> None:
        self.order = order
        for i, key in enumerate(order):
            self.list.SetString(i, LABELS[key])
            self.list.Check(i, key not in hidden)
        self.list.SetSelection(selected)
        self._update()

    def _update(self) -> None:
        on, index = self.enabled.GetValue(), self.list.GetSelection()
        self.list.Enable(on)
        self.locked.Enable(on)
        movable = on and not self.locked.GetValue()
        self.up.Enable(movable and index > 0)
        self.down.Enable(movable and 0 <= index < len(self.order) - 1)


class StatusDrag:
    """Premeštanje podataka povlačenjem u samoj traci. Podatak se pomera čim miš pređe sredinu susednog, a pamti se
    kada se dugme pusti; `frame` je glavni prozor. Zaključan redosled se ne pomera."""

    def __init__(self, frame):
        self.frame, self.bar = frame, frame.status
        self.key: str | None = None
        self.start: tuple[str, ...] = ()
        self.bar.Bind(wx.EVT_LEFT_DOWN, self._on_down)
        self.bar.Bind(wx.EVT_MOTION, self._on_motion)
        self.bar.Bind(wx.EVT_LEFT_UP, self._on_up)
        self.bar.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda e: self.cancel())

    def _visible(self) -> list[tuple[str, wx.Rect]]:
        return [(key, self.bar.GetFieldRect(i)) for i, key in enumerate(self.frame.status_order)
                if self.bar.GetStatusText(i)]

    def begin(self, x: int) -> bool:
        if self.frame.status_locked:
            return False
        self.key = next((key for key, rect in self._visible() if rect.x <= x < rect.x + rect.width), None)
        self.start = self.frame.status_order
        return self.key is not None

    def drag(self, x: int) -> None:
        while self.key is not None:
            shown = self._visible()
            keys = [key for key, _rect in shown]
            if self.key not in keys:
                return
            at = keys.index(self.key)
            middle = lambda i: shown[i][1].x + shown[i][1].width / 2  # noqa: E731
            if at + 1 < len(keys) and x > middle(at + 1):
                neighbour, after = keys[at + 1], 1
            elif at > 0 and x < middle(at - 1):
                neighbour, after = keys[at - 1], 0
            else:
                return
            order = [key for key in self.frame.status_order if key != self.key]
            order.insert(order.index(neighbour) + after, self.key)
            self.frame.preview_status_order(tuple(order))

    def drop(self) -> None:
        moved, self.key = self.key is not None and self.frame.status_order != self.start, None
        if moved:
            self.frame.set_status_layout(self.frame.status_order, self.frame.hidden_status)

    def cancel(self) -> None:
        """Povlačenje je prekinuto (npr. iskočio je drugi prozor): vraća se redosled od pre njega."""
        if self.key is not None:
            self.key = None
            self.frame.preview_status_order(self.start)

    def _on_down(self, event: wx.MouseEvent) -> None:
        event.Skip()
        if self.begin(event.GetX()) and not self.bar.HasCapture():
            self.bar.CaptureMouse()

    def _on_motion(self, event: wx.MouseEvent) -> None:
        event.Skip()
        if self.key is not None:
            self.drag(event.GetX())

    def _on_up(self, event: wx.MouseEvent) -> None:
        event.Skip()
        if self.bar.HasCapture():
            self.bar.ReleaseMouse()
        self.drop()
