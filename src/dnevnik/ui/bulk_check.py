"""Prozor „Proveri označene kod kurira“ (1.2.8): jedan klik pita kurira za sve označene pošiljke, a korisnik potvrdi
predloge odjednom."""

from __future__ import annotations

import threading
from datetime import date

import wx

from dnevnik.db.models import DeliveryStatus, PickupStatus
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.services import ValidationError
from dnevnik.services.bulk_check import Job, ask_all, proposal, skip_reason
from dnevnik.services.status_check import apply_check, check_items
from dnevnik.ui import status_check as scu
from dnevnik.ui.dialogs import show_errors
from dnevnik.ui.widgets import fit_to_screen

COLUMNS = [(tr("Primalac"), 170), (tr("Kurir"), 100), (tr("Broj pošiljke"), 140), (tr("U programu"), 190),
           (tr("Predlog"), 180), (tr("Kod kurira"), 310)]
COL_PROGRAM, COL_PROPOSAL, COL_COURIER = 3, 4, 5


def status_text(picked_up: bool, delivery: DeliveryStatus | str, day: date | None = None) -> str:
    return f"{PickupStatus.from_bool(picked_up).label}, {scu.delivery_text(delivery, day)}"


class BulkCheckDialog(wx.Dialog):
    """`start()` pita kurira u pomoćnoj niti; odgovori stižu u prozor jedan po jedan i mogu da se prekinu.

    `only_changes` (očitavanje svih statusa): na spisak dolaze samo pošiljke kod kojih se nešto promenilo, i po jedna za
    svaku različitu grešku; ostale se samo prebroje.
    """

    def __init__(self, parent, db: Database, shipment_ids: list[int], only_changes: bool = False):
        super().__init__(parent, title=tr("Očitavanje svih statusa") if only_changes
                         else tr("Provera označenih kod kurira"),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 1140, 560)
        self.db, self.only_changes = db, only_changes
        self.unchanged = 0
        self.skipped: dict[str, int] = {}  # razlog → broj pošiljaka (samo uz `only_changes`)
        self._shown_errors: set[tuple[str, str]] = set()
        self.changed_ids: list[int] = []
        self.proposals: dict[int, tuple[bool, DeliveryStatus]] = {}
        self.days: dict[int, tuple[date | None, date | None]] = {}  # red → (datum isporuke, dan preuzimanja) od kurira
        self.jobs: list[Job] = []
        self.done = self.errors = 0
        self.stop: threading.Event | None = None  # postoji dok provera traje

        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        self.list.EnableCheckBoxes(True)
        for i, (label, width) in enumerate(COLUMNS):
            self.list.InsertColumn(i, label, width=self.FromDIP(width))
        self.list.Bind(wx.EVT_LIST_ITEM_CHECKED, self._on_checked)
        self.list.Bind(wx.EVT_LIST_ITEM_UNCHECKED, lambda e: self._update())
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self._show_detail())
        self.detail = wx.StaticText(self, style=wx.ST_NO_AUTORESIZE)  # ceo tekst kurira (u redu može biti odsečen)
        self.detail.SetMinSize(wx.Size(-1, 2 * self.GetCharHeight() + self.FromDIP(4)))
        self.gauge = wx.Gauge(self)
        self.info = wx.StaticText(self)
        self.skipped_info = wx.StaticText(self, style=wx.ST_NO_AUTORESIZE | wx.ST_ELLIPSIZE_END)
        self.stop_button = wx.Button(self, label=tr("Prekini"))
        self.stop_button.Bind(wx.EVT_BUTTON, lambda e: self.interrupt())
        self.save_button = wx.Button(self, label=tr("Upiši štiklirane"))
        self.save_button.Bind(wx.EVT_BUTTON, lambda e: self.save())
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self._close())
        self.Bind(wx.EVT_CLOSE, lambda e: self._close())
        self.SetEscapeId(wx.ID_CLOSE)
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.Add(self.stop_button, 0)
        buttons.AddStretchSpacer()
        buttons.Add(self.save_button, 0, wx.RIGHT, 6)
        buttons.Add(close, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        intro = (tr("Program pita kurira za sve pošiljke koje su još u toku, a ovde prikazuje samo one kod kojih se status "
                    "promenio.\nŠtiklirane promene se upisuju tek na „Upiši štiklirane“.") if only_changes else
                 tr("Program pita kurira za svaku pošiljku sa spiska. Štiklirani predlozi se upisuju tek na „Upiši "
                    "štiklirane“."))
        sizer.Add(wx.StaticText(self, label=intro), 0, wx.ALL, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(self.detail, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(self.gauge, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(self.info, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(self.skipped_info, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)

        with db.session() as s:
            items = check_items(s, shipment_ids)
        self.items = []
        accesses: dict[tuple, object] = {}  # pristup je isti za sve pošiljke firme kod istog kurira
        for index, item in enumerate(items):
            key = (item.courier_name, item.company_id)
            if key not in accesses:
                accesses[key] = scu.courier_access(db, *key)
            reason = skip_reason(item, item.courier_name in scu.COURIER_APIS, accesses[key])
            if not only_changes:
                self._add_row(item)
                if reason:
                    self.list.SetItem(index, COL_COURIER, reason)
            elif reason:
                self.skipped[reason] = self.skipped.get(reason, 0) + 1
            if not reason:
                self.jobs.append(Job(index, item, accesses[key]))
        if self.skipped:
            self.skipped_info.SetLabel(tr("Bez provere: ") + "  ".join(f"{n} — {r}" for r, n in self.skipped.items()))
        self.skipped_info.Show(bool(self.skipped))
        self.Layout()
        self.gauge.SetRange(max(len(self.jobs), 1))
        self._update()
        self.CentreOnParent()

    def _add_row(self, item) -> int:
        row = len(self.items)
        self.items.append(item)
        self.list.InsertItem(row, item.recipient_name)
        for col, value in enumerate((item.courier_name, item.tracking_number or "",
                                     status_text(item.picked_up, item.delivery_status, item.delivered_date)), start=1):
            self.list.SetItem(row, col, value)
        return row

    # --- provera --------------------------------------------------------------------
    def start(self) -> None:
        if not self.jobs or self.stop is not None:
            return
        stop = self.stop = threading.Event()

        def emit(job: Job, result, error: str | None) -> None:
            if not stop.is_set():
                wx.CallAfter(self._answer, stop, job, result, error)

        def work() -> None:
            ask_all(self.jobs, lambda job: scu.courier_check(job.item.courier_name)(job.access,
                                                                                    job.item.tracking_number),
                    stop.is_set, emit)
            if not stop.is_set():
                wx.CallAfter(self._finished, stop)

        for job in self.jobs if not self.only_changes else ():
            self.list.SetItem(job.index, COL_COURIER, tr("Čeka se…"))
        self._update()
        threading.Thread(target=work, daemon=True).start()

    def _answer(self, stop: threading.Event, job: Job, result, error: str | None) -> None:
        if not self or stop.is_set():  # prozor je zatvoren ili je provera prekinuta: zakasneli odgovor se odbacuje
            return
        self.done += 1
        new = proposal(job.item, result) if error is None else None
        row = job.index
        if self.only_changes:
            known = (job.item.courier_name, error or "")
            if error is None and not new or error is not None and known in self._shown_errors:
                self.errors += error is not None
                self.unchanged += error is None
                self._update()
                return
            if error is not None:
                self._shown_errors.add(known)
            row = self._add_row(job.item)
        if error is not None:
            self.errors += 1
            self.list.SetItem(row, COL_COURIER, " ".join(error.split()))
        else:
            last = result.last
            when = f"{last.time:%d.%m.%Y. %H:%M} " if last and last.time else ""
            self.list.SetItem(row, COL_COURIER, when + last.description if last else
                              tr("Kurir još nema nijedan status za ovu pošiljku."))
            if new:
                self.proposals[row] = new
                self.days[row] = (result.delivered_day, result.picked_up_day)
                self.list.SetItem(row, COL_PROPOSAL, status_text(*new, result.delivered_day))
                self.list.CheckItem(row, True)
            elif last:
                self.list.SetItem(row, COL_PROPOSAL, tr("Slaže se"))
        self._update()

    def _finished(self, stop: threading.Event) -> None:
        if self and self.stop is stop:
            self.stop = None
            self._update()

    def interrupt(self) -> None:
        """„Prekini“: pristigli predlozi ostaju, ostale pošiljke se ne pitaju."""
        if self.stop is None:
            return
        self.stop.set()
        self.stop = None
        for job in self.jobs if not self.only_changes else ():
            if self.list.GetItemText(job.index, COL_COURIER) == tr("Čeka se…"):
                self.list.SetItem(job.index, COL_COURIER, tr("Nije provereno (prekinuto)."))
        self._update()

    # --- predlozi -------------------------------------------------------------------
    def _on_checked(self, event: wx.ListEvent) -> None:
        if event.GetIndex() not in self.proposals:  # nema šta da se upiše
            self.list.CheckItem(event.GetIndex(), False)
        self._update()

    def checked_rows(self) -> list[int]:
        return [row for row in sorted(self.proposals) if self.list.IsItemChecked(row)]

    def _show_detail(self) -> None:
        row = self.list.GetFirstSelected()
        self.detail.SetLabel("" if row < 0 else
                             f"{self.items[row].recipient_name}: {self.list.GetItemText(row, COL_COURIER)}")
        self.detail.Wrap(max(self.list.GetSize().width, 200))

    def _update(self) -> None:
        self._show_detail()
        running = self.stop is not None
        self.gauge.SetValue(min(self.done, self.gauge.GetRange()))
        self.stop_button.Enable(running)
        self.save_button.Enable(not running and bool(self.checked_rows()))
        if not self.jobs:
            text = tr("Nema nijedne pošiljke za koju program može da pita kurira.")
        elif self.only_changes:
            text = tr("Provereno: {0} od {1} | promenjeno: {2} | bez promene: {3} | grešaka: {4} | upisano: {5}", self.done,
                      len(self.jobs), len(self.proposals) + len(self.changed_ids), self.unchanged, self.errors,
                      len(self.changed_ids))
        else:
            text = tr("Provereno: {0} od {1} | predloga: {2} | grešaka: {3} | upisano: {4}", self.done, len(self.jobs),
                      len(self.proposals), self.errors, len(self.changed_ids))
        self.info.SetLabel(text)

    def save(self) -> int:
        """Upisuje štiklirane predloge (istorija: „Provera statusa kod kurira“); vraća broj pošiljaka."""
        if self.stop is not None:
            return 0
        count, problems = 0, []
        with self.db.session() as s:
            for row in self.checked_rows():
                item, (picked, delivery) = self.items[row], self.proposals[row]
                try:
                    changed = apply_check(s, item.id, picked, delivery, *self.days[row])
                except ValidationError as err:  # npr. datum slanja u programu je posle isporuke; ostale se upisuju
                    problems += err.errors
                    continue
                if changed:
                    self.changed_ids.append(item.id)
                    count += 1
                item = self.items[row] = check_items(s, [item.id])[0]
                del self.proposals[row]
                self.list.CheckItem(row, False)
                self.list.SetItem(row, COL_PROGRAM, status_text(picked, delivery, item.delivered_date))
                self.list.SetItem(row, COL_PROPOSAL, tr("Upisano"))
        self._update()
        if problems:
            show_errors(self, problems)
        return count

    def _close(self) -> None:
        self.interrupt()
        if self.IsModal():
            self.EndModal(wx.ID_CLOSE)
        else:
            self.Hide()
