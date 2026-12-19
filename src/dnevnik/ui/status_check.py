"""FAZA 3a/3b: „Otvori stranicu za praćenje“ i prozor „Provera statusa kod kurira“.

Program samo otvara zvaničnu stranicu kurira i kopira broj pošiljke u clipboard; stranicu ne čita.
Status koji korisnik vidi na stranici upisuje sam, pošiljku po pošiljku.
"""

from __future__ import annotations

import wx

from dnevnik.dates import format_date
from dnevnik.db.models import DeliveryStatus, PickupStatus
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.services.status_check import CheckItem, apply_check, check_items
from dnevnik.ui.widgets import fit_to_screen

# Zamenjivo u testovima (da se pregledač ne otvara, odnosno da se simulira zauzet clipboard).
launch_browser = wx.LaunchDefaultBrowser
CLIPBOARD_TRIES = 5
CLIPBOARD_WAIT_MS = 60


def _clipboard() -> wx.Clipboard:
    return wx.TheClipboard


def copy_to_clipboard(text: str) -> bool:
    """Kopira tekst; vraća False ako clipboard ostane zauzet.

    Na Windows-u clipboard može kratko da drži drugi program (npr. deljenje clipboard-a virtuelne mašine ili
    menadžer clipboard-a), pa se pokušava nekoliko puta. wx poruke o grešci se ne prikazuju (LogNull): umesto
    prozora sa greškom korisnik dobija obaveštenje da broj kopira ručno (v0.3.0 je prikazivao grešku).
    """
    clip = _clipboard()
    with wx.LogNull():
        for attempt in range(CLIPBOARD_TRIES):
            if attempt:
                wx.MilliSleep(CLIPBOARD_WAIT_MS)
            if not clip.Open():
                continue
            try:
                if clip.SetData(wx.TextDataObject(text)):
                    clip.Flush()  # tekst ostaje u clipboard-u i posle zatvaranja programa
                    return True
            finally:
                clip.Close()
    return False


def copied_text(number: str, ok: bool, prefix: str = "") -> str:
    """Poruka posle kopiranja; `prefix` = početak broja koji se bira na stranici (City Express)."""
    choose = tr("na stranici kurira izaberite {0}, pa ", prefix) if prefix else ""
    if ok:
        return (tr("Broj {0} je kopiran — {1}nalepite ga", number, choose) + ("" if prefix else tr(" na stranici kurira"))
                + tr(" (Ctrl+V)."))
    return tr("Clipboard je zauzet, broj nije kopiran — {0}prepišite ga ručno: {1}", choose, number)


def open_tracking_page(parent: wx.Window, item: CheckItem) -> tuple[bool, bool]:
    """Kopira broj pošiljke i otvara zvaničnu stranicu kurira; vraća (otvorena, kopiran broj)."""
    problem = item.page_problem()
    if problem:
        wx.MessageBox(problem, tr("Stranica za praćenje"), wx.OK | wx.ICON_INFORMATION, parent)
        return False, False
    copied = copy_to_clipboard(item.page_number)
    if not launch_browser(item.tracking_url):
        wx.MessageBox(tr("Pregledač nije mogao da se otvori.\nAdresa: {0}\n", item.tracking_url)
                      + copied_text(item.page_number, copied, item.page_prefix), tr("Stranica za praćenje"),
                      wx.OK | wx.ICON_WARNING, parent)
        return False, copied
    return True, copied


def summary_text(changed: int, total: int) -> str:
    """Poruka u donjoj traci glavnog prozora posle provere statusa."""
    if not changed:
        return tr("Provera statusa: bez promena ({0} proverenih).", total) if total else tr("Provera statusa: nema pošiljaka.")
    return tr("Provera statusa: promenjeno {0} od {1} pošiljaka.", changed, total)


SAVE_NEXT, SAVE_CLOSE = tr("Upiši i sledeća"), tr("Upiši i zatvori")
SKIP_NEXT, SKIP_CLOSE = tr("Sledeća bez izmene"), tr("Zatvori bez izmene")

COLUMNS = [(tr("Datum slanja"), 95), (tr("Primalac"), 190), (tr("Kurir"), 110), (tr("Broj pošiljke"), 150),
           (tr("Preuzimanje"), 110), (tr("Isporuka"), 150)]


class StatusCheckDialog(wx.Dialog):
    """Provera označenih pošiljaka jedna po jedna: stranica kurira → upis statusa → sledeća."""

    def __init__(self, parent, db: Database, shipment_ids: list[int]):
        super().__init__(parent, title=tr("Provera statusa kod kurira"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 900, 600)
        self.db = db
        with db.session() as s:
            self.items = check_items(s, shipment_ids)
        self.changed_ids: list[int] = []
        self.index = -1

        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        for i, (label, width) in enumerate(COLUMNS):
            self.list.InsertColumn(i, label, width=self.FromDIP(width))
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, self._on_list_select)

        box = wx.StaticBoxSizer(wx.VERTICAL, self, tr("Izabrana pošiljka"))
        sb = box.GetStaticBox()
        self.title = wx.StaticText(sb)
        self.title.SetFont(self.title.GetFont().Bold())
        self.hint = wx.StaticText(sb)
        self.open_button = wx.Button(sb, label=tr("Otvori stranicu za praćenje"))
        self.open_button.Bind(wx.EVT_BUTTON, lambda e: self.open_page())
        # Zahtev vlasnika (4d): broj se kopira i bez ponovnog otvaranja stranice (više pošiljaka istog kurira).
        self.copy_button = wx.Button(sb, label=tr("Kopiraj broj"))
        self.copy_button.Bind(wx.EVT_BUTTON, lambda e: self.copy_number())
        self.picked_up = wx.CheckBox(sb, label=PickupStatus.PICKED_UP.label)
        self.delivery = wx.RadioBox(sb, label=tr("Isporuka"), choices=[s.label for s in DeliveryStatus],
                                    majorDimension=2, style=wx.RA_SPECIFY_COLS)
        self.save_button = wx.Button(sb, label=SAVE_NEXT)
        self.save_button.SetDefault()
        self.save_button.Bind(wx.EVT_BUTTON, lambda e: self.save_current())
        self.skip_button = wx.Button(sb, label=SKIP_NEXT)
        self.skip_button.Bind(wx.EVT_BUTTON, lambda e: self.skip())
        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(self.title, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        top.Add(self.copy_button, 0, wx.RIGHT, 6)
        top.Add(self.open_button, 0)
        status_row = wx.BoxSizer(wx.HORIZONTAL)
        status_row.Add(self.picked_up, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 16)
        status_row.Add(self.delivery, 0)
        actions = wx.BoxSizer(wx.HORIZONTAL)
        actions.Add(self.save_button, 0, wx.RIGHT, 6)
        actions.Add(self.skip_button, 0)
        box.Add(top, 0, wx.EXPAND | wx.ALL, 8)
        box.Add(self.hint, 0, wx.LEFT | wx.RIGHT, 8)
        box.Add(status_row, 0, wx.EXPAND | wx.ALL, 8)
        box.Add(actions, 0, wx.ALIGN_RIGHT | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.info = wx.StaticText(self)
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.Add(self.info, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        bottom.Add(close, 0)

        intro = wx.StaticText(self, label=(
            tr("Program otvara zvaničnu stranicu kurira i kopira broj pošiljke — na stranici ga nalepite (Ctrl+V).\n"
            "Za sledeću pošiljku stranica ne mora ponovo da se otvara: „Kopiraj broj“ (broj se kopira i pri izboru).\n"
            "Status koji vidite na stranici označite ovde i kliknite „Upiši i sledeća“. Promena se upisuje u istoriju.")))
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(intro, 0, wx.ALL, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(box, 0, wx.EXPAND | wx.ALL, 12)
        sizer.Add(bottom, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizer(sizer)

        for idx, item in enumerate(self.items):
            self.list.InsertItem(idx, format_date(item.sent_date))
            self._fill_row(idx)
        if self.items:
            self.select(0)
        else:
            self._enable(False)
            self.title.SetLabel(tr("Nema pošiljaka za proveru."))
        self._update_info()
        self.CentreOnParent()

    # --- prikaz -------------------------------------------------------------------
    def _fill_row(self, idx: int) -> None:
        item = self.items[idx]
        for col, value in enumerate([item.recipient_name, item.courier_name, item.tracking_number or "",
                                     PickupStatus.from_bool(item.picked_up).label,
                                     DeliveryStatus(item.delivery_status).label], start=1):
            self.list.SetItem(idx, col, value)

    def _enable(self, on: bool) -> None:
        for ctrl in (self.open_button, self.copy_button, self.picked_up, self.delivery, self.save_button,
                     self.skip_button):
            ctrl.Enable(on)

    def _update_info(self) -> None:
        self.info.SetLabel(tr("Pošiljaka: {0} | promenjeno: {1}", len(self.items), len(set(self.changed_ids))))

    def _on_list_select(self, event: wx.ListEvent) -> None:
        # select() i sam označava red u spisku, što šalje ovaj događaj; tada se ništa ne ponavlja
        # (inače bi se broj kopirao dvaput zaredom — na Windows-u drugi put clipboard može biti zauzet).
        if event.GetIndex() != self.index:
            self.select(event.GetIndex())

    @property
    def current(self) -> CheckItem | None:
        return self.items[self.index] if 0 <= self.index < len(self.items) else None

    def select(self, idx: int) -> None:
        """Prikazuje pošiljku i kopira njen broj (stranica kurira je verovatno već otvorena — samo Ctrl+V)."""
        if not 0 <= idx < len(self.items):
            return
        self.index = idx
        item = self.items[idx]
        if self.list.GetFirstSelected() != idx:
            self.list.Select(idx)
            self.list.EnsureVisible(idx)
        self._enable(True)
        self.title.SetLabel(f"{idx + 1}/{len(self.items)}: {item.recipient_name} — {item.courier_name} — "
                            f"{item.tracking_number or tr('bez broja')}")
        problem = item.page_problem()
        self.open_button.Enable(problem is None)
        self.copy_button.Enable(bool(item.tracking_number))
        if problem:
            self.hint.SetLabel(problem)
        else:
            copied = copy_to_clipboard(item.page_number)
            self.hint.SetLabel(copied_text(item.page_number, copied, item.page_prefix))
        # Poslednja na spisku: posle upisa (ili preskakanja) prozor se zatvara (zahtev vlasnika, 1.1.6).
        last = idx == len(self.items) - 1
        self.save_button.SetLabel(SAVE_CLOSE if last else SAVE_NEXT)
        self.skip_button.SetLabel(SKIP_CLOSE if last else SKIP_NEXT)
        self.picked_up.SetValue(item.picked_up)
        self.delivery.SetSelection(list(DeliveryStatus).index(DeliveryStatus(item.delivery_status)))
        self.Layout()

    # --- radnje -------------------------------------------------------------------
    def open_page(self) -> bool:
        if self.current is None:
            return False
        opened, copied = open_tracking_page(self, self.current)
        if opened:
            self.hint.SetLabel(copied_text(self.current.page_number, copied, self.current.page_prefix))
        return opened

    def copy_number(self) -> bool:
        """Kopira broj izabrane pošiljke (stranica kurira je već otvorena — samo Ctrl+V)."""
        item = self.current
        if item is None or not item.tracking_number:
            return False
        copied = copy_to_clipboard(item.page_number)
        self.hint.SetLabel(copied_text(item.page_number, copied, item.page_prefix))
        self.Layout()
        return copied

    def next(self) -> None:
        """Sledeća pošiljka; posle poslednje se prozor zatvara."""
        if self.index + 1 < len(self.items):
            self.select(self.index + 1)
        else:
            self.finish()

    def finish(self) -> None:
        if self.IsModal():
            self.EndModal(wx.ID_OK)
        else:  # prozor nije otvoren modalno (testovi)
            self.SetReturnCode(wx.ID_OK)
            self.Hide()

    def skip(self) -> None:
        self.next()

    def save_current(self) -> int:
        item = self.current
        if item is None:
            return 0
        picked_up = self.picked_up.GetValue()
        delivery = list(DeliveryStatus)[self.delivery.GetSelection()]
        with self.db.session() as s:
            count = apply_check(s, item.id, picked_up, delivery)
        if count:
            item.picked_up, item.delivery_status = picked_up, delivery.value
            self.changed_ids.append(item.id)
            self._fill_row(self.index)
            self._update_info()
        self.next()
        return count
