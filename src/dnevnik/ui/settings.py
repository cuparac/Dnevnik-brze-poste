"""Podešavanja programa na jednom mestu (1.1.5, zahtev vlasnika): izgled i prikaz, automatska rezervna kopija,
provera ažuriranja. Ista podešavanja ostaju dostupna i iz menija (Datoteka → Izgled, Prikaz, Pomoć) i iz prozora
Rezervne kopije — sve se čuva na istom mestu, pa je svuda isto.

Izmene važe tek posle „Sačuvaj“. Zatvaranje sa nesačuvanim izmenama pita: Sačuvaj / Ne čuvaj / Vrati se.
„Vrati podrazumevana podešavanja“ samo popuni prozor podrazumevanim vrednostima; čuvaju se tek na „Sačuvaj“.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path

import wx

from dnevnik import i18n
from dnevnik.dates import format_date
from dnevnik.i18n import LANGUAGE_SETTING, LANGUAGES, SERBIAN, tr
from dnevnik.services import updates
from dnevnik.services.backup import DEFAULT_KEEP, AutoSettings, BackupError, auto_settings, default_auto_folder
from dnevnik.services.backup import save_auto_settings
from dnevnik.services.settings import get_setting, set_setting
from dnevnik.services.shipments import (DEFAULT_COD_LATE_DAYS, DEFAULT_LATE_DAYS, MAX_LATE_DAYS, late_limits,
                                        save_late_limits)
from dnevnik.ui import appearance, dialogs
from dnevnik.ui.backup import FolderField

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

        # Opšte
        general = wx.StaticBoxSizer(wx.VERTICAL, self, tr("Izgled i prikaz"))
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
        limits = wx.StaticBoxSizer(wx.VERTICAL, self, tr("Rokovi"))
        lb = limits.GetStaticBox()
        self.late_days = wx.SpinCtrl(lb, min=1, max=MAX_LATE_DAYS, initial=DEFAULT_LATE_DAYS)
        self.cod_late_days = wx.SpinCtrl(lb, min=1, max=MAX_LATE_DAYS, initial=DEFAULT_COD_LATE_DAYS)
        limit_grid = wx.FlexGridSizer(cols=3, vgap=6, hgap=8)
        for label, field, unit in (
                (tr("Pošiljka kasni ako nije isporučena posle:"), self.late_days, tr("dana od slanja")),
                (tr("Otkup kasni ako nije isplaćen posle:"), self.cod_late_days, tr("dana od isporuke"))):
            for ctrl in (wx.StaticText(lb, label=label), field, wx.StaticText(lb, label=unit)):
                limit_grid.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL)
        limits.Add(limit_grid, 0, wx.ALL, 8)

        # Rezervne kopije
        backup = wx.StaticBoxSizer(wx.VERTICAL, self, tr("Automatska rezervna kopija"))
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
        keep_row.Add(wx.StaticText(bb, label=tr("kopija (starije se brišu)")), 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(keep_row)
        backup.Add(self.backup_enabled, 0, wx.ALL, 8)
        backup.Add(grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Ažuriranja
        upd = wx.StaticBoxSizer(wx.VERTICAL, self, tr("Ažuriranja"))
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

        sizer = wx.BoxSizer(wx.VERTICAL)
        for box in (general, limits, backup, upd):
            sizer.Add(box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.saved = self.load()
        self.show(self.saved)
        self.SetMinSize((self.FromDIP(660), -1))
        self.Fit()
        self.CentreOnParent()

    # --- vrednosti -----------------------------------------------------------------------
    def load(self) -> Values:
        with self.db.session() as s:
            look = appearance.saved_appearance(s)
            cfg = auto_settings(s, self.db.path)
            update_check = updates.auto_check_enabled(s)
            language = get_setting(s, LANGUAGE_SETTING)
            late_days, cod_late_days = late_limits(s)
        return Values(look, self.frame.checkboxes_shown(), self.frame.paged, cfg.enabled, str(cfg.folder),
                      cfg.keep, update_check, language=language if language in LANGUAGE_CODES else SERBIAN,
                      late_days=late_days, cod_late_days=cod_late_days)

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
        self.clear_pending = v.clear_reminder
        self._show_reminder()

    def values(self) -> Values:
        return Values(appearance.VALUES[self.look.GetSelection()], self.checkboxes.GetValue(), self.paged.GetValue(),
                      self.backup_enabled.GetValue(), self.backup_folder.GetPath().strip(),
                      self.backup_keep.GetValue(), self.update_check.GetValue(), self.clear_pending,
                      LANGUAGE_CODES[self.language.GetSelection()], self.late_days.GetValue(),
                      self.cod_late_days.GetValue())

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
        self.Layout()

    def _clear_reminder(self) -> None:
        self.clear_pending = True
        self._show_reminder()

    def reset_defaults(self) -> None:
        """Popuni prozor podrazumevanim vrednostima (čuvaju se tek na „Sačuvaj“); izabrani jezik ostaje."""
        self.show(replace(default_values(self.db.path), language=self.values().language))

    # --- čuvanje i zatvaranje ------------------------------------------------------------
    def save(self) -> bool:
        v = self.values()
        if not v.backup_folder:
            dialogs.show_errors(self, [tr("Izaberite folder za automatske rezervne kopije.")])
            return False
        try:
            with self.db.session() as s:
                save_auto_settings(s, AutoSettings(v.backup_enabled, Path(v.backup_folder), v.backup_keep))
                save_late_limits(s, v.late_days, v.cod_late_days)
                if v.clear_reminder:
                    updates.clear_reminder(s)
                if v.language != self.saved.language:
                    set_setting(s, LANGUAGE_SETTING, v.language)
        except BackupError as err:
            dialogs.show_errors(self, [str(err)])
            return False
        if v.checkboxes != self.frame.checkboxes_shown():
            self.frame.set_checkboxes(v.checkboxes)
        if v.paged != self.frame.paged:
            self.frame.set_paged(v.paged)
        self.frame.set_auto_update(v.update_check)
        if (v.late_days, v.cod_late_days) != (self.saved.late_days, self.saved.cod_late_days):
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
