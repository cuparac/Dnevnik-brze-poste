"""Podešavanja programa na jednom mestu (1.1.5, zahtev vlasnika): izgled i prikaz, automatska rezervna kopija,
provera ažuriranja. Ista podešavanja ostaju dostupna i iz menija (Datoteka → Izgled, Prikaz, Pomoć) i iz prozora
Rezervne kopije — sve se čuva na istom mestu, pa je svuda isto.

Izmene važe tek posle „Sačuvaj“. Zatvaranje sa nesačuvanim izmenama pita: Sačuvaj / Ne čuvaj / Vrati se.
„Vrati podrazumevana podešavanja“ samo popuni prozor podrazumevanim vrednostima; čuvaju se tek na „Sačuvaj“.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import wx

from dnevnik import i18n
from dnevnik.dates import format_date
from dnevnik.i18n import LANGUAGE_SETTING, LANGUAGES, SERBIAN, tr
from dnevnik.services import cityexpress_api, postexpress_api, updates
from dnevnik.services.backup import DEFAULT_KEEP, AutoSettings, BackupError, auto_settings, default_auto_folder
from dnevnik.services.backup import save_auto_settings
from dnevnik.services.companies import list_companies
from dnevnik.services.courier_api import access_key
from dnevnik.services.settings import get_setting, set_setting
from dnevnik.services.shipments import (DEFAULT_CLAIM_DAYS, DEFAULT_COD_LATE_DAYS, DEFAULT_LATE_DAYS, MAX_LATE_DAYS,
                                        claim_limit, late_limits, save_claim_limit, save_late_limits)
from dnevnik.ui import appearance, dialogs
from dnevnik.ui.backup import FolderField
from dnevnik.ui.status_bar import STATUS_KEYS, StatusPartsEditor
from dnevnik.ui.widgets import screen_area

LANGUAGE_CODES = [code for code, _name in LANGUAGES]
SAVE, DISCARD, BACK = "sačuvaj", "ne čuvaj", "vrati se"


@dataclass(frozen=True)
class Values:
    appearance: str
    checkboxes: bool
    paged: bool
    backup_enabled: bool
    backup_folder: str
    backup_keep: int
    update_check: bool
    clear_reminder: bool = False
    language: str = SERBIAN
    late_days: int = DEFAULT_LATE_DAYS
    cod_late_days: int = DEFAULT_COD_LATE_DAYS
    second_enabled: bool = False
    second_folder: str = ""
    api_access: dict[str, str] = field(default_factory=dict)  # ime podešavanja (po firmi) → vrednost
    claim_days: int = DEFAULT_CLAIM_DAYS
    status_order: tuple[str, ...] = STATUS_KEYS  # donja traka: redosled i šta je isključeno
    status_hidden: frozenset[str] = frozenset()
    status_locked: bool = False


def default_values(db_path: Path) -> Values:
    return Values(appearance.default_appearance(), False, False, True, str(default_auto_folder(db_path)),
                  DEFAULT_KEEP, True, clear_reminder=True)


class SettingsDialog(wx.Dialog):
    """`frame` je glavni prozor: preko njega se podešavanja primenjuju (meniji ostaju usklađeni)."""

    def __init__(self, frame, db):
        super().__init__(frame, title=tr("Podešavanja"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.frame = frame
        self.db = db
        self.needs_restart = self.language_changed = False

        # Kartice (1.2.5, zahtev vlasnika): prozor ostaje mali i na manjem ekranu; dugmad su uvek vidljiva.
        self.book = wx.Notebook(self)
        tabs = {name: wx.Panel(self.book) for name in ("general", "status", "backup", "couriers", "updates")}

        # Opšte
        general = wx.StaticBoxSizer(wx.VERTICAL, tabs["general"], tr("Izgled i prikaz"))
        gb = general.GetStaticBox()
        self.look = wx.Choice(gb, choices=[label for _v, label in appearance.CHOICES])
        self.look.SetMinSize((self.FromDIP(300), -1))  # ceo naziv „Sistemski (kao operativni sistem)“
        look_row = wx.BoxSizer(wx.HORIZONTAL)
        look_row.Add(wx.StaticText(gb, label=tr("Izgled:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        look_row.Add(self.look, 0)
        if sys.platform == "win32":
            look_row.Add(wx.StaticText(gb, label=tr("(program se ponovo pokreće)")), 0,
                         wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8)
        self.language = wx.Choice(gb, choices=[name for _code, name in LANGUAGES])
        language_row = wx.BoxSizer(wx.HORIZONTAL)
        language_row.Add(wx.StaticText(gb, label="Jezik / Language:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        language_row.Add(self.language, 0)
        language_row.Add(wx.StaticText(gb, label=tr("(program se ponovo pokreće)")), 0,
                         wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8)
        self.checkboxes = wx.CheckBox(gb, label=tr("Kućice za označavanje redova u tabeli pošiljaka"))
        self.paged = wx.CheckBox(gb, label=tr("Prikaz pošiljaka po stranama (umesto jedne duge tabele)"))
        general.Add(language_row, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        general.Add(look_row, 0, wx.ALL, 8)
        general.Add(self.checkboxes, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        general.Add(self.paged, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Rokovi (pregledi „Kasne sa isporukom“ i „Otkup kasni“)
        limits = wx.StaticBoxSizer(wx.VERTICAL, tabs["general"], tr("Rokovi"))
        lb = limits.GetStaticBox()
        self.late_days = wx.SpinCtrl(lb, min=1, max=MAX_LATE_DAYS, initial=DEFAULT_LATE_DAYS)
        self.cod_late_days = wx.SpinCtrl(lb, min=1, max=MAX_LATE_DAYS, initial=DEFAULT_COD_LATE_DAYS)
        self.claim_days = wx.SpinCtrl(lb, min=1, max=MAX_LATE_DAYS, initial=DEFAULT_CLAIM_DAYS)
        limit_grid = wx.FlexGridSizer(cols=3, vgap=6, hgap=8)
        for label, field, unit in (
                (tr("Pošiljka kasni ako nije isporučena posle:"), self.late_days, tr("dana od slanja")),
                (tr("Otkup kasni ako nije isplaćen posle:"), self.cod_late_days, tr("dana od isporuke")),
                (tr("Reklamacija kasni ako nema odgovora posle:"), self.claim_days, tr("dana od reklamacije"))):
            for ctrl in (wx.StaticText(lb, label=label), field, wx.StaticText(lb, label=unit)):
                limit_grid.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL)
        limits.Add(limit_grid, 0, wx.ALL, 8)

        # Donja traka glavnog prozora (1.2.12, zahtev vlasnika)
        status = wx.StaticBoxSizer(wx.VERTICAL, tabs["status"], tr("Podaci u donjoj traci"))
        self.status_parts = StatusPartsEditor(status.GetStaticBox())
        status.Add(self.status_parts.sizer, 0, wx.EXPAND | wx.ALL, 8)

        # Rezervne kopije
        backup = wx.StaticBoxSizer(wx.VERTICAL, tabs["backup"], tr("Automatska rezervna kopija"))
        bb = backup.GetStaticBox()
        self.backup_enabled = wx.CheckBox(bb, label=tr("Napravi kopiju pri svakom zatvaranju programa"))
        self.backup_folder = FolderField(bb, tr("Folder za automatske kopije"))
        self.backup_keep = wx.SpinCtrl(bb, min=1, max=100, initial=DEFAULT_KEEP)
        grid = wx.FlexGridSizer(cols=2, vgap=6, hgap=10)
        grid.AddGrowableCol(1, 1)
        grid.Add(wx.StaticText(bb, label=tr("Folder:")), 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self.backup_folder, 1, wx.EXPAND)
        grid.Add(wx.StaticText(bb, label=tr("Čuvaj poslednjih:")), 0, wx.ALIGN_CENTER_VERTICAL)
        keep_row = wx.BoxSizer(wx.HORIZONTAL)
        keep_row.Add(self.backup_keep, 0, wx.RIGHT, 6)
        keep_row.Add(wx.StaticText(bb, label=tr("kopija, i po jednu za 7 dana i 4 nedelje")), 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(keep_row)
        backup.Add(self.backup_enabled, 0, wx.ALL, 8)
        backup.Add(grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        # Druga kopija (1.2.3, zahtev vlasnika): opciono, npr. USB ili drugi disk.
        self.second_enabled = wx.CheckBox(bb, label=tr("Napravi i drugu kopiju na drugom mestu (USB ili drugi disk)"))
        self.second_folder = FolderField(bb, tr("Folder za drugu kopiju"))
        second_row = wx.BoxSizer(wx.HORIZONTAL)
        second_row.Add(wx.StaticText(bb, label=tr("Folder:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        second_row.Add(self.second_folder, 1, wx.EXPAND)
        backup.Add(self.second_enabled, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        backup.Add(second_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        for check in (self.backup_enabled, self.second_enabled):
            check.Bind(wx.EVT_CHECKBOX, lambda e: self._update_second())

        # Ažuriranja
        upd = wx.StaticBoxSizer(wx.VERTICAL, tabs["updates"], tr("Ažuriranja"))
        ub = upd.GetStaticBox()
        self.update_check = wx.CheckBox(ub, label=tr("Pri svakom pokretanju proveri da li postoji nova verzija"))
        self.reminder_label = wx.StaticText(ub, label="")
        self.clear_reminder_btn = wx.Button(ub, label=tr("Poništi podsećanje"))
        self.clear_reminder_btn.Bind(wx.EVT_BUTTON, lambda e: self._clear_reminder())
        self.clear_pending = False
        reminder_row = wx.BoxSizer(wx.HORIZONTAL)
        reminder_row.Add(self.reminder_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        reminder_row.Add(self.clear_reminder_btn, 0)
        upd.Add(self.update_check, 0, wx.ALL, 8)
        upd.Add(reminder_row, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        upd.Add(wx.StaticText(ub, label=tr("Ručna provera je uvek u meniju Pomoć → Proveri ažuriranja…")), 0,
                wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Provera statusa preko API-ja kurira (1.2.5; izbor kurira 1.2.7, zahtev vlasnika): pristup dobija korisnik
        # od kurira, uz ugovor sa njim. Čuva se posebno za svakog; prikazana su polja izabranog kurira.
        api = wx.StaticBoxSizer(wx.VERTICAL, tabs["couriers"], tr("Provera statusa preko kurira"))
        ab = api.GetStaticBox()
        self.api_courier = wx.Choice(ab, choices=[cityexpress_api.COURIER_NAME, postexpress_api.COURIER_NAME])
        self.api_courier.SetMinSize(self.FromDIP(wx.Size(150, -1)))  # na Mac-u je „Post Express“ bio odsečen
        self.api_courier.SetSelection(0)
        self.api_courier.Bind(wx.EVT_CHOICE, lambda e: self._show_api_courier())
        self.api_state = wx.StaticText(ab)
        choice_row = wx.BoxSizer(wx.HORIZONTAL)
        choice_row.Add(wx.StaticText(ab, label=tr("Kurir:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        choice_row.Add(self.api_courier, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        choice_row.Add(self.api_state, 1, wx.ALIGN_CENTER_VERTICAL)
        # Kurir daje pristup na ugovor firme, pa svaka firma može da ima svoj (1.2.8); bez njega važi zajednički.
        self.api_companies: list[int | None] = [None]
        self.api_company = wx.Choice(ab)
        self.api_company.Bind(wx.EVT_CHOICE, lambda e: self._show_api_courier())
        self.api_company_row = wx.BoxSizer(wx.HORIZONTAL)
        self.api_company_row.Add(wx.StaticText(ab, label=tr("Firma:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        self.api_company_row.Add(self.api_company, 1, wx.ALIGN_CENTER_VERTICAL)
        api.Add(self.api_company_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)
        api.Add(choice_row, 0, wx.EXPAND | wx.ALL, 8)
        self.city_express_key = wx.TextCtrl(ab)
        self.city_express_key.SetHint(tr("ključ koji ste dobili od City Express-a"))
        key_row = wx.BoxSizer(wx.HORIZONTAL)
        key_row.Add(wx.StaticText(ab, label=tr("API ključ za City Express:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        key_row.Add(self.city_express_key, 1, wx.EXPAND)
        ce_sizer = wx.BoxSizer(wx.VERTICAL)
        ce_sizer.Add(key_row, 0, wx.EXPAND | wx.BOTTOM, 8)
        ce_sizer.Add(wx.StaticText(ab, label=tr("Ključ daje City Express svojim korisnicima (uz ugovor).")))

        self.post_express_user = wx.TextCtrl(ab)
        self.post_express_password = wx.TextCtrl(ab, style=wx.TE_PASSWORD)
        grid = wx.FlexGridSizer(cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1)
        for label, ctrl in ((tr("Korisničko ime:"), self.post_express_user),
                            (tr("Lozinka:"), self.post_express_password)):
            grid.Add(wx.StaticText(ab, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            grid.Add(ctrl, 1, wx.EXPAND)
        pe_sizer = wx.BoxSizer(wx.VERTICAL)
        pe_sizer.Add(grid, 0, wx.EXPAND | wx.BOTTOM, 8)
        pe_sizer.Add(wx.StaticText(ab, label=tr(
            "Pristup daje Pošta Srbije firmama sa ugovorom (b2b@posta.rs). Provera je napravljena po njihovoj\n"
            "dokumentaciji, ali još nije isprobana sa pravim nalogom.")))
        # Bez posebnih panela: na Mac-u bi imali belu podlogu unutar okvira.
        self.api_pages = {cityexpress_api.COURIER_NAME: ce_sizer, postexpress_api.COURIER_NAME: pe_sizer}
        height = max(p.GetMinSize().height for p in self.api_pages.values())  # izbor kurira ne pomera ostatak
        self.api_fields = {
            cityexpress_api.COURIER_NAME: {cityexpress_api.KEY_SETTING: self.city_express_key},
            postexpress_api.COURIER_NAME: {postexpress_api.USER_SETTING: self.post_express_user,
                                           postexpress_api.PASSWORD_SETTING: self.post_express_password}}
        self.api_access: dict[str, str] = {}
        for fields in self.api_fields.values():
            for setting, ctrl in fields.items():
                ctrl.Bind(wx.EVT_TEXT, lambda e, setting=setting: (e.Skip(), self._api_typed(setting, e.GetString())))
        for page in self.api_pages.values():
            page.SetMinSize(wx.Size(-1, height))
            api.Add(page, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        api.Add(wx.StaticText(ab, label=tr(
            "Program pita kurira samo kada vi to zatražite. Podaci se čuvaju posebno za svakog kurira i firmu, u bazi\n"
            "na ovom računaru (i u rezervnim kopijama), nešifrovani. Bez njih provera ide preko stranice kurira.")),
            0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Dugmad
        self.defaults_btn = wx.Button(self, label=tr("Vrati podrazumevana podešavanja"))
        self.defaults_btn.Bind(wx.EVT_BUTTON, lambda e: self.reset_defaults())
        self.save_btn = wx.Button(self, wx.ID_OK, tr("Sačuvaj"))
        self.save_btn.SetDefault()
        self.save_btn.Bind(wx.EVT_BUTTON, lambda e: self.on_save())
        cancel = wx.Button(self, wx.ID_CANCEL, tr("Otkaži"))
        cancel.Bind(wx.EVT_BUTTON, lambda e: self.on_cancel())
        self.SetEscapeId(wx.ID_CANCEL)
        self.Bind(wx.EVT_CLOSE, lambda e: self.on_cancel())
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.Add(self.defaults_btn, 0)
        buttons.AddStretchSpacer()
        buttons.Add(self.save_btn, 0, wx.RIGHT, 6)
        buttons.Add(cancel, 0)

        for name, title, boxes in (("general", tr("Opšte"), (general, limits)),
                                   ("status", tr("Donja traka"), (status,)),
                                   ("backup", tr("Rezervne kopije"), (backup,)),
                                   ("couriers", tr("API"), (api,)),
                                   ("updates", tr("Ažuriranja"), (upd,))):
            column = wx.BoxSizer(wx.VERTICAL)
            for box in boxes:
                column.Add(box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
            column.AddSpacer(12)
            tabs[name].SetSizer(column)
            self.book.AddPage(tabs[name], title)
        self.tabs = tabs
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.book, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.saved = self.load()
        self.show(self.saved)
        area = screen_area(frame)
        self.Fit()
        width = min(max(self.GetSize().width, self.FromDIP(620)), area.width - 20)
        self.SetSize((width, min(self.GetSize().height, area.height - 20)))
        self.SetMinSize(self.GetSize())
        self.CentreOnParent()

    def select_page(self, name: str) -> None:
        self.book.SetSelection(self.book.FindPage(self.tabs[name]))

    # --- vrednosti -----------------------------------------------------------------------
    def load(self) -> Values:
        with self.db.session() as s:
            look = appearance.saved_appearance(s)
            cfg = auto_settings(s, self.db.path)
            update_check = updates.auto_check_enabled(s)
            language = get_setting(s, LANGUAGE_SETTING)
            late_days, cod_late_days = late_limits(s)
            claim_days = claim_limit(s)
            companies = [(c.id, c.name, c.is_archived) for c in list_companies(s, include_archived=True)]
            settings = [setting for fields in self.api_fields.values() for setting in fields]
            api_access = {}
            for company_id in (None, *(c[0] for c in companies)):
                for setting in settings:
                    key = access_key(setting, company_id)
                    if value := get_setting(s, key):
                        api_access[key] = value
        self._load_api_companies(companies, api_access)
        return Values(look, self.frame.checkboxes_shown(), self.frame.paged, cfg.enabled, str(cfg.folder),
                      cfg.keep, update_check, language=language if language in LANGUAGE_CODES else SERBIAN,
                      late_days=late_days, cod_late_days=cod_late_days, second_enabled=cfg.second_enabled,
                      second_folder=str(cfg.second_folder or ""), api_access=api_access, claim_days=claim_days,
                      status_order=self.frame.status_order, status_hidden=self.frame.hidden_status,
                      status_locked=self.frame.status_locked)

    def show(self, v: Values) -> None:
        self.language.SetSelection(LANGUAGE_CODES.index(v.language))
        self.look.SetSelection(appearance.VALUES.index(v.appearance))
        self.checkboxes.SetValue(v.checkboxes)
        self.paged.SetValue(v.paged)
        self.backup_enabled.SetValue(v.backup_enabled)
        self.backup_folder.SetPath(v.backup_folder)
        self.backup_keep.SetValue(v.backup_keep)
        self.update_check.SetValue(v.update_check)
        self.late_days.SetValue(v.late_days)
        self.cod_late_days.SetValue(v.cod_late_days)
        self.claim_days.SetValue(v.claim_days)
        self.status_parts.show(v.status_order, v.status_hidden, v.status_locked)
        self.second_enabled.SetValue(v.second_enabled)
        self.second_folder.SetPath(v.second_folder)
        self.api_access = dict(v.api_access)
        self._show_api_courier()
        self._update_second()
        self.clear_pending = v.clear_reminder
        self._show_reminder()

    def values(self) -> Values:
        return Values(appearance.VALUES[self.look.GetSelection()], self.checkboxes.GetValue(), self.paged.GetValue(),
                      self.backup_enabled.GetValue(), self.backup_folder.GetPath().strip(),
                      self.backup_keep.GetValue(), self.update_check.GetValue(), self.clear_pending,
                      LANGUAGE_CODES[self.language.GetSelection()], self.late_days.GetValue(),
                      self.cod_late_days.GetValue(), self.second_enabled.GetValue(),
                      self.second_folder.GetPath().strip(), dict(self.api_access), self.claim_days.GetValue(),
                      self.status_parts.order, self.status_parts.hidden(), self.status_parts.locked.GetValue())

    def _load_api_companies(self, companies: list[tuple[int, str, bool]], access: dict[str, str]) -> None:
        """Izbor firme: zajednički pristup i aktivne firme (arhivirana samo ako ima svoj pristup). Uz jednu firmu bez
        posebnog pristupa izbor se ne prikazuje, jer nema šta da se bira."""
        own = {int(key.rpartition(":")[2]) for key in access if ":" in key}
        shown = [(i, name) for i, name, archived in companies if not archived or i in own]
        before = self._api_company_id() if self.api_company.GetCount() else None
        self.api_companies = [None, *(i for i, _name in shown)]
        self.api_company.Set([tr("Sve firme (zajednički pristup)"), *(name for _i, name in shown)])
        self.api_company.SetSelection(self.api_companies.index(before) if before in self.api_companies else 0)
        self.api_company_row.ShowItems(len(shown) > 1 or bool(own))

    def _api_company_id(self) -> int | None:
        return self.api_companies[max(self.api_company.GetSelection(), 0)]

    def _api_typed(self, setting: str, text: str) -> None:
        """Uneto se pamti za izabranu firmu, a u bazu ide na „Sačuvaj“."""
        key = access_key(setting, self._api_company_id())
        value = text if setting == postexpress_api.PASSWORD_SETTING else text.strip()
        if value:
            self.api_access[key] = value
        else:
            self.api_access.pop(key, None)
        self._show_api_state()

    def _has_access(self, courier: str, company_id: int | None) -> bool:
        return all(self.api_access.get(access_key(setting, company_id)) for setting in self.api_fields[courier])

    def _show_api_courier(self) -> None:
        for fields in self.api_fields.values():
            for setting, ctrl in fields.items():
                ctrl.ChangeValue(self.api_access.get(access_key(setting, self._api_company_id()), ""))
        for name, page in self.api_pages.items():
            page.ShowItems(name == self.api_courier.GetStringSelection())
        self._show_api_state()
        self.tabs["couriers"].Layout()

    def _show_api_state(self) -> None:
        """Za izabranog kurira: da li je pristup upisan (pre „Sačuvaj“ prema onome što je u poljima)."""
        courier = self.api_courier.GetStringSelection()
        if self._has_access(courier, self._api_company_id()):
            text = tr("Pristup je upisan.")
        elif self._has_access(courier, None):
            text = tr("Koristi se zajednički pristup.")
        else:
            text = tr("Pristup nije upisan.")
        self.api_state.SetLabel(text)

    def _update_second(self) -> None:
        """Druga kopija se pravi zajedno sa automatskom, pa zavisi od nje."""
        auto = self.backup_enabled.GetValue()
        self.second_enabled.Enable(auto)
        self.second_folder.Enable(auto and self.second_enabled.GetValue())

    def is_dirty(self) -> bool:
        current = self.values()
        if not self._reminder():
            current = replace(current, clear_reminder=False)  # nema podsećanja: nema šta da se poništi
        return current != self.saved

    def _reminder(self):
        with self.db.session() as s:
            return updates.reminder(s)

    def _show_reminder(self) -> None:
        active = self._reminder()
        if active and not self.clear_pending:
            version, after = active
            self.reminder_label.SetLabel(tr("Podsećanje: za verziju {0} program ponovo pita od {1}", version, format_date(after)))
        elif active:
            self.reminder_label.SetLabel(tr("Podsećanje će biti poništeno (pita se pri sledećem pokretanju)."))
        else:
            self.reminder_label.SetLabel(tr("Nema odloženog podsećanja."))
        self.clear_reminder_btn.Enable(bool(active) and not self.clear_pending)
        self.tabs["updates"].Layout()

    def _clear_reminder(self) -> None:
        self.clear_pending = True
        self._show_reminder()

    def reset_defaults(self) -> None:
        """Popuni prozor podrazumevanim vrednostima (čuvaju se tek na „Sačuvaj“); izabrani jezik i pristup
        kuririma ostaju (nisu podešavanje izgleda, nego podaci dobijeni od kurira)."""
        current = self.values()
        self.show(replace(default_values(self.db.path), language=current.language,
                          api_access=current.api_access))

    # --- čuvanje i zatvaranje ------------------------------------------------------------
    def save(self) -> bool:
        v = self.values()
        if not v.backup_folder:
            dialogs.show_errors(self, [tr("Izaberite folder za automatske rezervne kopije.")])
            return False
        # Postojanje foldera se proverava samo kad se druga kopija menja: ostala podešavanja mogu i bez USB-a.
        second = (v.second_enabled, v.second_folder)
        if v.second_enabled and v.second_folder and second != (self.saved.second_enabled, self.saved.second_folder) \
                and not Path(v.second_folder).is_dir():
            dialogs.show_errors(self, [tr("Folder za drugu kopiju ne postoji (da li je USB priključen?): {0}",
                                          v.second_folder)])
            return False
        incomplete = [i for i in self.api_companies if len({
            bool(v.api_access.get(access_key(setting, i)))
            for setting in (postexpress_api.USER_SETTING, postexpress_api.PASSWORD_SETTING)}) > 1]
        if incomplete:
            self.api_company.SetSelection(self.api_companies.index(incomplete[0]))
            self.select_page("couriers")  # pokaži polja na koja se greška odnosi
            self.api_courier.SetStringSelection(postexpress_api.COURIER_NAME)
            self._show_api_courier()
            dialogs.show_errors(self, [tr("Za Post Express upišite i korisničko ime i lozinku (ili oba polja ostavite "
                                          "prazna).")])
            return False
        try:
            with self.db.session() as s:
                save_auto_settings(s, AutoSettings(v.backup_enabled, Path(v.backup_folder), v.backup_keep,
                                                   v.second_enabled,
                                                   Path(v.second_folder) if v.second_folder else None))
                save_late_limits(s, v.late_days, v.cod_late_days)
                save_claim_limit(s, v.claim_days)
                if v.clear_reminder:
                    updates.clear_reminder(s)
                if v.language != self.saved.language:
                    set_setting(s, LANGUAGE_SETTING, v.language)
                for key in sorted({*v.api_access, *self.saved.api_access}):
                    if v.api_access.get(key) != self.saved.api_access.get(key):
                        set_setting(s, key, v.api_access.get(key))
        except BackupError as err:
            dialogs.show_errors(self, [str(err)])
            return False
        if v.checkboxes != self.frame.checkboxes_shown():
            self.frame.set_checkboxes(v.checkboxes)
        if v.paged != self.frame.paged:
            self.frame.set_paged(v.paged)
        if ((v.status_order, v.status_hidden, v.status_locked)
                != (self.frame.status_order, self.frame.hidden_status, self.frame.status_locked)):
            self.frame.set_status_layout(v.status_order, v.status_hidden, v.status_locked)
        self.frame.set_auto_update(v.update_check)
        if ((v.late_days, v.cod_late_days, v.claim_days)
                != (self.saved.late_days, self.saved.cod_late_days, self.saved.claim_days)):
            self.frame.refresh()
        # Glavni prozor posle zatvaranja ovog ponudi ponovno pokretanje (jezik; na Windows-u i izgled).
        self.language_changed = v.language != self.saved.language and v.language != i18n.language()
        look = self.frame.set_appearance(v.appearance, ask=False)
        self.needs_restart = self.language_changed or look != appearance.APPLIED
        self.saved = self.load()
        return True

    def _close(self, code: int) -> None:
        if self.IsModal():
            self.EndModal(code)
        else:
            self.SetReturnCode(code)
            self.Hide()

    def on_save(self) -> None:
        if self.save():
            self._close(wx.ID_OK)

    def ask_unsaved(self) -> str:
        """Pitanje pri zatvaranju sa nesačuvanim izmenama (zamenjivo u testovima)."""
        dlg = wx.MessageDialog(self, tr("Izmene podešavanja nisu sačuvane. Sačuvati ih?"), tr("Podešavanja"),
                               wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
        dlg.SetYesNoCancelLabels(tr("Sačuvaj"), tr("Ne čuvaj"), tr("Vrati se"))
        answer = dlg.ShowModal()
        dlg.Destroy()
        return {wx.ID_YES: SAVE, wx.ID_NO: DISCARD}.get(answer, BACK)

    def on_cancel(self) -> str:
        """Otkaži, X ili Esc: bez izmena se zatvara odmah, inače pita."""
        if not self.is_dirty():
            self._close(wx.ID_CANCEL)
            return DISCARD
        answer = self.ask_unsaved()
        if answer == SAVE:
            if not self.save():
                return BACK
            self._close(wx.ID_OK)
        elif answer == DISCARD:
            self._close(wx.ID_CANCEL)
        return answer
