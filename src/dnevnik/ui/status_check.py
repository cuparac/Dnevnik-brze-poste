"""FAZA 3a/3b: „Otvori stranicu za praćenje“ i prozor „Provera statusa kod kurira“.

Program samo otvara zvaničnu stranicu kurira i kopira broj pošiljke u clipboard; stranicu ne čita.
Status koji korisnik vidi na stranici upisuje sam, pošiljku po pošiljku.

Od 1.2.5 za City Express i od 1.2.7 za Post Express: ako je u Podešavanjima upisan pristup, dugme „Proveri kod …“
pita zvanični API za tu pošiljku i označi predlog statusa; upisuje se tek na „Upiši“ (vidi `services/cityexpress_api`
i `services/postexpress_api`).
"""

from __future__ import annotations

import threading

import wx

from dnevnik.dates import DateError, format_date
from dnevnik.db.models import DeliveryStatus, PickupStatus
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.services import ValidationError, cityexpress_api, postexpress_api
from dnevnik.services.courier_api import CourierApiError
from dnevnik.services.status_check import CheckItem, apply_check, check_items
from dnevnik.ui import dialogs
from dnevnik.ui.widgets import DateField, date_row, fit_to_screen, small_screen

# Zamenjivo u testovima (da se pregledač ne otvara, odnosno da se simulira zauzet clipboard).
launch_browser = wx.LaunchDefaultBrowser
api_check = cityexpress_api.check
post_express_check = postexpress_api.check
# Kuriri koje program ume da pita (ime kurira → modul sa `access` i `check`).
COURIER_APIS = {m.COURIER_NAME: m for m in (cityexpress_api, postexpress_api)}
Result = cityexpress_api.Result | postexpress_api.Result
WAIT_BEFORE_DIALOG_S = 0.3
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


class WaitDialog(wx.Dialog):
    """Mali prozor dok kurir ne odgovori; čekanje može da se prekine.

    Modalan je, pa ima svoju petlju događaja. Ručno „puštanje“ događaja (wx.Yield) dok se čeka nit na Windows-u nije
    bilo pouzdano: u testu na GitHub-u tajmer nije okinuo ni posle 10 s."""

    def __init__(self, parent):
        super().__init__(parent, title=tr("Provera statusa kod kurira"), style=wx.CAPTION)
        self.gauge = wx.Gauge(self, size=self.FromDIP(wx.Size(320, 14)))
        stop = wx.Button(self, wx.ID_CANCEL, tr("Prekini"))
        stop.Bind(wx.EVT_BUTTON, lambda e: self.finish(wx.ID_CANCEL))
        self.Bind(wx.EVT_CLOSE, lambda e: self.finish(wx.ID_CANCEL))
        self.timer = wx.Timer(self)  # samo pomera traku
        self.Bind(wx.EVT_TIMER, lambda e: self.gauge.Pulse(), self.timer)
        self.timer.Start(100)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label=tr("Čeka se odgovor kurira…")), 0, wx.ALL, 12)
        sizer.Add(self.gauge, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(stop, 0, wx.ALIGN_RIGHT | wx.ALL, 12)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    def finish(self, code: int) -> None:
        if self.IsModal():
            self.timer.Stop()
            self.EndModal(code)


def courier_check(courier: str):
    return post_express_check if courier == postexpress_api.COURIER_NAME else api_check


def ask_courier(parent: wx.Window, access, number: str, courier: str = cityexpress_api.COURIER_NAME) -> Result:
    """Pita kurira u pomoćnoj niti da se program ne zamrzne (1.2.6). Ako odgovor ne stigne odmah, prikazuje se
    `WaitDialog`; posle „Prekini“ se zakasneli odgovor odbacuje."""
    box: dict = {}
    check = courier_check(courier)
    lock = threading.Lock()

    def answered() -> None:  # u glavnoj niti
        if box.get("dialog"):
            box["dialog"].finish(wx.ID_OK)

    def work() -> None:
        try:
            box["result"] = check(access, number)
        except BaseException as err:  # noqa: BLE001 - prenosi se u glavnu nit
            box["error"] = err
        with lock:
            box["done"] = True
            if box.get("dialog"):  # posle „Prekini“ ga više nema, pa se zakasneli odgovor odbacuje
                wx.CallAfter(answered)

    thread = threading.Thread(target=work, daemon=True)
    with wx.BusyCursor():
        thread.start()
        thread.join(WAIT_BEFORE_DIALOG_S)
    if thread.is_alive():
        dlg = WaitDialog(parent if parent.IsShown() else parent.GetParent())
        with lock:
            box["dialog"] = None if box.get("done") else dlg
        try:
            stopped = box["dialog"] is not None and dlg.ShowModal() == wx.ID_CANCEL
        finally:
            with lock:
                box["dialog"] = None
            dlg.Destroy()
        if stopped:
            raise CourierApiError(tr("Provera je prekinuta."))
    if "error" in box:
        raise box["error"]
    return box["result"]


def summary_text(changed: int, total: int) -> str:
    """Poruka u donjoj traci glavnog prozora posle provere statusa."""
    if not changed:
        return tr("Provera statusa: bez promena ({0} proverenih).", total) if total else tr("Provera statusa: nema pošiljaka.")
    return tr("Provera statusa: promenjeno {0} od {1} pošiljaka.", changed, total)


SAVE_NEXT, SAVE_CLOSE = tr("Upiši i sledeća"), tr("Upiši i zatvori")
SKIP_NEXT, SKIP_CLOSE = tr("Sledeća bez izmene"), tr("Zatvori bez izmene")

COLUMNS = [(tr("Datum slanja"), 95), (tr("Primalac"), 190), (tr("Kurir"), 110), (tr("Broj pošiljke"), 150),
           (tr("Preuzimanje"), 110), (tr("Isporuka"), 180)]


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
        self.result: Result | None = None  # odgovor kurira za izabranu pošiljku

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
        self.api_button = wx.Button(sb, label=tr("Proveri kod City Express-a"))
        self.api_button.Bind(wx.EVT_BUTTON, lambda e: self.check_api())
        self.picked_up = wx.CheckBox(sb, label=PickupStatus.PICKED_UP.label)
        self.delivery = wx.RadioBox(sb, label=tr("Isporuka"), choices=[s.label for s in DeliveryStatus],
                                    majorDimension=2, style=wx.RA_SPECIFY_COLS)
        # Datum isporuke (1.2.10, zahtev vlasnika): od kurira ako program ume da ga pita, inače ga bira korisnik.
        self.delivered = DateField(sb, allow_empty=True, size=self.FromDIP(wx.Size(100, -1)))
        self.delivered.SetHint(tr("danas"))
        self.delivered.SetToolTip(tr("Prazno = današnji datum"))
        self.delivery.Bind(wx.EVT_RADIOBOX, lambda e: self._update_delivered())
        self.save_button = wx.Button(sb, label=SAVE_NEXT)
        self.save_button.SetDefault()
        self.save_button.Bind(wx.EVT_BUTTON, lambda e: self.save_current())
        self.skip_button = wx.Button(sb, label=SKIP_NEXT)
        self.skip_button.Bind(wx.EVT_BUTTON, lambda e: self.skip())
        # Dugmad su u svom redu, da naslov (primalac, kurir, broj) uvek stane ceo.
        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(self.open_button, 0, wx.RIGHT, 6)
        top.Add(self.copy_button, 0, wx.RIGHT, 6)
        top.Add(self.api_button, 0)
        status_row = wx.BoxSizer(wx.HORIZONTAL)
        status_row.Add(self.picked_up, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 16)
        status_row.Add(self.delivery, 0, wx.RIGHT, 16)
        delivered_column = wx.BoxSizer(wx.VERTICAL)
        delivered_column.Add(wx.StaticText(sb, label=tr("Datum isporuke")), 0, wx.BOTTOM, 4)
        delivered_column.Add(date_row(sb, self.delivered, compact=True), 0)
        status_row.Add(delivered_column, 0, wx.ALIGN_CENTER_VERTICAL)
        actions = wx.BoxSizer(wx.HORIZONTAL)
        actions.Add(self.save_button, 0, wx.RIGHT, 6)
        actions.Add(self.skip_button, 0)
        box.Add(self.title, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)
        box.Add(top, 0, wx.ALL, 8)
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
        if small_screen(self):  # na niskom ekranu objašnjenje je u oblačiću, da za spisak ostane mesta
            self.list.SetToolTip(intro.GetLabel())
            sizer.Hide(intro)
            sizer.Prepend((0, 12))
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
                                     delivery_text(item.delivery_status, item.delivered_date)], start=1):
            self.list.SetItem(idx, col, value)

    def _enable(self, on: bool) -> None:
        for ctrl in (self.open_button, self.copy_button, self.api_button, self.picked_up, self.delivery, self.save_button,
                     self.skip_button):
            ctrl.Enable(on)
        self._update_delivered()

    def _chosen_delivery(self) -> DeliveryStatus:
        return list(DeliveryStatus)[self.delivery.GetSelection()]

    def _update_delivered(self) -> None:
        on = self.delivery.IsEnabled() and self._chosen_delivery() == DeliveryStatus.DELIVERED
        for ctrl in (self.delivered, self.delivered.calendar_button):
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
        self.api_button.Show(item.courier_name in COURIER_APIS)
        self.api_button.SetLabel(tr("Proveri kod Post Express-a") if item.courier_name == postexpress_api.COURIER_NAME
                                 else tr("Proveri kod City Express-a"))
        self.api_button.Enable(bool(item.tracking_number))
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
        self.delivered.set_date(item.delivered_date)
        self.result = None
        self._update_delivered()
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

    def check_api(self) -> Result | None:
        """Pita kurira (samo na klik) i označi predlog statusa; upis ostaje na korisniku („Upiši“)."""
        item = self.current
        if item is None or item.courier_name not in COURIER_APIS:
            return None
        access = courier_access(self.db, item.courier_name, item.company_id)
        if access is None:
            wx.MessageBox(missing_access_text(item.courier_name) + "\n" +
                          tr("Do tada status možete proveriti na njihovoj stranici („Otvori stranicu za praćenje“)."),
                          tr("Provera statusa kod kurira"), wx.OK | wx.ICON_INFORMATION, self)
            return None
        try:
            result = ask_courier(self, access, item.tracking_number or "", item.courier_name)
        except CourierApiError as err:
            self.hint.SetLabel(str(err))
            self.Layout()
            return None
        self.picked_up.SetValue(item.picked_up or result.picked_up)
        self.delivery.SetSelection(list(DeliveryStatus).index(result.delivery))
        self.delivered.set_date(result.delivered_day or item.delivered_date)
        self.result = result
        self._update_delivered()
        self.hint.SetLabel(result.summary() + "\n" + tr("Predlog statusa je označen ispod — proverite ga i kliknite "
                                                       "„{0}“.", self.save_button.GetLabel()))
        self.Layout()
        return result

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
        delivery = self._chosen_delivery()
        try:
            day = self.delivered.get_date() if delivery == DeliveryStatus.DELIVERED else None
            with self.db.session() as s:
                count = apply_check(s, item.id, picked_up, delivery, day, self.result and self.result.picked_up_day)
                saved = check_items(s, [item.id])[0]
        except DateError as err:
            dialogs.show_errors(self, [f"{tr('Datum isporuke')}: {err}"])
            self.delivered.SetFocus()
            return 0
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return 0
        if count:
            self.items[self.index] = saved
            self.changed_ids.append(item.id)
            self._fill_row(self.index)
            self._update_info()
        self.next()
        return count


def delivery_text(status: DeliveryStatus | str, day=None) -> str:
    """„Isporučena (18.12.2026.)“; bez datuma samo status."""
    label = DeliveryStatus(status).label
    return f"{label} ({format_date(day)})" if day and DeliveryStatus(status) == DeliveryStatus.DELIVERED else label


def courier_access(db: Database, courier_name: str, company_id: int | None = None):
    """Pristup kuriru iz Podešavanja (ključ, odnosno korisničko ime i lozinka): te firme, inače zajednički; None ako
    nije upisan."""
    api = COURIER_APIS.get(courier_name)
    if api is None:
        return None
    with db.session() as s:
        return api.access(s, company_id)


def missing_access_text(courier_name: str) -> str:
    if courier_name == postexpress_api.COURIER_NAME:
        return tr("Za statuse kod Post Express-a upišite korisničko ime i lozinku koje ste dobili od Pošte Srbije: "
                  "Datoteka → Podešavanja → API.")
    return tr("Za statuse kod City Express-a upišite API ključ koji ste dobili od njih: "
              "Datoteka → Podešavanja → API.")


def can_ask_courier(db: Database, shipment_id: int) -> bool:
    """Da li program može da pita kurira za tu pošiljku (City Express ili Post Express, uz pristup njene firme)."""
    with db.session() as s:
        items = check_items(s, [shipment_id])
    return bool(items) and courier_access(db, items[0].courier_name, items[0].company_id) is not None


class CourierStatusDialog(wx.Dialog):
    """Svi statusi jedne pošiljke kod kurira (1.2.5, zahtev vlasnika): dvoklik na broj pošiljke ili desni klik →
    „Statusi kod kurira…“. Kurir se pita pri otvaranju prozora (na zahtev korisnika) i dugmetom „Osveži“;
    predlog statusa se upisuje tek na „Upiši predlog“."""

    def __init__(self, parent, db: Database, shipment_id: int):
        super().__init__(parent, title=tr("Statusi kod kurira"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 620, 460)
        self.db = db
        with db.session() as s:
            items = check_items(s, [shipment_id])
        self.item = items[0] if items else None
        self.result: Result | None = None
        self.saved = False

        self.title = wx.StaticText(self)
        self.title.SetFont(self.title.GetFont().Bold())
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        self.list.InsertColumn(0, tr("Vreme"), width=self.FromDIP(140))
        self.list.InsertColumn(1, tr("Status kod kurira"), width=self.FromDIP(400))
        self.info = wx.StaticText(self)
        self.refresh_button = wx.Button(self, label=tr("Osveži"))
        self.refresh_button.Bind(wx.EVT_BUTTON, lambda e: self.load())
        self.save_button = wx.Button(self, label=tr("Upiši predlog"))
        self.save_button.Bind(wx.EVT_BUTTON, lambda e: self.save())
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self._close())
        self.SetEscapeId(wx.ID_CLOSE)
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.Add(self.refresh_button, 0)
        buttons.AddStretchSpacer()
        buttons.Add(self.save_button, 0, wx.RIGHT, 6)
        buttons.Add(close, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.title, 0, wx.EXPAND | wx.ALL, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(self.info, 0, wx.EXPAND | wx.ALL, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizer(sizer)
        if self.item is not None:
            self.title.SetLabel(f"{self.item.recipient_name} — {self.item.courier_name} — "
                                f"{self.item.tracking_number or tr('bez broja')}")
        self.load()
        self.CentreOnParent()

    def _current_text(self) -> str:
        item = self.item
        return tr("U programu: {0}, {1}.", PickupStatus.from_bool(item.picked_up).label,
                  delivery_text(item.delivery_status, item.delivered_date))

    def suggestion(self) -> tuple[bool, DeliveryStatus] | None:
        """(kurir preuzeo, isporuka) po statusima kurira; preuzeto se ne skida ako je već upisano."""
        if self.result is None or self.item is None:
            return None
        return self.item.picked_up or self.result.picked_up, self.result.delivery

    def load(self) -> Result | None:
        """Pita kurira i popunjava spisak; greška se prikazuje u prozoru."""
        self.list.DeleteAllItems()
        self.result = None
        item = self.item
        if item is None:
            self.info.SetLabel(tr("Pošiljka nije pronađena."))
        else:
            try:
                self.result = ask_courier(self, courier_access(self.db, item.courier_name, item.company_id),
                                          item.tracking_number or "", item.courier_name)
            except CourierApiError as err:
                self.info.SetLabel(str(err) + "\n" + self._current_text())
        if self.result is not None:
            for idx, event in enumerate(reversed(self.result.events)):  # najnoviji prvi
                self.list.InsertItem(idx, f"{event.time:%d.%m.%Y. %H:%M}" if event.time else "")
                self.list.SetItem(idx, 1, event.description)
            picked, delivery = self.suggestion()
            day = self.result.delivered_day
            same = ((picked, delivery.value) == (item.picked_up, item.delivery_status)
                    and (day is None or day == item.delivered_date))
            text = (self._current_text() + "\n" +
                    (tr("Status u programu se slaže sa kurirom.") if same else
                     tr("Predlog po statusima kurira: {0}, {1}.", PickupStatus.from_bool(picked).label,
                        delivery_text(delivery, day))))
            if not self.result.events:
                text = tr("Kurir još nema nijedan status za ovu pošiljku.") + "\n" + self._current_text()
            self.info.SetLabel(text)
            self.save_button.Enable(not same and bool(self.result.events))
        else:
            self.save_button.Enable(False)
        self.Layout()
        return self.result

    def save(self) -> int:
        """Upisuje predlog (istorija: „Provera statusa kod kurira“)."""
        proposal = self.suggestion()
        if proposal is None:
            return 0
        picked, delivery = proposal
        try:
            with self.db.session() as s:
                count = apply_check(s, self.item.id, picked, delivery, self.result.delivered_day,
                                    self.result.picked_up_day)
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return 0
        self.saved = self.saved or bool(count)
        self._close(wx.ID_OK)
        return count

    def _close(self, code: int = wx.ID_CLOSE) -> None:
        if self.IsModal():
            self.EndModal(code)
        else:
            self.SetReturnCode(code)
            self.Hide()
