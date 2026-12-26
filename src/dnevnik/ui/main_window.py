"""Glavni prozor: aktivna firma, filteri i pregledi, tabela pošiljaka, akcije nad pošiljkama, šifarnici."""

from __future__ import annotations

import subprocess
import sys
from datetime import date
from pathlib import Path

import wx
import wx.grid as gridlib

from dnevnik import APP_NAME, __version__
from dnevnik.dates import DateError, format_date
from dnevnik.db.models import ClaimStatus, CodStatus, DeliveryStatus, InvoiceStatus, PickupStatus, PostagePayer, Shipment
from dnevnik.db.session import Database
from dnevnik import i18n
from dnevnik.i18n import tr
from dnevnik.money import format_amount
from dnevnik.services import ValidationError
from dnevnik.services.backup import BackupError, SecondBackupError, auto_backup
from dnevnik.services.claim import late_claims
from dnevnik.services.companies import list_companies
from dnevnik.services.couriers import list_couriers
from dnevnik.services.exports import (
    EXPORT_ONLY_COLUMNS,
    FontNotFoundError,
    ReportInfo,
    export_pdf,
    export_recipients_xlsx,
    export_xlsx,
)
from dnevnik.services.importer import export_import_template
from dnevnik.services.settings import get_setting, set_setting
from dnevnik.services.status_check import check_items
from dnevnik.services.shipments import (
    COD_LATE,
    DELIVERED_LATE,
    LATE,
    NOT_DELIVERED,
    NOT_INVOICED_ANY,
    CLAIM_LATE,
    NOT_CLAIMED,
    NOT_PAID_ANY,
    claim_limit,
    PRESET_VIEWS,
    RETURNED_NO_COST,
    ShipmentFilter,
    copy_input,
    delete_shipments,
    late_counts,
    late_limits,
    list_rows,
    check_delivered_day,
    set_delivery_status,
    set_picked_up,
    set_courier_pays,
    set_return_cost,
    totals,
    years_with_data,
)
from dnevnik.ui import dialogs
from dnevnik.ui.dialogs import ShipmentDialog, StatusDialog, confirm, show_errors
from dnevnik.ui.finance import DocumentDialog, DocumentsDialog, ShipmentFinanceDialog
from dnevnik.ui.backup import BackupDialog
from dnevnik.ui.data_io import ColumnsDialog, ImportDialog
from dnevnik.ui.deleted import DeletedShipmentsDialog
from dnevnik.ui import status_check as status_check_ui
from dnevnik.ui import appearance as appearance_ui
from dnevnik.ui import updates as updates_ui
from dnevnik.ui.about import AboutDialog, ChangelogDialog, open_manual
from dnevnik.services import updates as updates_service
from dnevnik.ui.preview import preview_and_save
from dnevnik.ui.stats import StatisticsDialog
from dnevnik.ui.registers import CompaniesDialog, CouriersDialog, RecipientsDialog
from dnevnik.services.status_check import pickup_day
from dnevnik.ui.shipment_table import COLUMNS, PICKED_UP_COL, SELECT_COL, create_shipment_grid
from dnevnik.ui.status_bar import (STATUS_ALL, STATUS_KEYS, STATUS_LOCK, STATUS_ORDER_SETTING, STATUS_PARTS,
                                   STATUS_SETTING, StatusDrag, parse_order)
from dnevnik.ui.widgets import DateField, date_row, fit_to_screen, set_app_icon, window_timer

HEADER_BG = wx.Colour(31, 58, 95)  # tamnoplava poslovna boja
ALL_COMPANIES = tr("Sve firme")
ALL_YEARS = tr("Sve godine")
CUSTOM_VIEW = tr("Prilagođen pregled")
PAGES_SETTING = "prikaz_po_stranama"  # Prikaz → Prikaz po stranama ("1" = uključeno)
WINDOW_SETTING = "prozor"  # položaj i veličina glavnog prozora: "x,y,širina,visina,uvećan(0/1)"
NAV_KEYS = {wx.WXK_UP, wx.WXK_DOWN, wx.WXK_LEFT, wx.WXK_RIGHT, wx.WXK_PAGEUP, wx.WXK_PAGEDOWN, wx.WXK_HOME,
            wx.WXK_END, wx.WXK_NUMPAD_UP, wx.WXK_NUMPAD_DOWN, wx.WXK_NUMPAD_LEFT, wx.WXK_NUMPAD_RIGHT,
            wx.WXK_NUMPAD_PAGEUP, wx.WXK_NUMPAD_PAGEDOWN, wx.WXK_NUMPAD_HOME, wx.WXK_NUMPAD_END}
CHECKBOX_SETTING = "kucice_za_oznacavanje"
WIDTHS_SETTING = "column_widths"  # širine kolona: "ključ:širina|..." (samo one koje se razlikuju od podrazumevanih)
MIN_COL_WIDTH = 20  # Prikaz → Kućice za označavanje ("1" = uključeno)

PICKUP_CHOICES = [(tr("Svi"), None), (PickupStatus.WAITING.label, False), (PickupStatus.PICKED_UP.label, True)]
DELIVERY_CHOICES = [(tr("Sve"), None), (tr("Nisu isporučene"), NOT_DELIVERED),
                    (tr("Kasne sa isporukom"), LATE), (tr("Isporučene sa zakašnjenjem"), DELIVERED_LATE),
                    (tr("Vraćene bez troška"), RETURNED_NO_COST)] + [(s.label, s.value) for s in DeliveryStatus]
PAYER_CHOICES = [(tr("Svi"), None), (PostagePayer.SENDER.label, PostagePayer.SENDER.value),
                 (PostagePayer.RECIPIENT.label, PostagePayer.RECIPIENT.value),
                 (PostagePayer.COURIER.label, PostagePayer.COURIER.value)]
COD_CHOICES = [(tr("Sve"), None), (tr("Sa otkupom"), True), (tr("Bez otkupa"), False)]
INVOICE_CHOICES = [(tr("Sve"), None), (tr("Nije ili delimično fakturisano"), NOT_INVOICED_ANY)] + [(s.label, s.value) for s in InvoiceStatus]
COD_PAID_CHOICES = [(tr("Sve"), None), (tr("Nije ili delimično isplaćen"), NOT_PAID_ANY),
                    (tr("Otkup kasni"), COD_LATE)] + [(s.label, s.value) for s in CodStatus]
CLAIM_CHOICES = [(tr("Sve"), None), (tr("Za reklamaciju"), NOT_CLAIMED),
                 (tr("Bez odgovora posle roka"), CLAIM_LATE)] + [(s.label, s.value) for s in ClaimStatus]
# Filteri koje postavljaju unapred definisani pregledi: ključ u ShipmentFilter → (polje u prozoru, izbori).
VIEW_FILTERS = {
    "picked_up": ("pickup_choice", PICKUP_CHOICES),
    "delivery": ("delivery_choice", DELIVERY_CHOICES),
    "invoice": ("invoice_choice", INVOICE_CHOICES),
    "cod_paid": ("cod_paid_choice", COD_PAID_CHOICES),
    "claim": ("claim_choice", CLAIM_CHOICES),
}



def weight_status(t) -> str:
    """Donja traka: ukupna težina prikazanih pošiljaka (zbir upisanih težina) i za koliko njih je težina upisana."""
    from dnevnik.services.pricing import format_weight

    text = tr("Ukupna težina: {0} kg", format_weight(t.weight_g) or '0')
    if 0 < t.weight_count < t.count:
        text += tr(" ({0} od {1} pošiljaka)", t.weight_count, t.count)
    return text


def late_status(deliveries: int, cods: int, claims: int = 0) -> str:
    """Donja traka: koliko pošiljaka, otkupa i odgovora na reklamacije kasni (prazno ako ništa ne kasni)."""
    parts = []
    if deliveries:
        parts.append(tr("isporuka: {0}", deliveries))
    if cods:
        parts.append(tr("otkup: {0}", cods))
    if claims:
        parts.append(tr("odgovor na reklamaciju: {0}", claims))
    return tr("Kasni — {0}", ", ".join(parts)) if parts else ""


class MainFrame(wx.Frame):
    def __init__(self, db: Database):
        super().__init__(None, title=APP_NAME)
        self.db = db
        self.company_ids: list[int | None] = [None]
        self.courier_ids: list[int | None] = [None]
        self.years: list[int | None] = [None]
        self.sort_key, self.sort_desc, self.sort_col = "id", True, -1
        self._pressed_col: int | None = None  # zaglavlje pritisnuto mišem (sortira se pri puštanju)
        self._col_moved = False
        self.all_rows: list = []  # sve pošiljke trenutnog prikaza (filteri); tabela prikazuje sve ili jednu stranu
        self.paged = False
        self.page = 0
        self._page_size = 30
        self._shown_size = 0  # veličina strane pri poslednjem prikazu
        self._search_timer = window_timer(self, self.refresh)
        set_app_icon(self)

        root = wx.Panel(self)
        root.SetBackgroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW))
        self._root = root

        header = wx.Panel(root)
        header.SetBackgroundColour(HEADER_BG)
        title = wx.StaticText(header, label=APP_NAME)
        title.SetForegroundColour(wx.WHITE)
        title.SetFont(title.GetFont().Scaled(1.4).Bold())
        hs = wx.BoxSizer(wx.HORIZONTAL)
        hs.Add(title, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 12)
        header.SetSizer(hs)

        # --- dugmad ---
        # Dugmad i filteri su direktno na glavnom panelu: WrapSizer tada zna širinu i pravilno prelama redove.
        actions = root
        self.buttons: dict[str, wx.Button] = {}
        # WrapSizer: na užem prozoru (manji monitor) dugmad i filteri prelaze u sledeći red.
        a_sizer = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        for key, label, handler in (
            ("new", tr("Nova pošiljka"), self.on_new_shipment),
            ("edit", tr("Izmeni"), self.on_edit),
            ("copy", tr("Kopiraj pošiljku"), self.on_copy),
            ("delete", tr("Obriši"), self.on_delete),
            ("status", tr("Promeni status…"), self.on_status),
            ("history", tr("Istorija"), self.on_history),
            ("read_all", tr("Očitaj statuse"), lambda _e: self.on_read_statuses()),
        ):
            b = wx.Button(actions, label=label)
            b.Bind(wx.EVT_BUTTON, handler)
            self.buttons[key] = b
            a_sizer.Add(b, 0, wx.RIGHT | wx.BOTTOM, 6)
        a_sizer.Add((18, 0))
        for key, label, handler in (
            ("invoice", tr("Fakturiši…"), self.on_invoice),
            ("payout", tr("Isplata otkupa…"), self.on_payout),
        ):
            b = wx.Button(actions, label=label)
            b.Bind(wx.EVT_BUTTON, handler)
            self.buttons[key] = b
            a_sizer.Add(b, 0, wx.RIGHT | wx.BOTTOM, 6)
        # Statistika, PDF izveštaj, Excel izvoz i rezervne kopije su samo u meniju (ređe se koriste; odluka vlasnika
        # 2026-12-06): Izveštaji → Statistika… / PDF izveštaj… / Excel izvoz…, Datoteka → Rezervne kopije….

        # --- filteri ---
        filters = root
        self.company_choice = wx.Choice(filters)
        self.year_choice = wx.Choice(filters)
        for choice in (self.company_choice, self.year_choice):
            choice.SetMinSize(self.FromDIP(wx.Size(135, -1)))  # „Sve firme“ / „Sve godine“ u celosti
        self.view_choice = wx.Choice(filters, choices=[name for name, _f in PRESET_VIEWS] + [CUSTOM_VIEW])
        self.view_choice.SetSelection(0)
        self.search = wx.SearchCtrl(filters, size=self.FromDIP(wx.Size(300, -1)))
        self.search.SetDescriptiveText(tr("Pretraga: primalac, telefon, adresa, artikal, broj"))
        self.search.ShowCancelButton(True)
        self.courier_choice = wx.Choice(filters)
        self.pickup_choice = wx.Choice(filters, choices=[c[0] for c in PICKUP_CHOICES])
        self.delivery_choice = wx.Choice(filters, choices=[c[0] for c in DELIVERY_CHOICES])
        self.payer_choice = wx.Choice(filters, choices=[c[0] for c in PAYER_CHOICES])
        self.cod_choice = wx.Choice(filters, choices=[c[0] for c in COD_CHOICES])
        self.invoice_choice = wx.Choice(filters, choices=[c[0] for c in INVOICE_CHOICES])
        self.cod_paid_choice = wx.Choice(filters, choices=[c[0] for c in COD_PAID_CHOICES])
        self.claim_choice = wx.Choice(filters, choices=[c[0] for c in CLAIM_CHOICES])
        for c in (self.pickup_choice, self.delivery_choice, self.payer_choice, self.cod_choice,
                  self.invoice_choice, self.cod_paid_choice, self.claim_choice):
            c.SetSelection(0)
        self.date_from = DateField(filters, allow_empty=True, size=self.FromDIP(wx.Size(105, -1)))
        self.date_to = DateField(filters, allow_empty=True, size=self.FromDIP(wx.Size(105, -1)))
        reset = wx.Button(filters, label=tr("Poništi filtere"))
        reset.Bind(wx.EVT_BUTTON, lambda e: self.reset_filters())
        self.buttons["reset"] = reset

        f_sizer = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)

        def labeled(label, ctrl, gap=14):
            # Oznaka i polje su zajedno, da se pri prelamanju reda ne razdvoje.
            pair = wx.BoxSizer(wx.HORIZONTAL)
            pair.Add(wx.StaticText(filters, label=label), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
            pair.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL)
            f_sizer.Add(pair, 0, wx.RIGHT | wx.BOTTOM, gap)

        labeled(tr("Firma:"), self.company_choice)
        labeled(tr("Godina:"), self.year_choice)
        labeled(tr("Pregled:"), self.view_choice)
        f_sizer.Add(self.search, 0, wx.RIGHT | wx.BOTTOM, 14)
        labeled(tr("Kurir:"), self.courier_choice)
        labeled(tr("Preuzimanje:"), self.pickup_choice)
        labeled(tr("Isporuka:"), self.delivery_choice)
        labeled(tr("Plaća:"), self.payer_choice)
        labeled(tr("Otkup:"), self.cod_choice)
        labeled(tr("Fakturisanje:"), self.invoice_choice)
        labeled(tr("Isplata otkupa:"), self.cod_paid_choice)
        labeled(tr("Reklamacija:"), self.claim_choice)
        # Datum se kuca ili bira u kalendaru (sličica kalendara pored polja).
        labeled(tr("Od:"), date_row(filters, self.date_from, lambda: self.check_date_filter(self.date_from), True), 6)
        labeled(tr("Do:"), date_row(filters, self.date_to, lambda: self.check_date_filter(self.date_to), True))
        f_sizer.Add(reset, 0, wx.BOTTOM, 6)

        self.grid, self.table = create_shipment_grid(root)

        # Prikaz po stranama (Prikaz → Prikaz po stranama): na strani je onoliko pošiljaka koliko stane u tabelu.
        self.pager = wx.Panel(root)
        self.first_button = wx.Button(self.pager, label=tr("« Prva"))
        self.prev_button = wx.Button(self.pager, label=tr("‹ Prethodna"))
        self.page_label = wx.StaticText(self.pager, label="", style=wx.ALIGN_CENTRE_HORIZONTAL | wx.ST_NO_AUTORESIZE)
        self.page_label.SetMinSize(self.FromDIP(wx.Size(330, -1)))
        self.next_button = wx.Button(self.pager, label=tr("Sledeća ›"))
        self.last_button = wx.Button(self.pager, label=tr("Poslednja »"))
        p_sizer = wx.BoxSizer(wx.HORIZONTAL)
        p_sizer.AddStretchSpacer()
        for ctrl in (self.first_button, self.prev_button):
            p_sizer.Add(ctrl, 0, wx.RIGHT, 6)
        p_sizer.Add(self.page_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT, 8)
        for ctrl in (self.next_button, self.last_button):
            p_sizer.Add(ctrl, 0, wx.LEFT, 6)
        p_sizer.AddStretchSpacer()
        self.pager.SetSizer(p_sizer)
        self.pager.Hide()
        self.first_button.Bind(wx.EVT_BUTTON, lambda e: self.go_to_page(0))
        self.prev_button.Bind(wx.EVT_BUTTON, lambda e: self.go_to_page(self.page - 1))
        self.next_button.Bind(wx.EVT_BUTTON, lambda e: self.go_to_page(self.page + 1))
        self.last_button.Bind(wx.EVT_BUTTON, lambda e: self.go_to_page(self.page_count() - 1))

        main = wx.BoxSizer(wx.VERTICAL)
        main.Add(header, 0, wx.EXPAND)
        main.Add(a_sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)
        main.Add(f_sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)
        main.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        main.Add(self.pager, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        root.SetSizer(main)

        # Donja traka: podaci iz `STATUS_PARTS`, redom koji je korisnik izabrao
        self.status = self.CreateStatusBar(len(STATUS_PARTS) + 1)  # poslednje polje je prazan ostatak
        self._status_texts = [""] * len(STATUS_PARTS)
        self._count_text = ""
        self.hidden_status: frozenset[str] = frozenset()
        self.status_order = STATUS_KEYS
        self.status_locked = False
        self.status_drag = StatusDrag(self)
        self.status.Bind(wx.EVT_CONTEXT_MENU, self._on_status_menu)
        self.status.Bind(wx.EVT_SIZE, self._on_status_size)
        self._build_menu()

        # --- događaji ---
        self.company_choice.Bind(wx.EVT_CHOICE, self._on_company_changed)
        for c in (self.year_choice, self.courier_choice, self.payer_choice, self.cod_choice):
            c.Bind(wx.EVT_CHOICE, lambda e: self.refresh())
        for c in (self.pickup_choice, self.delivery_choice, self.invoice_choice, self.cod_paid_choice,
                  self.claim_choice):
            c.Bind(wx.EVT_CHOICE, lambda e: self._on_status_filter())
        self.view_choice.Bind(wx.EVT_CHOICE, lambda e: self.apply_view(self.view_choice.GetSelection()))
        self.search.Bind(wx.EVT_TEXT, lambda e: self._search_timer.StartOnce(300))
        self.search.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, self._on_search_cancel)
        for f in (self.date_from, self.date_to):
            f.Bind(wx.EVT_TEXT, self._on_date_filter)
        # Klik na zaglavlje sortira, prevlačenje premešta kolonu. Pritisak se prepušta gridu (Skip), inače grid ne
        # započinje prevlačenje (greška u 0.2.0/0.2.1); sortira se tek pri puštanju dugmeta, ako kolona nije
        # premeštena. EVT_GRID_COL_SORT se ne koristi: wxWidgets 3.3.4 ga uz prevlačenje kolona ne šalje.
        self.grid.Bind(gridlib.EVT_GRID_LABEL_LEFT_CLICK, self._on_label_press)
        self.grid.GetGridColLabelWindow().Bind(wx.EVT_LEFT_UP, self._on_label_release)
        self.grid.Bind(gridlib.EVT_GRID_LABEL_RIGHT_CLICK, self._on_label_right_click)
        self.grid.Bind(gridlib.EVT_GRID_COL_MOVE, self._on_col_move)
        self.grid.Bind(gridlib.EVT_GRID_COL_SIZE, self._on_col_size)
        self.grid.Bind(gridlib.EVT_GRID_CELL_LEFT_DCLICK, self._on_cell_dclick)
        self.grid.Bind(gridlib.EVT_GRID_CELL_LEFT_CLICK, self._on_cell_click)
        self.grid.Bind(gridlib.EVT_GRID_CELL_RIGHT_CLICK, self._on_cell_right_click)
        self.grid.Bind(wx.EVT_KEY_DOWN, self._on_grid_key)
        self.grid.GetGridWindow().Bind(wx.EVT_SIZE, self._on_grid_size)
        self.Bind(wx.EVT_CLOSE, self._on_close)

        self.reload_choices()
        self._restore_settings()
        self.refresh()
        # Veličina i položaj kao pri poslednjem zatvaranju (i posle ažuriranja — čuvaju se u bazi); prvi put prema
        # ekranu: na manjem monitoru prozor se otvara preko celog ekrana.
        self.SetMinSize(self.FromDIP(wx.Size(760, 500)))
        self._normal_rect: wx.Rect | None = None
        self._maximized = False
        if not self.restore_window_state():
            if fit_to_screen(self, 1320, 800, margin=0):
                self.Maximize()
            self.Centre()
        self.Bind(wx.EVT_SIZE, self._track_window)
        self.Bind(wx.EVT_MOVE, self._track_window)

    # --- veličina i položaj prozora ----------------------------------------------
    def _track_window(self, event) -> None:
        """Pamti običnu (neuvećanu) veličinu i položaj, da se posle uvećanja ili umanjenja zna na šta se vraća."""
        event.Skip()
        if self.IsIconized():
            return
        self._maximized = self.IsMaximized()
        if not self._maximized and self.IsShown():
            self._normal_rect = self.GetRect()

    def window_state(self) -> str:
        rect = self._normal_rect or self.GetRect()
        maximized = self._maximized if self.IsIconized() else self.IsMaximized()
        if not maximized and not self.IsIconized():
            rect = self.GetRect()
        return f"{rect.x},{rect.y},{rect.width},{rect.height},{int(maximized)}"

    def save_window_state(self) -> None:
        self._save_setting(WINDOW_SETTING, self.window_state())

    def restore_window_state(self) -> bool:
        """Vraća sačuvanu veličinu i položaj; False ako zapisa nema ili je neispravan (tada podrazumevano)."""
        with self.db.session() as s:
            value = get_setting(s, WINDOW_SETTING, "") or ""
        parts = value.split(",")
        if len(parts) != 5 or not all(p.lstrip("-").isdigit() for p in parts):
            return False
        x, y, width, height, maximized = (int(p) for p in parts)
        if width <= 0 or height <= 0:
            return False
        rect = wx.Rect(x, y, width, height)
        idx = wx.Display.GetFromPoint(wx.Point(x + width // 2, y + min(height // 2, 20)))
        on_screen = idx != wx.NOT_FOUND
        area = wx.Display(idx if on_screen else 0).GetClientArea()
        rect.width, rect.height = min(width, area.width), min(height, area.height)
        if on_screen:  # npr. drugi monitor je isključen: prozor se ne otvara van ekrana
            rect.x = min(max(rect.x, area.x), area.x + area.width - rect.width)
            rect.y = min(max(rect.y, area.y), area.y + area.height - rect.height)
            self.SetSize(rect)
        else:
            self.SetSize(rect.width, rect.height)
            self.Centre()
        self._normal_rect = self.GetRect()
        if maximized:
            self.Maximize()
            self._maximized = True
        return True

    # --- meni ------------------------------------------------------------------
    def _build_menu(self) -> None:
        bar = wx.MenuBar()
        m_file = wx.Menu()
        self._menu(m_file, tr("Uvoz pošiljaka iz Excel-a…"), self.on_import)
        self._menu(m_file, tr("Uvoz primalaca (partnera)…"), lambda e: self.on_table_import("primaoci"))
        self._menu(m_file, tr("Uvoz artikala…"), lambda e: self.on_table_import("artikli"))
        m_file.AppendSeparator()
        self._menu(m_file, tr("Rezervne kopije i vraćanje baze…"), self.on_backup)
        m_file.AppendSeparator()
        m_look = wx.Menu()
        self.appearance_items: dict[str, wx.MenuItem] = {}
        for value, label in appearance_ui.CHOICES:
            look = m_look.AppendRadioItem(wx.ID_ANY, label)
            self.Bind(wx.EVT_MENU, lambda e, v=value: self.set_appearance(v), look)
            self.appearance_items[value] = look
        m_file.AppendSubMenu(m_look, tr("Izgled"))
        # Podešavanja na jednom mestu (1.1.5); na macOS-u wx ovu stavku sam premešta u meni programa (⌘,).
        self.settings_item = m_file.Append(wx.ID_PREFERENCES, tr("Podešavanja…\tCtrl+,"))
        self.Bind(wx.EVT_MENU, lambda e: self.on_settings(), self.settings_item)
        m_file.AppendSeparator()
        item = m_file.Append(wx.ID_EXIT, tr("Izlaz"))
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), item)
        m_ship = wx.Menu()
        self._menu(m_ship, tr("Nova pošiljka\tCtrl+N"), self.on_new_shipment)
        self._menu(m_ship, tr("Izmeni pošiljku"), self.on_edit)
        self._menu(m_ship, tr("Kopiraj pošiljku\tCtrl+D"), self.on_copy)
        self._menu(m_ship, tr("Obriši pošiljku"), self.on_delete)
        self._menu(m_ship, tr("Obrisane pošiljke…"), self.on_deleted)
        m_ship.AppendSeparator()
        self._menu(m_ship, tr("Kurir preuzeo"), lambda e: self.set_pickup_selected(True))
        self._menu(m_ship, tr("Čeka kurira"), lambda e: self.set_pickup_selected(False))
        self._menu(m_ship, tr("Promeni status…"), self.on_status)
        self._menu(m_ship, tr("Poštarinu snosi kurir…"), lambda e: self.on_courier_pays())
        self._menu(m_ship, tr("Istorija pošiljke"), self.on_history)
        m_ship.AppendSeparator()
        self._menu(m_ship, tr("Predaja kuriru…"), lambda e: self.on_handover())
        m_ship.AppendSeparator()
        self._menu(m_ship, tr("Kopiraj broj pošiljke"), lambda e: self.copy_tracking_numbers())
        self._menu(m_ship, tr("Otvori stranicu za praćenje"), lambda e: self.open_tracking_page())
        self._menu(m_ship, tr("Provera statusa kod kurira…"), lambda e: self.on_status_check())
        self._menu(m_ship, tr("Statusi kod kurira…"), lambda e: self.show_courier_statuses())
        self._menu(m_ship, tr("Proveri označene kod kurira…"), lambda e: self.on_bulk_check())
        self._menu(m_ship, tr("Očitaj sve statuse kod kurira…"), lambda e: self.on_read_statuses())
        m_reg = wx.Menu()
        self._menu(m_reg, tr("Firme…"), self.on_companies)
        self._menu(m_reg, tr("Primaoci…"), self.on_recipients)
        self._menu(m_reg, tr("Artikli…"), lambda e: self.on_articles())
        self._menu(m_reg, tr("Kurirske službe…"), self.on_couriers)
        self._menu(m_reg, tr("Cenovnik kurira…"), lambda e: self.on_price_list())
        m_fin = wx.Menu()
        self._menu(m_fin, tr("Fakturiši označene pošiljke…"), self.on_invoice)
        self._menu(m_fin, tr("Isplata otkupa za označene pošiljke…"), self.on_payout)
        m_fin.AppendSeparator()
        self._menu(m_fin, tr("Reklamacija kuriru…"), lambda e: self.on_claim())
        m_fin.AppendSeparator()
        self._menu(m_fin, tr("Fakture…"), lambda e: self.show_documents(True))
        self._menu(m_fin, tr("Isplate otkupa…"), lambda e: self.show_documents(False))
        self._menu(m_fin, tr("Reklamacije…"), lambda e: self.show_claims())
        m_rep = wx.Menu()
        self._menu(m_rep, tr("Statistika…"), self.on_statistics)
        self._menu(m_rep, tr("Mesečni izveštaj…"), lambda e: self.on_monthly_report())
        self._menu(m_rep, tr("Najčešće slani artikli…"), lambda e: self.on_article_stats())
        m_rep.AppendSeparator()
        self._menu(m_rep, tr("PDF izveštaj…"), lambda e: self._export("pdf"))
        self._menu(m_rep, tr("Excel izvoz…"), lambda e: self._export("xlsx"))
        m_rep.AppendSeparator()
        self._menu(m_rep, tr("Izvoz primalaca u Excel…"), self.on_export_recipients)
        self._menu(m_rep, tr("Šablon za uvoz pošiljaka…"), self.on_import_template)
        m_view = wx.Menu()
        self._menu(m_view, tr("Pretraga\tCtrl+F"), lambda e: self.focus_search())
        m_view.AppendSeparator()
        self.checkbox_item = m_view.AppendCheckItem(wx.ID_ANY, tr("Kućice za označavanje"))
        self.Bind(wx.EVT_MENU, lambda e: self.set_checkboxes(e.IsChecked()), self.checkbox_item)
        self.pages_item = m_view.AppendCheckItem(wx.ID_ANY, tr("Prikaz po stranama"))
        self.Bind(wx.EVT_MENU, lambda e: self.set_paged(e.IsChecked()), self.pages_item)
        self._menu(m_view, tr("Redosled po unosu (najnovije prvo)"), lambda e: self.reset_sort())
        m_view.AppendSeparator()
        m_status = wx.Menu()
        self.status_items = self._fill_status_menu(m_status, self)
        m_view.AppendSubMenu(m_status, tr("Donja traka"))
        bar.Append(m_file, tr("Datoteka"))
        bar.Append(m_ship, tr("Pošiljke"))
        bar.Append(m_fin, tr("Finansije"))
        bar.Append(m_reg, tr("Šifarnici"))
        bar.Append(m_view, tr("Prikaz"))
        m_help = wx.Menu()
        self._menu(m_help, tr("Korisničko uputstvo\tF1"), lambda e: self.on_manual())
        m_help.AppendSeparator()
        self._menu(m_help, tr("Izmene po verzijama…"), lambda e: self.on_changelog())
        self._menu(m_help, tr("Proveri ažuriranja…"), lambda e: self.on_check_updates())
        self.auto_update_item = m_help.AppendCheckItem(wx.ID_ANY, tr("Proveravaj ažuriranja pri pokretanju"))
        self.Bind(wx.EVT_MENU, lambda e: self.set_auto_update(e.IsChecked()), self.auto_update_item)
        with self.db.session() as s:
            self.auto_update_item.Check(updates_service.auto_check_enabled(s))
        m_help.AppendSeparator()
        self._menu(m_help, tr("O programu…"), lambda e: self.on_about())
        bar.Append(m_rep, tr("Izveštaji"))
        bar.Append(m_help, tr("Pomoć"))
        self.SetMenuBar(bar)

    def focus_search(self) -> None:
        """Prikaz → Pretraga (Ctrl+F): kursor u polje za pretragu, postojeći tekst označen (kucanjem se zamenjuje)."""
        self.search.SetFocus()
        self.search.SelectAll()

    def _menu(self, menu: wx.Menu, label: str, handler) -> wx.MenuItem:
        item = menu.Append(wx.ID_ANY, label)
        self.Bind(wx.EVT_MENU, handler, item)
        return item

    # --- podešavanja -----------------------------------------------------------
    def set_appearance(self, value: str, ask: bool = True) -> str:
        """Datoteka → Izgled: čuva izbor; na Windows-u važi tek posle ponovnog pokretanja, pa program to ponudi
        (`ask=False`: ponudu daje prozor Podešavanja, jednom za sve izmene)."""
        with self.db.session() as s:
            previous = appearance_ui.saved_appearance(s)
            appearance_ui.save_appearance(s, value)
        self.appearance_items[value].Check(True)
        if value == previous:
            return appearance_ui.APPLIED
        result = appearance_ui.apply_now(wx.GetApp(), value)
        if result == appearance_ui.APPLIED:
            self._root.SetBackgroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW))
            for field in (self.date_from, self.date_to):  # boja neispravnog datuma prema novom izgledu
                if self._safe_date(field) is None and field.GetValue().strip():
                    field.SetBackgroundColour(appearance_ui.error_field_bg())
            self.Refresh()
        elif ask:
            self.offer_self_restart()
        return result

    # --- ponovno pokretanje posle promene jezika ili izgleda (1.2.0, zahtev vlasnika) ------
    restart_after_close = False

    def offer_self_restart(self, language_changed: bool = False) -> bool:
        """Pita da li da se program odmah ponovo pokrene; „Kasnije“ = izmena važi od sledećeg pokretanja."""
        if not self.ask_restart(language_changed):
            return False
        self.restart_after_close = True
        self.Close()  # uz automatsku kopiju, kao pri svakom zatvaranju
        return True

    def ask_restart(self, language_changed: bool) -> bool:
        """Zamenjivo u testovima. Kod promene jezika pitanje je na oba jezika."""
        text = "Izmena je sačuvana. Da bi se primenila, program treba ponovo da se pokrene."
        yes, no = "Pokreni ponovo", "Kasnije"
        if language_changed:
            text, yes, no = (f"{t}{sep}{i18n.english(t)}" for t, sep in ((text, "\n\n"), (yes, " / "), (no, " / ")))
        else:
            text, yes, no = tr(text), tr(yes), tr(no)
        dlg = wx.MessageDialog(self, text, APP_NAME, wx.YES_NO | wx.ICON_QUESTION)
        dlg.SetYesNoLabels(yes, no)
        answer = dlg.ShowModal()
        dlg.Destroy()
        return answer == wx.ID_YES

    def _restart(self) -> None:
        """Posle zatvaranja baze: pokreće isti program; on sačeka da se ovaj potpuno zatvori."""
        command, kwargs = updates_service.restart_command(self.db.path)
        try:
            self.popen(command, **kwargs)
        except OSError as err:
            wx.MessageBox(tr("Program nije mogao ponovo da se pokrene:\n{0}\n\nPokrenite ga ručno.", err), APP_NAME,
                          wx.OK | wx.ICON_WARNING, self)

    def _restore_settings(self) -> None:
        with self.db.session() as s:
            look = appearance_ui.saved_appearance(s)
        self.appearance_items[look].Check(True)
        with self.db.session() as s:
            active = get_setting(s, "active_company")
            hidden = get_setting(s, "hidden_columns", "")
            order = get_setting(s, "column_order", "")
            checkboxes = get_setting(s, CHECKBOX_SETTING, "") == "1"
            paged = get_setting(s, PAGES_SETTING, "") == "1"
            widths = get_setting(s, WIDTHS_SETTING, "") or ""
            self.hidden_status = frozenset(filter(None, (get_setting(s, STATUS_SETTING, "") or "").split("|")))
            self.status_order = parse_order(get_setting(s, STATUS_ORDER_SETTING, ""))
            self.status_locked = get_setting(s, STATUS_LOCK, "") == "1"
        self._apply_status_parts()
        self.apply_column_order((order or "").split("|"))
        self.apply_column_widths(self.parse_widths(widths))  # pre skrivanja: širina bi skrivenu kolonu prikazala
        self.set_checkboxes(checkboxes, save=False)
        self.set_paged(paged, save=False, show=False)
        if active and active.isdigit() and int(active) in self.company_ids:
            self.company_choice.SetSelection(self.company_ids.index(int(active)))
        for label in filter(None, (hidden or "").split("|")):
            idx = next((i for i, c in enumerate(COLUMNS) if c.label == label and not c.select), None)
            if idx is not None:
                self.grid.HideCol(idx)

    @staticmethod
    def _col_key(idx: int) -> str:
        return COLUMNS[idx].ident

    def column_order(self) -> list[str]:
        """Ključevi kolona redom kojim su prikazane u tabeli (posle prevlačenja zaglavlja), bez kućica."""
        return [self._col_key(idx) for idx in (self.grid.GetColAt(pos) for pos in range(len(COLUMNS)))
                if idx != SELECT_COL]

    def _pin_checkbox_column(self) -> None:
        """Kolona sa kućicama je uvek prva (ispred rednog broja), i posle prevlačenja drugih kolona."""
        order = [self.grid.GetColAt(pos) for pos in range(len(COLUMNS))]
        if order[0] != SELECT_COL:
            order.remove(SELECT_COL)
            self.grid.SetColumnsOrder([SELECT_COL] + order)
            self.grid.Refresh()

    def apply_column_order(self, keys: list[str]) -> None:
        """Vraća sačuvani redosled; nepoznati ključevi se preskaču, kolone kojih nema u zapisu idu na kraj."""
        by_key = {self._col_key(i): i for i in range(len(COLUMNS)) if i != SELECT_COL}
        order = list(dict.fromkeys(by_key[k] for k in keys if k in by_key))
        if not order:
            self.grid.ResetColPos()
            self._pin_checkbox_column()
            return
        order += [i for i in range(len(COLUMNS)) if i not in order and i != SELECT_COL]
        self.grid.SetColumnsOrder([SELECT_COL] + order)
        self.grid.Refresh()

    def save_column_order(self) -> None:
        self._pin_checkbox_column()
        order = self.column_order()
        default = [self._col_key(i) for i in range(len(COLUMNS)) if i != SELECT_COL]
        self._save_setting("column_order", "" if order == default else "|".join(order))

    def reset_column_order(self) -> None:
        self.grid.ResetColPos()
        self._pin_checkbox_column()
        self.grid.Refresh()
        self._save_setting("column_order", "")

    # --- širine kolona -------------------------------------------------------------
    @staticmethod
    def parse_widths(value: str) -> dict[str, int]:
        """„ključ:širina|…“ → rečnik; nepoznati ključevi i neispravni zapisi se preskaču."""
        known = {c.ident for c in COLUMNS}
        widths: dict[str, int] = {}
        for part in filter(None, value.split("|")):
            key, _, number = part.partition(":")
            if key in known and number.isdigit() and int(number) >= MIN_COL_WIDTH:
                widths[key] = int(number)
        return widths

    def apply_column_widths(self, widths: dict[str, int]) -> None:
        for key, width in widths.items():
            idx = self._index_of(key)
            hidden = not self.grid.IsColShown(idx)
            self.grid.SetColSize(idx, width)  # u wx-u ovo prikazuje skrivenu kolonu
            if hidden:
                self.grid.HideCol(idx)  # ostaje skrivena, a pri prikazivanju dobija ovu širinu
        self.grid.ForceRefresh()

    def column_widths(self) -> dict[str, int]:
        """Širine vidljivih kolona; za skrivene važi ranije zapamćena širina."""
        with self.db.session() as s:
            saved = self.parse_widths(get_setting(s, WIDTHS_SETTING, "") or "")
        widths = {}
        for idx, column in enumerate(COLUMNS):  # i kolona kućica („Sve“)
            if self.grid.IsColShown(idx):
                widths[column.ident] = self.grid.GetColSize(idx)
            elif column.ident in saved:
                widths[column.ident] = saved[column.ident]
        return widths

    def save_column_widths(self) -> None:
        if not self:
            return
        defaults = {c.ident: c.width for c in COLUMNS}
        changed = {k: w for k, w in self.column_widths().items() if w != defaults[k]}
        self._save_setting(WIDTHS_SETTING, "|".join(f"{k}:{w}" for k, w in changed.items()))

    def reset_column_widths(self) -> None:
        self.apply_column_widths({c.ident: c.width for c in COLUMNS})
        self._save_setting(WIDTHS_SETTING, "")

    def _on_col_size(self, event: gridlib.GridSizeEvent) -> None:
        event.Skip()
        wx.CallAfter(self.save_column_widths)  # širina je konačna tek posle ovog događaja

    # --- kućice za označavanje (Prikaz → Kućice za označavanje) ------------------
    def checkboxes_shown(self) -> bool:
        return self.grid.IsColShown(SELECT_COL)

    def set_checkboxes(self, shown: bool, save: bool = True) -> None:
        """Kućice ispred rednog broja; štikliranje je isto što i označavanje reda, pa sve radnje rade kao ranije."""
        if shown:
            self.grid.ShowCol(SELECT_COL)
        else:
            self.grid.HideCol(SELECT_COL)
        self.checkbox_item.Check(shown)
        if save:
            self._save_setting(CHECKBOX_SETTING, "1" if shown else "")

    def toggle_row_mark(self, row: int) -> None:
        """Klik na kućicu (ili razmak): menja oznaku samo tog reda, ostali označeni ostaju."""
        if not 0 <= row < len(self.table.rows):
            return
        if row in self.selected_rows():
            keep = [r for r in self.selected_rows() if r != row]
            self.grid.ClearSelection()
            for r in keep:
                self.grid.SelectRow(r, addToSelected=True)
        else:
            self.grid.SelectRow(row, addToSelected=True)
        self.grid.SetGridCursor(row, self.grid.GetGridCursorCol() if self.grid.GetGridCursorCol() >= 0 else 0)
        self.grid.ForceRefresh()

    def toggle_all_marks(self) -> None:
        """Klik na zaglavlje kolone sa kućicama: označi sve vidljive pošiljke, ili poništi ako su sve označene."""
        count = len(self.table.rows)
        if count and len(self.selected_rows()) == count:
            self.grid.ClearSelection()
        elif count:
            self.grid.SelectAll()
        self.grid.ForceRefresh()

    def _save_setting(self, key: str, value: str) -> None:
        with self.db.session() as s:
            set_setting(s, key, value)

    def _on_company_changed(self, _event) -> None:
        cid = self.current_company_id()
        self._save_setting("active_company", "" if cid is None else str(cid))
        self.refresh()

    # --- filteri ---------------------------------------------------------------
    def current_filter(self) -> ShipmentFilter:
        def pick(choice: wx.Choice, options):
            i = choice.GetSelection()
            return options[i][1] if 0 <= i < len(options) else None

        ci = self.courier_choice.GetSelection()
        with self.db.session() as s:
            late_days, cod_late_days = late_limits(s)
            claim_days = claim_limit(s)
        return ShipmentFilter(
            late_days=late_days, cod_late_days=cod_late_days, claim_days=claim_days,
            company_id=self.current_company_id(),
            year=self.current_year(),
            search=self.search.GetValue(),
            date_from=self._safe_date(self.date_from),
            date_to=self._safe_date(self.date_to),
            courier_id=self.courier_ids[ci] if 0 <= ci < len(self.courier_ids) else None,
            picked_up=pick(self.pickup_choice, PICKUP_CHOICES),
            delivery=pick(self.delivery_choice, DELIVERY_CHOICES),
            postage_payer=pick(self.payer_choice, PAYER_CHOICES),
            with_cod=pick(self.cod_choice, COD_CHOICES),
            invoice=pick(self.invoice_choice, INVOICE_CHOICES),
            cod_paid=pick(self.cod_paid_choice, COD_PAID_CHOICES),
            claim=pick(self.claim_choice, CLAIM_CHOICES),
        )

    @staticmethod
    def _safe_date(field: DateField) -> date | None:
        try:
            return field.get_date()
        except DateError:
            return None

    def _on_date_filter(self, event) -> None:
        event.Skip()
        self.check_date_filter(event.GetEventObject())

    def check_date_filter(self, field: DateField) -> None:
        try:
            field.get_date()
            field.SetBackgroundColour(wx.NullColour)
            self._search_timer.StartOnce(300)
        except DateError:
            # Nedovršen ili pogrešan datum: filter se ne primenjuje dok se ne ispravi.
            field.SetBackgroundColour(appearance_ui.error_field_bg())
        field.Refresh()

    def apply_view(self, index: int) -> None:
        """Unapred definisan pregled postavlja filtere statusa (preuzimanje, isporuka, fakturisanje, otkup)."""
        if index >= len(PRESET_VIEWS):
            return
        preset = PRESET_VIEWS[index][1]
        for key, (attr, choices) in VIEW_FILTERS.items():
            getattr(self, attr).SetSelection(next(i for i, (_l, v) in enumerate(choices) if v == preset.get(key)))
        self.view_choice.SetSelection(index)
        self.refresh()

    def _on_status_filter(self) -> None:
        flt = self.current_filter()
        current = {k: getattr(flt, k) for k in VIEW_FILTERS if getattr(flt, k) is not None}
        match = next((i for i, (_n, f) in enumerate(PRESET_VIEWS) if f == current), len(PRESET_VIEWS))
        self.view_choice.SetSelection(match)
        self.refresh()

    def show_filter(self, flt: ShipmentFilter) -> None:
        """Postavlja sva polja filtera prema datom filteru (npr. iz statistike) i osvežava tabelu."""
        def select(choice: wx.Choice, options: list, value) -> None:
            choice.SetSelection(next((i for i, (_l, v) in enumerate(options) if v == value), 0))

        self.reload_choices()
        for choice, ids, value in ((self.company_choice, self.company_ids, flt.company_id),
                                   (self.year_choice, self.years, flt.year),
                                   (self.courier_choice, self.courier_ids, flt.courier_id)):
            choice.SetSelection(ids.index(value) if value in ids else 0)
        select(self.pickup_choice, PICKUP_CHOICES, flt.picked_up)
        select(self.delivery_choice, DELIVERY_CHOICES, flt.delivery)
        select(self.payer_choice, PAYER_CHOICES, flt.postage_payer)
        select(self.cod_choice, COD_CHOICES, flt.with_cod)
        select(self.invoice_choice, INVOICE_CHOICES, flt.invoice)
        select(self.cod_paid_choice, COD_PAID_CHOICES, flt.cod_paid)
        select(self.claim_choice, CLAIM_CHOICES, flt.claim)
        for field, value in ((self.date_from, flt.date_from), (self.date_to, flt.date_to)):
            field.set_date(value)
            field.SetBackgroundColour(wx.NullColour)
        self.search.ChangeValue(flt.search or "")
        self._search_timer.Stop()
        current = {k: getattr(flt, k) for k in VIEW_FILTERS if getattr(flt, k) is not None}
        self.view_choice.SetSelection(
            next((i for i, (_n, f) in enumerate(PRESET_VIEWS) if f == current), len(PRESET_VIEWS)))
        cid = self.current_company_id()
        self._save_setting("active_company", "" if cid is None else str(cid))
        self.refresh([])

    def on_statistics(self, _event) -> None:
        with StatisticsDialog(self, self.db, self.current_company_id(), self.current_year()) as dlg:
            dlg.ShowModal()
            chosen = dlg.chosen_filter
        if chosen is not None:
            self.show_filter(chosen)

    def on_monthly_report(self) -> None:
        from dnevnik.ui.monthly import MonthlyReportDialog

        with MonthlyReportDialog(self, self.db, self.current_company_id()) as dlg:
            dlg.ShowModal()

    def on_article_stats(self) -> None:
        from dnevnik.ui.article_stats import ArticleStatsDialog

        with ArticleStatsDialog(self, self.db, self.current_company_id()) as dlg:
            dlg.ShowModal()

    def reset_filters(self) -> None:
        """Poništava sve filtere osim aktivne firme."""
        for c in (self.courier_choice, self.pickup_choice, self.delivery_choice, self.payer_choice,
                  self.cod_choice, self.invoice_choice, self.cod_paid_choice, self.claim_choice, self.view_choice,
                  self.year_choice):
            c.SetSelection(0)
        for f in (self.date_from, self.date_to):
            f.set_date(None)
            f.SetBackgroundColour(wx.NullColour)
        self.search.ChangeValue("")
        self.refresh()

    def reload_choices(self, select_company_id: int | None = None) -> None:
        keep_company = select_company_id if select_company_id is not None else self.current_company_id()
        keep_year = self.current_year()
        ci = self.courier_choice.GetSelection()
        keep_courier = self.courier_ids[ci] if 0 <= ci < len(self.courier_ids) else None
        with self.db.session() as s:
            companies = list_companies(s, include_archived=True)
            couriers = list_couriers(s, only_active=False)
            years = set(years_with_data(s)) | {date.today().year}
        self.company_ids = [None] + [c.id for c in companies]
        self.company_choice.SetItems(
            [ALL_COMPANIES] + [c.name + (tr(" (arhivirana)") if c.is_archived else "") for c in companies])
        self.company_choice.SetSelection(self.company_ids.index(keep_company) if keep_company in self.company_ids else 0)
        self.courier_ids = [None] + [c.id for c in couriers]
        self.courier_choice.SetItems([tr("Svi kuriri")] + [c.name for c in couriers])
        self.courier_choice.SetSelection(self.courier_ids.index(keep_courier) if keep_courier in self.courier_ids else 0)
        self.years = [None] + sorted(years, reverse=True)
        self.year_choice.SetItems([ALL_YEARS] + [str(y) for y in self.years[1:]])
        self.year_choice.SetSelection(self.years.index(keep_year) if keep_year in self.years else 0)
        self.Layout()

    def current_company_id(self) -> int | None:
        i = self.company_choice.GetSelection()
        return self.company_ids[i] if 0 <= i < len(self.company_ids) else None

    def current_year(self) -> int | None:
        i = self.year_choice.GetSelection()
        return self.years[i] if 0 <= i < len(self.years) else None

    def refresh(self, select_ids: list[int] | None = None) -> None:
        if select_ids is None:
            select_ids = self.selected_ids()
        flt = self.current_filter()
        with self.db.session() as s:
            rows = list_rows(s, flt, self.sort_key, self.sort_desc)
            t = totals(s, flt)
            late = (*late_counts(s, flt.company_id), late_claims(s, flt.company_id))
        self.all_rows = rows
        if self.paged and select_ids:  # npr. posle unosa ili izmene: strana na kojoj je ta pošiljka
            index = next((i for i, r in enumerate(rows) if r.id == select_ids[0]), None)
            if index is not None:
                self.page = index // self.page_size()
        self._show_rows(select_ids)
        self._count_text = tr("Pošiljaka: {0}", t.count)
        self._set_status(self._count_text, 0)
        self._set_status(
            tr("Poštarina: {0} RSD, nefakturisano {1}   ·   Otkup: {2} "
               "RSD, neisplaćeno {3}", format_amount(t.postage_sender), format_amount(t.postage_not_invoiced), format_amount(t.cod_total), format_amount(t.cod_unpaid)),
            1,
        )
        self._set_status(weight_status(t), 2)
        self._set_status(late_status(*late), 3)  # za izabranu firmu, bez drugih filtera
        self._set_status(tr("Redosled: {0}", self.sort_text()), 4)

    # --- donja traka -------------------------------------------------------------
    def _set_status(self, text: str, field: int) -> None:
        """Tekst u donjoj traci; svako polje zauzima onoliko mesta koliko mu treba, a prazno i isključeno nijedno."""
        self._status_texts[field] = text
        self._layout_status()

    def _layout_status(self) -> None:
        texts = []
        for key in self.status_order:
            text = self._status_texts[STATUS_KEYS.index(key)]
            # Kratka poruka („Broj je kopiran“) stoji na mestu broja pošiljaka i vidi se i kada je broj isključen.
            message = key == "broj" and text != self._count_text
            texts.append(text if message or key not in self.hidden_status else "")
        widths = [self.status.GetTextExtent(t)[0] + self.FromDIP(22) if t else 0 for t in texts]
        if sum(widths) + self.FromDIP(24) <= self.status.GetClientSize().width:
            fields = [max(w, 1) for w in widths] + [-1]
        else:  # uzak prozor: polja se skraćuju srazmerno (ceo tekst je u oblačiću)
            fields = [-w if w else 1 for w in widths] + [1]
        self.status.SetStatusWidths(fields)
        for i, text in enumerate(texts):
            if self.status.GetStatusText(i) != text:
                self.status.SetStatusText(text, i)

    def _on_status_size(self, event: wx.SizeEvent) -> None:
        event.Skip()
        self._layout_status()

    def show_status_part(self, key: str, show: bool) -> None:
        """Prikaz → Donja traka: uključuje ili isključuje jedan podatak, ili celu traku (`STATUS_ALL`)."""
        self.set_status_layout(self.status_order, (self.hidden_status - {key}) if show else (self.hidden_status | {key}))

    def set_status_layout(self, order: tuple[str, ...], hidden: frozenset[str],
                          locked: bool | None = None) -> None:
        """Redosled, izbor i zaključavanje podataka u donjoj traci (i iz Podešavanja); pamti se."""
        if locked is not None:
            self.status_locked = locked
            self._save_setting(STATUS_LOCK, "1" if locked else "0")
        self.status_order, self.hidden_status = tuple(order), frozenset(hidden)
        self._save_setting(STATUS_ORDER_SETTING, "|".join(self.status_order))
        self._save_setting(STATUS_SETTING, "|".join(sorted(self.hidden_status)))
        self._apply_status_parts()

    def preview_status_order(self, order: tuple[str, ...]) -> None:
        """Redosled dok traje povlačenje; pamti se tek kada se dugme miša pusti."""
        self.status_order = order
        self._layout_status()

    def status_menu(self) -> wx.Menu:
        """Desni klik na donju traku: isto što i Prikaz → Donja traka."""
        menu = wx.Menu()
        self._fill_status_menu(menu, menu)
        return menu

    def _on_status_menu(self, _event) -> None:
        menu = self.status_menu()
        self.status.PopupMenu(menu)
        menu.Destroy()

    def _fill_status_menu(self, menu: wx.Menu, target: wx.EvtHandler) -> dict[str, wx.MenuItem]:
        items = {}
        shown = STATUS_ALL not in self.hidden_status
        for key, label in [(STATUS_ALL, tr("Prikaži donju traku"))] + STATUS_PARTS:
            item = items[key] = menu.AppendCheckItem(wx.ID_ANY, label)
            item.Check(key not in self.hidden_status)
            item.Enable(shown or key == STATUS_ALL)
            target.Bind(wx.EVT_MENU, lambda e, k=key: self.show_status_part(k, e.IsChecked()), item)
        menu.AppendSeparator()
        lock = items[STATUS_LOCK] = menu.AppendCheckItem(wx.ID_ANY, tr("Zaključaj redosled"))
        lock.Check(self.status_locked)
        lock.Enable(shown)
        target.Bind(wx.EVT_MENU, lambda e: self.set_status_layout(self.status_order, self.hidden_status, e.IsChecked()), lock)
        order = menu.Append(wx.ID_ANY, tr("Redosled i izbor…"))
        target.Bind(wx.EVT_MENU, lambda e: self.on_settings("status"), order)
        return items

    def _apply_status_parts(self) -> None:
        for key, item in self.status_items.items():
            item.Check(self.status_locked if key == STATUS_LOCK else key not in self.hidden_status)
        shown = STATUS_ALL not in self.hidden_status
        for key, _label in STATUS_PARTS:
            self.status_items[key].Enable(shown)
        self.status_items[STATUS_LOCK].Enable(shown)
        self.status.SetCursor(wx.NullCursor if self.status_locked else wx.Cursor(wx.CURSOR_HAND))
        if self.status.IsShown() != shown:
            self.status.Show(shown)
            self.SendSizeEvent()
        self._layout_status()

    def sort_text(self) -> str:
        """Po čemu je tabela poređana i kojim smerom, rečima."""
        if self.sort_col < 0:
            return tr("po unosu, najnovije prvo")
        column = COLUMNS[self.sort_col]
        if column.key in ("created_at", "sent_date", "delivered_date"):
            way = tr("od novijih ka starijim") if self.sort_desc else tr("od starijih ka novijim")
        elif column.right:
            way = tr("od većeg ka manjem") if self.sort_desc else tr("od manjeg ka većem")
        elif column.check or column.key.endswith("_status"):
            way = tr("opadajuće") if self.sort_desc else tr("rastuće")
        else:
            way = tr("od Š do A") if self.sort_desc else tr("od A do Š")
        return f"{column.label}, {way}"

    # --- prikaz po stranama ------------------------------------------------------
    def page_size(self) -> int:
        """Koliko pošiljaka staje u tabelu bez pomeranja (menja se sa veličinom prozora)."""
        height = self.grid.GetGridWindow().GetClientSize().height
        row = self.grid.GetDefaultRowSize()
        if height > row and row > 0:
            self._page_size = max(1, height // row)
        return self._page_size

    def page_count(self) -> int:
        return max(1, -(-len(self.all_rows) // self.page_size())) if self.paged else 1

    def go_to_page(self, page: int) -> None:
        self.page = page
        self._show_rows([])

    def set_paged(self, paged: bool, save: bool = True, show: bool = True) -> None:
        """Prikaz po stranama ili sve pošiljke u jednoj tabeli (pomeranjem)."""
        first = self.table.offset + max(self.grid.GetFirstFullyVisibleRow(), 0) if self.table.rows else 0
        selected = self.selected_ids()
        self.paged = paged
        self.pages_item.Check(paged)
        self.pager.Show(paged)
        self._root.Layout()
        if save:
            self._save_setting(PAGES_SETTING, "1" if paged else "")
        if show:
            self.page = first // self.page_size() if paged else 0
            self._show_rows(selected)
            if not paged and self.all_rows:
                self.grid.MakeCellVisible(min(first, len(self.all_rows) - 1), 0)

    def _on_grid_size(self, event: wx.SizeEvent) -> None:
        event.Skip()
        if self.paged:
            wx.CallAfter(self._repaginate)

    def _repaginate(self) -> None:
        """Prozor je promenio veličinu: nova veličina strane, a prva pošiljka sa strane ostaje vidljiva."""
        if not self or not self.paged or not self.all_rows:
            return
        new_size = self.page_size()
        if new_size != self._shown_size:
            self.page = self.table.offset // new_size
            self._show_rows(self.selected_ids())

    def _show_rows(self, select_ids: list[int]) -> None:
        """Tabela prikazuje sve pošiljke ili trenutnu stranu; oznake se vraćaju na pošiljke koje su prikazane."""
        rows, start = self.all_rows, 0
        if self.paged:
            size = self.page_size()
            self.page = min(max(self.page, 0), self.page_count() - 1)
            start = self.page * size
            rows = self.all_rows[start:start + size]
            self._shown_size = size
            self._update_pager(start, len(rows))
        self.table.replace_rows(self.grid, rows, start)
        self.grid.ClearSelection()
        if select_ids:
            positions = {r.id: i for i, r in enumerate(rows)}
            first = None
            for sid in select_ids:
                if sid in positions:
                    self.grid.SelectRow(positions[sid], addToSelected=True)
                    first = positions[sid] if first is None else first
            if first is not None:
                self.grid.SetGridCursor(first, 0)
                self.grid.MakeCellVisible(first, 0)
        elif self.paged and rows:
            self.grid.MakeCellVisible(0, 0)

    def _update_pager(self, start: int, shown: int) -> None:
        total = len(self.all_rows)
        pages = self.page_count()
        span = tr("pošiljke {0}–{1} od {2}", start + 1, start + shown, total) if total else tr("nema pošiljaka")
        self.page_label.SetLabel(tr("Strana {0} od {1}  ·  {2}", self.page + 1, pages, span))
        self.first_button.Enable(self.page > 0)
        self.prev_button.Enable(self.page > 0)
        self.next_button.Enable(self.page < pages - 1)
        self.last_button.Enable(self.page < pages - 1)

    # --- izbor u tabeli --------------------------------------------------------
    def selected_rows(self) -> list[int]:
        rows = set(self.grid.GetSelectedRows())
        for block in self.grid.GetSelectedRowBlocks():
            rows.update(range(block.GetTopRow(), block.GetBottomRow() + 1))
        if not rows and self.grid.GetNumberRows() and self.grid.GetGridCursorRow() >= 0 and self.grid.IsSelection():
            rows.add(self.grid.GetGridCursorRow())
        return sorted(r for r in rows if 0 <= r < len(self.table.rows))

    def selected_ids(self) -> list[int]:
        return [self.table.rows[r].id for r in self.selected_rows()]

    def select_rows(self, rows: list[int]) -> None:
        """Označava redove (koristi se i u testovima)."""
        self.grid.ClearSelection()
        for r in rows:
            self.grid.SelectRow(r, addToSelected=True)
        if rows:
            self.grid.SetGridCursor(rows[0], 0)

    def _need_selection(self, single: bool = False) -> list[int] | None:
        ids = self.selected_ids()
        if not ids:
            wx.MessageBox(tr("Označite pošiljku u tabeli."), APP_NAME, wx.OK | wx.ICON_INFORMATION, self)
            return None
        if single and len(ids) > 1:
            wx.MessageBox(tr("Za ovu radnju označite samo jednu pošiljku."), APP_NAME, wx.OK | wx.ICON_INFORMATION, self)
            return None
        return ids

    # --- akcije nad pošiljkama -------------------------------------------------
    def on_new_shipment(self, _event) -> None:
        with self.db.session() as s:
            has_company = bool(list_companies(s))
        if not has_company:
            wx.MessageBox(tr("Prvo dodajte firmu (Šifarnici → Firme)."), APP_NAME, wx.OK | wx.ICON_INFORMATION, self)
            return
        with ShipmentDialog(self, self.db, self.current_company_id()) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.after_change([dlg.saved_id])

    def on_edit(self, _event) -> None:
        ids = self._need_selection(single=True)
        if not ids:
            return
        from dnevnik.services.shipments import shipment_to_input

        with self.db.session() as s:
            initial = shipment_to_input(s, ids[0])
        with ShipmentDialog(self, self.db, self.current_company_id(), shipment_id=ids[0], initial=initial) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.after_change(ids)

    def on_copy(self, _event) -> None:
        ids = self._need_selection(single=True)
        if not ids:
            return
        with self.db.session() as s:
            initial = copy_input(s, ids[0])
        with ShipmentDialog(self, self.db, self.current_company_id(), initial=initial) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.after_change([dlg.saved_id])

    def on_delete(self, _event) -> None:
        ids = self._need_selection()
        if not ids:
            return
        if len(ids) == 1:
            row = self.table.rows[self.selected_rows()[0]]
            text = (tr("Obrisati pošiljku za „{0}“ od {1}?", row.recipient_name, format_date(row.sent_date or row.created_at.date())))
        else:
            text = tr("Obrisati {0} označenih pošiljaka?", len(ids))
        if not confirm(self, text, tr("Brisanje pošiljke")):
            return
        self.delete(ids)

    def delete(self, ids: list[int]) -> int:
        try:
            with self.db.session() as s:
                count = delete_shipments(s, ids)
        except ValidationError as err:
            show_errors(self, err.errors)
            return 0
        self.after_change([])
        return count

    def on_deleted(self, _event) -> None:
        with DeletedShipmentsDialog(self, self.db, self.current_company_id(),
                                    self.company_choice.GetStringSelection() or ALL_COMPANIES) as dlg:
            dlg.ShowModal()
            restored = dlg.restored
        if restored:
            self.after_change(restored)

    def on_status(self, _event) -> None:
        ids = self._need_selection()
        if not ids:
            return
        with StatusDialog(self, len(ids)) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            pickup, delivery = dlg.chosen_pickup(), dlg.chosen_delivery()
            return_cost, day = dlg.chosen_return_cost(), dlg.chosen_delivered_day()
        self.change_status(ids, pickup, delivery, return_cost, day)

    def change_status(self, ids: list[int], pickup: bool | None, delivery: DeliveryStatus | None,
                      return_cost: str = "", delivered_day: date | None = None) -> None:
        try:
            with self.db.session() as s:
                check_delivered_day(s, ids, delivered_day)  # pre prvog upisa: sve ili ništa
                if pickup is not None:
                    set_picked_up(s, ids, pickup, day=pickup_day(delivered_day))
                if delivery is not None:
                    set_delivery_status(s, ids, delivery, day=delivered_day)
                if return_cost:
                    set_return_cost(s, ids, return_cost)
        except ValidationError as err:
            show_errors(self, err.errors)
            return
        self.refresh(ids)

    def on_courier_pays(self) -> int:
        """Kurir kasni ili je pogrešio: poštarina označenih pošiljaka se ne fakturiše (1.2.9, zahtev vlasnika)."""
        ids = self._need_selection()
        if not ids or not confirm(self, tr(
                "Poštarinu snosi kurir, jer kasni ili je pogrešio (broj pošiljaka: {0})?\n\nIznos ostaje upisan, ali se "
                "ne fakturiše i ne računa u vaš trošak. Vraća se u izmeni pošiljke, polje „Poštarinu plaća“.", len(ids))):
            return 0
        try:
            with self.db.session() as s:
                count = set_courier_pays(s, ids)
        except ValidationError as err:
            show_errors(self, err.errors)
            return 0
        self.refresh(ids)
        return count

    def on_claim(self) -> Path | None:
        """Finansije → Reklamacija kuriru: označene pošiljke čiju poštarinu snosi kurir. Reklamacija se
        zapiše čim je korisnik potvrdi, a PDF može da se sačuva i odštampa odmah ili kasnije (1.2.12, zahtev vlasnika)."""
        from dnevnik.services import claim as claims
        from dnevnik.ui.claims import pdf_name, write_pdf
        from dnevnik.ui.preview import preview_and_save

        ids = self._need_selection()
        if not ids:
            return None
        try:
            with self.db.session() as s:
                detail = claims.claim_detail(s, ids)
                before = claims.already_claimed(s, ids)
        except ValidationError as err:
            show_errors(self, err.errors)
            return None
        text = tr("Zapisati reklamaciju {0} kuriru {1}?\n\nPošiljaka: {2}, traženi iznos: {3} RSD\n\nVideće se u Finansije → "
                  "Reklamacije…, a PDF možete da sačuvate ili odštampate odmah ili kasnije.", detail.number,
                  detail.courier_name, len(detail.lines), format_amount(detail.total))
        if before:
            listed = "\n".join(before[:8] + (["…"] if len(before) > 8 else []))
            text = tr("Ove pošiljke su već reklamirane:\n\n{0}\n\nNapraviti još jednu reklamaciju?", listed) + "\n\n" + text
        if not confirm(self, text):
            return None
        with self.db.session() as s:
            claims.create_claim(s, ids, detail)
        self.refresh(ids)
        self._set_status(tr("Reklamacija {0} je zapisana (Finansije → Reklamacije…).", detail.number), 0)
        path = preview_and_save(self, detail.title, lambda draft, pages: write_pdf(self, detail, draft, pages),
                                pdf_name(detail.courier_name, detail.number),
                                lambda n: self._ask_save_path("PDF (*.pdf)|*.pdf", n))
        if path is not None:
            dialogs.offer_open(self, path, tr("PDF je sačuvan:"), detail.title)
        return path

    def show_claims(self) -> None:
        from dnevnik.ui.claims import ClaimsDialog

        with ClaimsDialog(self, self.db, self.current_company_id(), self.current_year()) as dlg:
            dlg.ShowModal()
            changed = dlg.changed
        if changed:
            self.refresh()

    def set_pickup_selected(self, picked_up: bool) -> None:
        ids = self._need_selection()
        if not ids:
            return
        if len(ids) > 1 and not confirm(
            self, tr("Postaviti „{0}“ za {1} pošiljaka?", PickupStatus.from_bool(picked_up).label, len(ids))
        ):
            return
        self.change_status(ids, picked_up, None)

    def toggle_pickup(self, row: int) -> bool:
        """Klik na kvačicu „Preuzeto“ označava da je kurir preuzeo pošiljku (upisuje se u istoriju). Preuzimanje
        se klikom ne poništava (da se ne desi slučajno; zahtev vlasnika 2026-12-10): ispravlja se kroz Izmenu
        pošiljke ili meni „Čeka kurira“. Vraća True ako je status promenjen."""
        r = self.table.rows[row]
        if r.picked_up:
            wx.MessageBox(tr("Pošiljka je već označena kao preuzeta od kurira.\n\nAko je to greška, ispravite je kroz "
                          "Izmenu pošiljke (dvoklik na red) ili meni Pošiljke → Čeka kurira."),
                          tr("Preuzeto"), wx.OK | wx.ICON_INFORMATION, self)
            return False
        with self.db.session() as s:
            set_picked_up(s, [r.id], True)
            sent_date = s.get(Shipment, r.id).sent_date  # „Kurir preuzeo“ upisuje datum slanja, poništavanje ga briše
        flt = self.current_filter()
        # Red se menja na mestu (bez ponovnog učitavanja tabele), osim ako zbog promene više ne odgovara filteru:
        # filter preuzimanja, ili datum/godina (pošiljka bez datuma slanja se filtrira po datumu unosa).
        if flt.picked_up is None and flt.year is None and flt.date_from is None and flt.date_to is None:
            r.picked_up = True
            r.sent_date = sent_date
            self.grid.ForceRefresh()
        else:
            self.refresh()
        return True

    def on_history(self, _event) -> None:
        ids = self._need_selection(single=True)
        if not ids:
            return
        row = self.table.rows[self.selected_rows()[0]]
        with ShipmentFinanceDialog(self, self.db, row.id,
                                   f"{row.recipient_name}, {format_date(row.sent_date or row.created_at.date())}") as dlg:
            dlg.ShowModal()

    # --- finansije -------------------------------------------------------------
    def on_invoice(self, _event) -> None:
        self.new_document(True)

    def on_payout(self, _event) -> None:
        self.new_document(False)

    def new_document(self, invoice: bool) -> bool:
        """Nova faktura / isplata otkupa za označene pošiljke (ista firma i kurir)."""
        ids = self._need_selection()
        if not ids:
            return False
        try:
            dlg = DocumentDialog(self, self.db, invoice, shipment_ids=ids)
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        with dlg:
            saved = dlg.ShowModal() == wx.ID_OK
        if saved:
            self.refresh(ids)
        return saved

    def show_documents(self, invoice: bool) -> None:
        with DocumentsDialog(self, self.db, invoice, self.current_company_id(), self.current_year()) as dlg:
            dlg.ShowModal()
            changed = dlg.changed
        if changed:
            self.refresh()

    def copy_tracking_numbers(self) -> str:
        numbers = [self.table.rows[r].tracking_number for r in self.selected_rows()]
        text = "\n".join(n for n in numbers if n)
        if not text:
            wx.MessageBox(tr("Označene pošiljke nemaju broj pošiljke."), APP_NAME, wx.OK | wx.ICON_INFORMATION, self)
            return ""
        if not status_check_ui.copy_to_clipboard(text):
            self._set_status(tr("Clipboard je zauzet, broj nije kopiran — pokušajte ponovo."), 0)
            return ""
        self._set_status(tr("Broj pošiljke je kopiran.") if "\n" not in text else tr("Brojevi su kopirani."), 0)
        return text

    # --- praćenje (FAZA 3) ------------------------------------------------------
    def open_tracking_page(self) -> bool:
        """Zvanična stranica kurira za označenu pošiljku; broj pošiljke se kopira u clipboard."""
        ids = self._need_selection(single=True)
        if not ids:
            return False
        with self.db.session() as s:
            items = check_items(s, ids)
        if not items:
            return False
        opened, copied = status_check_ui.open_tracking_page(self, items[0])
        if opened:
            self._set_status(status_check_ui.copied_text(items[0].page_number, copied, items[0].page_prefix), 0)
        return opened

    def on_status_check(self) -> list[int]:
        """Provera statusa označenih pošiljaka na stranicama kurira, jedna po jedna."""
        ids = self._need_selection()
        if not ids:
            return []
        with status_check_ui.StatusCheckDialog(self, self.db, ids) as dlg:
            dlg.ShowModal()
            changed = dlg.changed_ids
            total = len(dlg.items)
        if changed:
            self.refresh(ids)
        # posle osvežavanja (ono upisuje broj pošiljaka u isto polje donje trake)
        self._set_status(status_check_ui.summary_text(len(set(changed)), total), 0)
        return changed

    def on_bulk_check(self) -> list[int]:
        """Pita kurira za sve označene pošiljke odjednom; korisnik potvrđuje predloge (1.2.8)."""
        from dnevnik.ui.bulk_check import BulkCheckDialog

        ids = self._need_selection()
        if not ids:
            return []
        with BulkCheckDialog(self, self.db, ids) as dlg:
            dlg.start()
            dlg.ShowModal()
            changed, total = dlg.changed_ids, dlg.done
        if changed:
            self.refresh(ids)
        self._set_status(status_check_ui.summary_text(len(changed), total), 0)
        return changed

    def on_read_statuses(self) -> list[int]:
        """Pita kurire za sve nezavršene pošiljke izabrane firme (bez drugih filtera) i pokaže samo šta se promenilo
        (1.2.12, zahtev vlasnika). Upisuje se tek što korisnik potvrdi."""
        from dnevnik.services.bulk_check import unfinished_ids
        from dnevnik.ui.bulk_check import BulkCheckDialog

        with self.db.session() as s:
            ids = unfinished_ids(s, self.current_company_id())
        if not ids:
            wx.MessageBox(tr("Nema pošiljaka u toku: sve su isporučene ili vraćene."), APP_NAME,
                          wx.OK | wx.ICON_INFORMATION, self)
            return []
        selected = self.selected_ids()
        with BulkCheckDialog(self, self.db, ids, only_changes=True) as dlg:
            dlg.start()
            dlg.ShowModal()
            changed, total = dlg.changed_ids, dlg.done
        if changed:
            self.refresh(selected)
        self._set_status(status_check_ui.summary_text(len(changed), total), 0)
        return changed

    def show_courier_statuses(self) -> bool:
        """Prozor sa svim statusima označene pošiljke kod kurira (City Express i Post Express, uz upisan pristup)."""
        ids = self._need_selection(single=True)
        if not ids:
            return False
        row = self.table.rows[self.selected_rows()[0]]
        if row.courier_name not in status_check_ui.COURIER_APIS:
            wx.MessageBox(tr("Statuse kod kurira program za sada može da pita samo City Express i Post Express. "
                             "Za kurira {0} koristite „Otvori stranicu za praćenje“.", row.courier_name), APP_NAME,
                          wx.OK | wx.ICON_INFORMATION, self)
            return False
        if not status_check_ui.can_ask_courier(self.db, row.id):
            wx.MessageBox(status_check_ui.missing_access_text(row.courier_name), APP_NAME,
                          wx.OK | wx.ICON_INFORMATION, self)
            return False
        with status_check_ui.CourierStatusDialog(self, self.db, row.id) as dlg:
            dlg.ShowModal()
            saved = dlg.saved
        if saved:
            self.refresh(ids)
            self._set_status(tr("Status pošiljke je upisan po statusima kurira."), 0)
        return True

    def _on_cell_dclick(self, event: gridlib.GridEvent) -> None:
        """Dvoklik na broj pošiljke kurira čiji je pristup upisan otvara statuse kod kurira; inače izmena."""
        row, col = event.GetRow(), event.GetCol()
        if 0 <= row < len(self.table.rows) and 0 <= col < len(COLUMNS) and \
                self._col_key(col) == "tracking_number" and self.table.rows[row].tracking_number and \
                self.table.rows[row].courier_name in status_check_ui.COURIER_APIS and \
                status_check_ui.can_ask_courier(self.db, self.table.rows[row].id):
            self.select_rows([row])
            self.show_courier_statuses()
            return
        self.on_edit(None)

    def on_handover(self) -> list[int]:
        """Pošiljke → Predaja kuriru: zbirno „Kurir preuzeo“ i PDF spisak sa mestom za potpis."""
        from dnevnik.ui.handover import HandoverDialog

        ci = self.courier_choice.GetSelection()
        with HandoverDialog(self, self.db, self.current_company_id(),
                            self.courier_ids[ci] if 0 <= ci < len(self.courier_ids) else None) as dlg:
            if not dlg.companies:
                wx.MessageBox(tr("Nema pošiljaka koje čekaju kurira."), tr("Predaja kuriru"),
                              wx.OK | wx.ICON_INFORMATION, self)
                return []
            dlg.ShowModal()
            handed = dlg.handed_ids
        if handed:
            self.after_change(handed)
            self._set_status(tr("Predato kuriru: {0}", len(handed)), 0)
        return handed

    def after_change(self, select_ids: list[int]) -> None:
        self.reload_choices()
        self.refresh(select_ids)

    # --- šifarnici -------------------------------------------------------------
    def on_companies(self, _event) -> None:
        with CompaniesDialog(self, self.db) as dlg:
            dlg.ShowModal()
        self.reload_choices()
        self.refresh()

    def on_recipients(self, _event) -> None:
        with RecipientsDialog(self, self.db) as dlg:
            dlg.ShowModal()

    def on_settings(self, page: str = "general") -> int:
        from dnevnik.ui.settings import SettingsDialog

        with SettingsDialog(self, self.db) as dlg:
            dlg.select_page(page)
            answer = dlg.ShowModal()
            needs_restart, language_changed = dlg.needs_restart, dlg.language_changed
        if needs_restart:
            self.offer_self_restart(language_changed)
        return answer

    def on_articles(self) -> None:
        from dnevnik.ui.registers import ArticlesDialog

        with ArticlesDialog(self, self.db) as dlg:
            dlg.ShowModal()

    def on_table_import(self, what: str) -> int:
        """Datoteka → Uvoz primalaca / Uvoz artikala (isti prozor kao iz šifarnika)."""
        from dnevnik.ui.table_import import TableImportDialog, article_spec, recipient_spec

        spec = article_spec() if what == "artikli" else recipient_spec()
        with TableImportDialog(self, self.db, spec) as dlg:
            dlg.ShowModal()
            return dlg.imported

    def on_price_list(self) -> None:
        from dnevnik.ui.pricing import PriceListDialog

        with PriceListDialog(self, self.db) as dlg:
            dlg.ShowModal()

    def on_couriers(self, _event) -> None:
        with CouriersDialog(self, self.db) as dlg:
            dlg.ShowModal()
        self.reload_choices()
        self.refresh()

    # --- tabela ----------------------------------------------------------------
    def _on_search_cancel(self, _event) -> None:
        self.search.SetValue("")
        self.refresh()

    def _on_label_press(self, event: gridlib.GridEvent) -> None:
        event.Skip()  # grid tada može da započne prevlačenje kolone
        self._pressed_col = event.GetCol() if event.GetCol() >= 0 else None
        self._col_moved = False

    def _on_col_move(self, event: gridlib.GridEvent) -> None:
        event.Skip()
        self._col_moved = True
        wx.CallAfter(self.save_column_order)  # grid premešta kolonu posle ovog događaja

    def _on_label_release(self, event: wx.MouseEvent) -> None:
        event.Skip()  # grid obrađuje puštanje (i premeštanje) posle ovoga, pa se odluka donosi kasnije
        wx.CallAfter(self._finish_label_click)

    def _finish_label_click(self) -> None:
        col, self._pressed_col = self._pressed_col, None
        if col == SELECT_COL and not self._col_moved:
            self.toggle_all_marks()
        elif col is not None and not self._col_moved:
            self.sort_by_column(col)

    def sort_by_column(self, col: int) -> None:
        """Klik na zaglavlje: rastuće, pa ponovni klik opadajuće."""
        if col < 0 or not COLUMNS[col].key:
            return
        if col == self.sort_col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col, self.sort_desc = col, False
        self.sort_key = COLUMNS[col].key
        self._show_sort()
        self.refresh()

    def reset_sort(self) -> None:
        self.sort_key, self.sort_desc, self.sort_col = "id", True, -1
        self._show_sort()
        self.refresh()

    def _show_sort(self) -> None:
        """Strelica u nazivu kolone po kojoj je poređano (na svim sistemima ista); ▲ raste, ▼ opada."""
        self.table.sort_col, self.table.sort_desc = self.sort_col, self.sort_desc
        if self.sort_col >= 0 and self.grid.IsColShown(self.sort_col):
            dc = wx.ClientDC(self.grid)
            dc.SetFont(self.grid.GetLabelFont())
            need = dc.GetTextExtent(self.table.GetColLabelValue(self.sort_col))[0] + self.FromDIP(12)
            if self.grid.GetColSize(self.sort_col) < need:
                self.grid.SetColSize(self.sort_col, need)
        self.grid.GetGridColLabelWindow().Refresh()

    def _on_label_right_click(self, event: gridlib.GridEvent) -> None:
        """Izbor vidljivih kolona (desni klik na zaglavlje tabele)."""
        menu = wx.Menu()
        for idx in (self.grid.GetColAt(pos) for pos in range(len(COLUMNS))):  # redom kao u tabeli
            col = COLUMNS[idx]
            if idx in (0, SELECT_COL):  # redni broj je uvek vidljiv; kućice su u meniju Prikaz
                continue
            item = menu.AppendCheckItem(wx.ID_ANY, col.label)
            item.Check(self.grid.IsColShown(idx))
            self.Bind(wx.EVT_MENU, lambda e, i=idx: self.set_column_visible(i, e.IsChecked()), item)
        menu.AppendSeparator()
        item = menu.Append(wx.ID_ANY, tr("Podrazumevani redosled kolona"))
        self.Bind(wx.EVT_MENU, lambda e: self.reset_column_order(), item)
        item = menu.Append(wx.ID_ANY, tr("Podrazumevana širina kolona"))
        self.Bind(wx.EVT_MENU, lambda e: self.reset_column_widths(), item)
        self.PopupMenu(menu)
        menu.Destroy()

    def set_column_visible(self, idx: int, visible: bool) -> None:
        if visible:
            self.grid.ShowCol(idx)
        else:
            self.grid.HideCol(idx)
        hidden = [c.label for i, c in enumerate(COLUMNS) if not self.grid.IsColShown(i) and i != SELECT_COL]
        self._save_setting("hidden_columns", "|".join(hidden))

    def _on_cell_click(self, event: gridlib.GridEvent) -> None:
        if event.GetCol() == SELECT_COL:
            self.toggle_row_mark(event.GetRow())
            return
        keep = self._keeps_marks(event)
        if event.GetCol() == PICKED_UP_COL and 0 <= event.GetRow() < len(self.table.rows):
            if not keep:
                self.grid.SelectRow(event.GetRow())
            self.toggle_pickup(event.GetRow())
            return
        if keep:  # slučajan klik pored kućica ne briše više štikliranih pošiljaka; pomera se samo kursor
            if 0 <= event.GetRow() < len(self.table.rows):
                self.grid.SetGridCursor(event.GetRow(), max(event.GetCol(), 0))
            return
        event.Skip()

    def move_cursor(self, key: int) -> None:
        """Strelice, PgUp/PgDn, Home/End uz kućice i 2+ oznake: pomera se kursor, oznake ostaju (zahtev vlasnika)."""
        rows = len(self.table.rows)
        if not rows:
            return
        row = min(max(self.grid.GetGridCursorRow(), 0), rows - 1)
        positions = [p for p in range(len(COLUMNS)) if self.grid.IsColShown(self.grid.GetColAt(p))
                     and self.grid.GetColAt(p) != SELECT_COL] or [0]
        col = self.grid.GetGridCursorCol()
        pos = self.grid.GetColPos(col) if 0 <= col < len(COLUMNS) else positions[0]
        index = min(range(len(positions)), key=lambda i: abs(positions[i] - pos))
        page = max(1, self.grid.GetGridWindow().GetClientSize().height // max(self.grid.GetDefaultRowSize(), 1) - 1)
        up = {wx.WXK_UP, wx.WXK_NUMPAD_UP}
        down = {wx.WXK_DOWN, wx.WXK_NUMPAD_DOWN}
        if key in up:
            row -= 1
        elif key in down:
            row += 1
        elif key in (wx.WXK_PAGEUP, wx.WXK_NUMPAD_PAGEUP):
            row -= page
        elif key in (wx.WXK_PAGEDOWN, wx.WXK_NUMPAD_PAGEDOWN):
            row += page
        elif key in (wx.WXK_LEFT, wx.WXK_NUMPAD_LEFT):
            index -= 1
        elif key in (wx.WXK_RIGHT, wx.WXK_NUMPAD_RIGHT):
            index += 1
        elif key in (wx.WXK_HOME, wx.WXK_NUMPAD_HOME):
            index = 0
        elif key in (wx.WXK_END, wx.WXK_NUMPAD_END):
            index = len(positions) - 1
        row = min(max(row, 0), rows - 1)
        col = self.grid.GetColAt(positions[min(max(index, 0), len(positions) - 1)])
        self.grid.SetGridCursor(row, col)
        self.grid.MakeCellVisible(row, col)

    def _keeps_marks(self, event) -> bool:
        """Uz uključene kućice i bar dve štiklirane pošiljke običan klik na red ne menja oznake (zahtev vlasnika);
        menjaju se kućicom, naslovom „Sve“ ili klikom uz Ctrl/Shift."""
        modifiers = event.ControlDown() or event.ShiftDown()  # na Mac-u ControlDown = taster Cmd
        return self.checkboxes_shown() and not modifiers and len(self.selected_rows()) >= 2

    def _on_cell_right_click(self, event: gridlib.GridEvent) -> None:
        row = event.GetRow()
        if row not in self.selected_rows():
            self.select_rows([row])
        menu = wx.Menu()
        for label, handler in (
            (tr("Izmeni…"), self.on_edit), (tr("Kopiraj pošiljku…"), self.on_copy),
            (tr("Kopiraj broj pošiljke"), lambda e: self.copy_tracking_numbers()),
            (tr("Otvori stranicu za praćenje"), lambda e: self.open_tracking_page()),
            (tr("Provera statusa kod kurira…"), lambda e: self.on_status_check()),
            (tr("Statusi kod kurira…"), lambda e: self.show_courier_statuses()),
            (tr("Proveri označene kod kurira…"), lambda e: self.on_bulk_check()), (None, None),
            (tr("Kurir preuzeo"), lambda e: self.set_pickup_selected(True)),
            (tr("Čeka kurira"), lambda e: self.set_pickup_selected(False)),
            (tr("Promeni status…"), self.on_status), (tr("Istorija pošiljke"), self.on_history), (None, None),
            (tr("Poštarinu snosi kurir…"), lambda e: self.on_courier_pays()),
            (tr("Fakturiši…"), self.on_invoice), (tr("Isplata otkupa…"), self.on_payout), (None, None),
            (tr("Obriši…"), self.on_delete),
        ):
            if label is None:
                menu.AppendSeparator()
            else:
                item = menu.Append(wx.ID_ANY, label)
                self.Bind(wx.EVT_MENU, handler, item)
        self.PopupMenu(menu)
        menu.Destroy()

    def _on_grid_key(self, event: wx.KeyEvent) -> None:
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.on_delete(None)
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.on_edit(None)
        elif event.CmdDown() and key == ord("C"):
            self.copy_tracking_numbers()
        elif key == wx.WXK_SPACE and self.checkboxes_shown() and not event.HasAnyModifiers():
            self.toggle_row_mark(self.grid.GetGridCursorRow())
        elif key in NAV_KEYS and self._keeps_marks(event):
            self.move_cursor(key)
        else:
            event.Skip()

    # --- izvoz i rezervna kopija -----------------------------------------------
    def _report_info(self) -> ReportInfo:
        flt = self.current_filter()
        if flt.date_from or flt.date_to:
            period = f"{format_date(flt.date_from) if flt.date_from else '…'} – " \
                     f"{format_date(flt.date_to) if flt.date_to else '…'}"
            if flt.year:
                period = f"{flt.year}, {period}"
        else:
            period = str(flt.year) if flt.year else ALL_YEARS
        return ReportInfo(
            title=tr("Pregled pošiljaka"),
            company_label=self.company_choice.GetStringSelection() or ALL_COMPANIES,
            period_label=period,
        )

    def _ask_save_path(self, wildcard: str, default_name: str) -> Path | None:
        with wx.FileDialog(self, tr("Sačuvaj kao"), defaultFile=default_name, wildcard=wildcard,
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            return Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None

    def visible_column_keys(self) -> list[str]:
        """Vidljive kolone redom kao u tabeli (bez rednog broja)."""
        return [k for k in self.column_order() if k != "rb" and self.grid.IsColShown(self._index_of(k))]

    @staticmethod
    def _index_of(key: str) -> int:
        return next(i for i, c in enumerate(COLUMNS) if c.ident == key)

    def report_columns(self, kind: str) -> tuple[list[str], list[str]]:
        """(uključene kolone, redosled) za izbor kolona izveštaja. Vrsta pošiljke i težina nisu u tabeli: nude se
        odmah posle otkupa, a u Excel izvozu su podrazumevano uključene."""
        order = []
        for key in self.column_order():
            order.append(key)
            if key == "cod_amount":
                order += EXPORT_ONLY_COLUMNS
        return self.visible_column_keys() + (EXPORT_ONLY_COLUMNS if kind == "xlsx" else []), order

    def _export(self, kind: str) -> None:
        if not self.all_rows:
            wx.MessageBox(tr("Nema pošiljaka za izvoz u trenutnom prikazu."), APP_NAME, wx.OK | wx.ICON_INFORMATION, self)
            return
        # Ponuđene su kolone koje su vidljive u tabeli; mogu se promeniti pre izvoza.
        selected, order = self.report_columns(kind)
        with ColumnsDialog(self, tr("PDF izveštaj — kolone") if kind == "pdf" else tr("Excel izvoz — kolone"),
                           selected, order) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            columns = dlg.chosen()
        stamp = date.today().strftime("%Y%m%d")
        if kind == "pdf":
            path = preview_and_save(self, tr("Pregled pošiljaka"),
                                    lambda draft, pages: self.make_report("pdf", draft, columns, pages),
                                    f"posiljke_{stamp}.pdf", lambda name: self._ask_save_path("PDF (*.pdf)|*.pdf", name))
            if path is not None:
                dialogs.offer_open(self, path, tr("PDF izveštaj je sačuvan:"), APP_NAME)
            return
        path = self._ask_save_path("Excel (*.xlsx)|*.xlsx", f"posiljke_{stamp}.xlsx")
        if path is not None and self.make_report(kind, path, columns):
            dialogs.offer_open(self, path, tr("Excel izvoz je sačuvan:"), APP_NAME)

    def make_report(self, kind: str, path: Path, columns: list[str] | None = None, pages: list | None = None) -> bool:
        flt = self.current_filter()
        try:
            with wx.BusyInfo(tr("Pravim izveštaj...")):
                with self.db.session() as s:
                    t = totals(s, flt)
                if kind == "pdf":
                    export_pdf(self.all_rows, t, self._report_info(), path, columns, pages)
                else:
                    export_xlsx(self.all_rows, t, self._report_info(), path, columns)
        except (OSError, FontNotFoundError) as err:
            wx.MessageBox(tr("Izvoz nije uspeo:\n{0}", err), APP_NAME, wx.OK | wx.ICON_ERROR, self)
            return False
        return True

    def on_export_recipients(self, _event) -> None:
        path = self._ask_save_path("Excel (*.xlsx)|*.xlsx", f"primaoci_{date.today().strftime('%Y%m%d')}.xlsx")
        if path is None:
            return
        try:
            with self.db.session() as s:
                count = export_recipients_xlsx(s, path)
        except OSError as err:
            wx.MessageBox(tr("Izvoz nije uspeo:\n{0}", err), APP_NAME, wx.OK | wx.ICON_ERROR, self)
            return
        dialogs.offer_open(self, path, tr("Izvezeno primalaca: {0}", count), APP_NAME)

    def on_import_template(self, _event) -> None:
        path = self._ask_save_path("Excel (*.xlsx)|*.xlsx", "sablon_uvoz_posiljaka.xlsx")
        if path is None:
            return
        try:
            with self.db.session() as s:
                export_import_template(s, path)
        except OSError as err:
            wx.MessageBox(tr("Šablon nije sačuvan:\n{0}", err), APP_NAME, wx.OK | wx.ICON_ERROR, self)
            return
        dialogs.offer_open(self, path, tr("Šablon je sačuvan:"), APP_NAME)

    def on_import(self, _event) -> None:
        with self.db.session() as s:
            has_company = bool(list_companies(s))
        if not has_company:
            wx.MessageBox(tr("Prvo dodajte firmu (Šifarnici → Firme)."), APP_NAME, wx.OK | wx.ICON_INFORMATION, self)
            return
        with ImportDialog(self, self.db, self.current_company_id()) as dlg:
            dlg.ShowModal()
            imported = dlg.imported
        if imported:
            self.after_change([])

    def on_backup(self, _event) -> None:
        with BackupDialog(self, self.db, self.set_database) as dlg:
            dlg.ShowModal()

    def set_database(self, db: Database) -> None:
        """Posle vraćanja baze iz kopije: prozor radi sa novom (vraćenom) bazom."""
        self.db = db
        for i in range(len(COLUMNS)):
            self.grid.ShowCol(i)  # vidljive kolone i aktivna firma se čitaju iz vraćene baze
        self.reload_choices()
        self._restore_settings()
        self.refresh([])

    def close_with_backup(self) -> bool:
        """Automatska kopija pri zatvaranju (ako je uključena). Vraća False ako korisnik odustane od zatvaranja."""
        try:
            with wx.BusyInfo(tr("Pravim automatsku rezervnu kopiju...")):
                auto_backup(self.db)
        except SecondBackupError as err:
            return confirm(self, tr("Glavna rezervna kopija je napravljena.\n\n{0}\n\nZatvoriti program bez druge "
                                    "kopije?", err), tr("Rezervna kopija"))
        except BackupError as err:
            return confirm(self, tr("Automatska rezervna kopija nije napravljena:\n{0}\n\nZatvoriti program bez "
                                    "kopije?", err), tr("Rezervna kopija"))
        return True

    def _on_close(self, event: wx.CloseEvent) -> None:
        if event.CanVeto() and not self.close_with_backup():
            event.Veto()
            self.launch_after_close = None
            self.restart_after_close = False
            return
        try:
            self.save_window_state()
        except Exception:  # noqa: BLE001 - zatvaranje ne sme da zavisi od pamćenja veličine prozora
            pass
        self.db.close()
        if self.launch_after_close is not None:
            self._launch_new_version(self.launch_after_close)
        elif self.restart_after_close:
            self._restart()
        event.Skip()

    # --- Pomoć: O programu i ažuriranja -----------------------------------------
    launch_after_close: Path | None = None
    popen = staticmethod(subprocess.Popen)  # zamenjivo u testovima

    launch_manual = None  # zamenjivo u testovima (bez otvaranja pregledača)

    def on_manual(self) -> bool:
        return open_manual(self, self.launch_manual)

    def on_changelog(self) -> None:
        with ChangelogDialog(self) as dlg:
            dlg.ShowModal()

    def on_about(self) -> None:
        with AboutDialog(self, self.db) as dlg:
            dlg.ShowModal()

    def on_check_updates(self) -> None:
        """Pomoć → Proveri ažuriranja…: pita GitHub za novu verziju i nudi preuzimanje."""
        info = updates_ui.run_check(self)
        if info is None:
            return
        if not info.available:
            latest = tr(" (poslednja objavljena: {0})", info.latest.version_text) if info.latest else ""
            wx.MessageBox(tr("Imate najnoviju verziju programa: {0}{1}.", __version__, latest), tr("Provera ažuriranja"),
                          wx.OK | wx.ICON_INFORMATION, self)
            return
        with updates_ui.UpdateDialog(self, info, updates_service.can_self_update()) as dlg:
            choice = dlg.ShowModal()
            chosen = dlg.chosen_info()
        self._update_choice(chosen, choice)

    # --- provera ažuriranja pri pokretanju (1.1.5, zahtev vlasnika) -------------------
    STARTUP_CHECK_DELAY_MS = 3000  # posle otvaranja prozora, da ne usporava pokretanje

    def set_auto_update(self, enabled: bool) -> None:
        """Pomoć → Proveravaj ažuriranja pri pokretanju (uključeno od početka)."""
        with self.db.session() as s:
            updates_service.set_auto_check(s, enabled)
        self.auto_update_item.Check(enabled)

    def start_update_check(self) -> bool:
        """Pri pokretanju programa (ne u testovima ni dijagnostici): provera u pozadini, bez čekanja i bez poruke
        kad nema interneta ili nove verzije. Vraća False ako je provera isključena."""
        with self.db.session() as s:
            if not updates_service.auto_check_enabled(s):
                return False
        wx.CallLater(self.STARTUP_CHECK_DELAY_MS, self._begin_update_check)
        return True

    def _begin_update_check(self) -> None:
        import threading

        threading.Thread(target=self._update_check_worker, daemon=True).start()

    def _update_check_worker(self) -> None:
        try:
            info = updates_ui.check_for_update()
        except Exception:  # noqa: BLE001 - nema interneta, GitHub ograničio provere...: bez poruke pri pokretanju
            return
        wx.CallAfter(self.on_startup_update, info)

    def on_startup_update(self, info: updates_service.UpdateInfo) -> str:
        """Rezultat provere pri pokretanju; vraća šta je urađeno (za testove)."""
        if not self or self.IsBeingDeleted():
            return "zatvoren"
        with self.db.session() as s:
            if not updates_service.should_ask_at_startup(s, info):
                return "ne pita"
        if any(isinstance(w, wx.Dialog) and w.IsModal() for w in wx.GetTopLevelWindows()):
            wx.CallLater(5000, self.on_startup_update, info)  # korisnik je u nekom prozoru: pita se posle
            return "kasnije"
        with updates_ui.UpdateDialog(self, info, updates_service.can_self_update(), at_startup=True) as dlg:
            choice = dlg.ShowModal()
            days, auto = dlg.chosen_days(), dlg.auto_check.GetValue()
            chosen = dlg.chosen_info()
        if not auto:
            self.set_auto_update(False)
        if choice == updates_ui.ID_REMIND:
            with self.db.session() as s:
                when = updates_service.remind_later(s, info.latest.version_text, days)
            wx.MessageBox(tr("Program će vas ponovo podsetiti na verziju {0} od {1} (pri pokretanju). "
                             "Ranije je možete preuzeti preko Pomoć → Proveri ažuriranja…", info.latest.version_text, format_date(when)), tr("Nova verzija"), wx.OK | wx.ICON_INFORMATION, self)
            return "podseti"
        if choice in (updates_ui.ID_PAGE, updates_ui.ID_DOWNLOAD):
            self._update_choice(chosen, choice)
            return "ažuriraj"
        return "ne sada"

    def _update_choice(self, info: updates_service.UpdateInfo, choice: int) -> None:
        if choice == updates_ui.ID_PAGE:
            updates_ui.open_release_page(self, info)
        elif choice == updates_ui.ID_DOWNLOAD and info.asset is not None:
            folder = updates_service.installer_dir() if info.installed else updates_service.download_dir()
            path = updates_ui.download_with_progress(self, info.asset, folder)
            if path is not None:
                self.restart_into(path)

    program_path: Path | None = None  # zamenjivo u testovima; inače program koji radi (sys.executable)

    def _old_program(self, new: Path) -> Path | None:
        """Stari .exe koji nova verzija briše, ili None ako je nova preuzeta u drugi folder."""
        exe = Path(self.program_path or sys.executable)
        return exe if updates_service.replaces_program(new, exe) else None

    def restart_into(self, path: Path) -> bool:
        """Nova verzija je preuzeta i proverena: program se sam zatvara (uz automatsku kopiju) i pokreće novu, bez
        dodatnog pitanja (1.2.9, zahtev vlasnika) — korisnik je već izabrao „Preuzmi i …“ i tu piše šta sledi."""
        self.launch_after_close = path
        if self.Close():
            return True
        # Kopija nije uspela, a korisnik nije hteo da zatvori program bez nje.
        what = (tr("Novu verziju možete instalirati kasnije pokretanjem fajla:\n{0}", path)
                if updates_service.is_installer(path) else tr("Novu verziju možete pokrenuti kasnije:\n{0}", path))
        wx.MessageBox(what, tr("Nova verzija"), wx.OK | wx.ICON_INFORMATION, self)
        return False

    def _launch_new_version(self, path: Path) -> bool:
        """Posle zatvaranja baze — dve verzije programa nikad ne rade nad bazom u isto vreme."""
        command, kwargs = updates_service.launch_command(path, remove_old=self._old_program(path))
        try:
            self.popen(command, **kwargs)
            return True
        except OSError as err:
            what = tr("Instalacija nove verzije") if updates_service.is_installer(path) else tr("Nova verzija")
            wx.MessageBox(tr("{0} nije mogla da se pokrene:\n{1}\n{2}\n\nPokrenite je ručno.", what, path, err),
                          tr("Nova verzija"), wx.OK | wx.ICON_WARNING, self)
            return False
