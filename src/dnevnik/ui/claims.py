"""Reklamacije kuriru (1.2.11): spisak zapisanih reklamacija i upis odgovora kurira po pošiljkama."""

from __future__ import annotations

import re
from pathlib import Path

import wx

from dnevnik.dates import DateError, format_date
from dnevnik.db.models import ClaimStatus
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.money import ZERO, format_amount
from dnevnik.services import ValidationError
from dnevnik.services import claim as claims
from dnevnik.services.shipments import return_postage
from dnevnik.ui import dialogs
from dnevnik.ui.widgets import DateField, date_row, fit_to_screen


def pdf_name(courier: str, number: str) -> str:
    return re.sub(r"[^\w\-]+", "_", f"reklamacija_{courier}_{number}") + ".pdf"


def write_pdf(parent: wx.Window, detail: claims.ClaimDetail, path: Path, pages: list) -> bool:
    from dnevnik.services.exports import FontNotFoundError, export_claim_pdf

    try:
        export_claim_pdf(detail, path, pages)
    except (OSError, FontNotFoundError) as err:
        wx.MessageBox(tr("PDF nije napravljen:\n{0}", err), detail.title, wx.OK | wx.ICON_ERROR, parent)
        return False
    return True


class ClaimAnswerDialog(wx.Dialog):
    """Odgovor kurira: na početku su označene pošiljke koje čekaju, pa se ceo odgovor upisuje odjednom."""

    def __init__(self, parent, db: Database, claim_id: int):
        self.db, self.claim_id, self.changed = db, claim_id, False
        with db.session() as s:
            detail = claims.saved_detail(s, claim_id)
        super().__init__(parent, title=tr("Odgovor kurira — reklamacija {0} ({1})", detail.number, detail.courier_name),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT)
        for i, (label, width) in enumerate(((tr("Broj pošiljke"), 140), (tr("Primalac"), 170), (tr("Traženo"), 85),
                                            (tr("Odgovor"), 130), (tr("Priznato"), 85), (tr("Datum odgovora"), 110),
                                            (tr("Napomena"), 130))):
            self.list.InsertColumn(i, label, width=self.FromDIP(width),
                                   format=wx.LIST_FORMAT_RIGHT if i in (2, 4) else wx.LIST_FORMAT_LEFT)
        self.status = wx.RadioBox(self, label=tr("Odgovor za označene pošiljke"), choices=[s.label for s in ClaimStatus])
        self.status.SetSelection(list(ClaimStatus).index(ClaimStatus.APPROVED))
        self.amount = wx.TextCtrl(self, size=self.FromDIP(wx.Size(110, -1)))
        self.amount.SetHint(tr("ceo iznos"))
        self.day = DateField(self, allow_empty=True, size=self.FromDIP(wx.Size(110, -1)))
        self.day.SetHint(tr("danas"))
        self.note = wx.TextCtrl(self)
        self.hint = wx.StaticText(self, label=tr("Deo iznosa se upisuje za jednu po jednu pošiljku."))
        self.save_button = wx.Button(self, label=tr("Upiši odgovor"))
        self.save_button.SetDefault()
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        self.SetEscapeId(wx.ID_CLOSE)

        fields = wx.FlexGridSizer(cols=2, vgap=6, hgap=8)
        fields.AddGrowableCol(1)
        amount_row = wx.BoxSizer(wx.HORIZONTAL)
        amount_row.Add(self.amount, 0, wx.RIGHT, 8)
        amount_row.Add(self.hint, 0, wx.ALIGN_CENTER_VERTICAL)
        for label, item in ((tr("Priznati iznos (RSD)"), amount_row), (tr("Datum odgovora"), date_row(self, self.day)),
                            (tr("Napomena"), self.note)):
            fields.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            fields.Add(item, 1, wx.EXPAND)
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.AddStretchSpacer()
        buttons.Add(close, 0, wx.RIGHT, 6)
        buttons.Add(self.save_button, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.list, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(self.status, 0, wx.LEFT | wx.RIGHT, 12)
        sizer.Add(fields, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        fit_to_screen(self, 920, 520)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.update_fields())
        self.list.Bind(wx.EVT_LIST_ITEM_DESELECTED, lambda e: self.update_fields())
        self.status.Bind(wx.EVT_RADIOBOX, lambda e: self.update_fields())
        self.save_button.Bind(wx.EVT_BUTTON, lambda e: self.save())
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.reload()
        self.CentreOnParent()

    def reload(self) -> None:
        with self.db.session() as s:
            self.rows = claims.claim_answers(s, self.claim_id)
        self.list.DeleteAllItems()
        for i, r in enumerate(self.rows):
            self.list.InsertItem(i, r.tracking_number)
            for col, value in enumerate((r.recipient_name, format_amount(r.amount), r.status.label,
                                         "" if r.approved is None else format_amount(r.approved),
                                         format_date(r.answer_date), r.note), start=1):
                self.list.SetItem(i, col, value)
        self.select([i for i, r in enumerate(self.rows) if r.status == ClaimStatus.WAITING])

    def select(self, rows: list[int]) -> None:
        for i in range(len(self.rows)):
            self.list.Select(i, i in rows)
        self.update_fields()

    def selected(self) -> list[claims.AnswerRow]:
        return [r for i, r in enumerate(self.rows) if self.list.IsSelected(i)]

    def chosen_status(self) -> ClaimStatus:
        return list(ClaimStatus)[self.status.GetSelection()]

    def update_fields(self) -> None:
        count, status = len(self.selected()), self.chosen_status()
        self.save_button.Enable(count > 0)
        self.amount.Enable(count == 1 and status == ClaimStatus.APPROVED)
        for ctrl in (self.day, self.day.calendar_button):
            ctrl.Enable(status != ClaimStatus.WAITING)

    def save(self) -> bool:
        rows, status = self.selected(), self.chosen_status()
        try:
            day = self.day.get_date() if self.day.IsEnabled() else None
        except DateError as err:
            dialogs.show_errors(self, [f"{tr('Datum odgovora')}: {err}"])
            return False
        ids = [r.shipment_id for r in rows]
        note = self.note.GetValue()
        try:
            with self.db.session() as s:
                count = claims.save_answer(s, self.claim_id, ids, status,
                                           self.amount.GetValue() if self.amount.IsEnabled() else "", day, note)
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return False
        self.changed = self.changed or count > 0
        self.amount.ChangeValue("")
        self.note.ChangeValue("")
        self.reload()
        if status == ClaimStatus.REJECTED:
            self.offer_return(ids)
        return True

    def offer_return(self, ids: list[int]) -> None:
        """Odbijeno: poštarinu ponovo plaća onaj ko ju je plaćao pre, ali samo ako korisnik potvrdi."""
        with self.db.session() as s:
            ids = claims.courier_paid(s, ids)
        if not ids or not dialogs.confirm(self, tr(
                "Kurir je odbio reklamaciju (broj pošiljaka: {0}).\n\nVratiti poštarinu na onoga ko ju je plaćao pre? "
                "Ako je to pošiljalac, pošiljke ponovo mogu na fakturu. Ako izaberete „Ne“, ostaje da poštarinu snosi "
                "kurir.", len(ids)), tr("Poštarina")):
            return
        with self.db.session() as s:
            count, skipped = return_postage(s, ids)
        self.changed = self.changed or count > 0
        if skipped:
            dialogs.show_errors(self, [tr("Poštarina nije upisana, pa ove pošiljke ostaju na „Kurir“: {0}. Upišite je u "
                                          "izmeni pošiljke.", ", ".join(skipped))])


class ClaimsDialog(wx.Dialog):
    """Finansije → Reklamacije: šta je traženo, priznato, odbijeno i šta još čeka odgovor."""

    def __init__(self, parent, db: Database, company_id: int | None, year: int | None):
        super().__init__(parent, title=tr("Reklamacije kuriru"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 980, 480)
        self.db, self.company_id, self.year = db, company_id, year
        self.rows: list[claims.ClaimRow] = []
        self.changed = False
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        for i, (label, width) in enumerate((
                (tr("Datum"), 90), (tr("Broj"), 65), (tr("Firma"), 110), (tr("Kurir"), 90), (tr("Pošiljaka"), 70),
                (tr("Traženo"), 75), (tr("Priznato"), 75), (tr("Odbijeno"), 75), (tr("Čeka"), 75))):
            self.list.InsertColumn(i, label, width=self.FromDIP(width),
                                   format=wx.LIST_FORMAT_RIGHT if i >= 4 else wx.LIST_FORMAT_LEFT)
        self.info = wx.StaticText(self)
        side = wx.BoxSizer(wx.VERTICAL)

        def button(label, handler) -> wx.Button:
            b = wx.Button(self, label=label)
            b.Bind(wx.EVT_BUTTON, lambda e: handler())
            side.Add(b, 0, wx.EXPAND | wx.BOTTOM, 6)
            return b

        self.actions = [button(tr("Odgovor kurira…"), self.on_answer), button(tr("PDF za štampu…"), self.on_pdf),
                        button(tr("Obriši…"), self.on_delete)]
        side.AddStretchSpacer()
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        side.Add(close, 0, wx.EXPAND)
        body = wx.BoxSizer(wx.HORIZONTAL)
        body.Add(self.list, 1, wx.EXPAND | wx.RIGHT, 10)
        body.Add(side, 0, wx.EXPAND)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.info, 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(wx.StaticText(self, label=tr("Nova reklamacija: označite pošiljke u glavnoj tabeli → „Finansije → "
                                               "Reklamacija kuriru…“.")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(body, 1, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.on_answer())
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.update_buttons())
        self.list.Bind(wx.EVT_LIST_ITEM_DESELECTED, lambda e: self.update_buttons())
        self.reload()
        self.CentreOnParent()

    def reload(self, keep: int | None = None) -> None:
        with self.db.session() as s:
            self.rows = claims.list_claims(s, self.company_id, self.year)
        self.list.DeleteAllItems()
        for i, r in enumerate(self.rows):
            self.list.InsertItem(i, format_date(r.day))
            for col, value in enumerate((r.number, r.company_name, r.courier_name, str(r.count), format_amount(r.claimed),
                                         format_amount(r.approved), format_amount(r.rejected), format_amount(r.waiting)),
                                        start=1):
                self.list.SetItem(i, col, value)
            if r.id == keep:
                self.list.Select(i)
        claimed, approved, rejected, waiting = (
            format_amount(sum((getattr(r, key) for r in self.rows), ZERO))
            for key in ("claimed", "approved", "rejected", "waiting"))
        self.info.SetLabel(tr("Reklamacija: {0}   ·   Traženo: {1}   ·   Priznato: {2}   ·   Odbijeno: {3}   ·   Čeka: {4} RSD",
                              len(self.rows), claimed, approved, rejected, waiting))
        self.update_buttons()

    def selected(self) -> claims.ClaimRow | None:
        i = self.list.GetFirstSelected()
        return self.rows[i] if 0 <= i < len(self.rows) else None

    def update_buttons(self) -> None:
        for b in self.actions:
            b.Enable(self.selected() is not None)

    def on_answer(self) -> None:
        row = self.selected()
        if row is None:
            return
        with ClaimAnswerDialog(self, self.db, row.id) as dlg:
            dlg.ShowModal()
            self.changed = self.changed or dlg.changed
        self.reload(row.id)

    def ask_path(self, name: str) -> Path | None:
        with wx.FileDialog(self, tr("Sačuvaj PDF"), defaultFile=name, wildcard="PDF (*.pdf)|*.pdf",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            return Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None

    def on_pdf(self) -> None:
        from dnevnik.ui.preview import preview_and_save

        row = self.selected()
        if row is None:
            return
        with self.db.session() as s:
            detail = claims.saved_detail(s, row.id)
        path = preview_and_save(self, detail.title, lambda draft, pages: write_pdf(self, detail, draft, pages),
                                pdf_name(detail.courier_name, detail.number), self.ask_path)
        if path is not None:
            dialogs.offer_open(self, path, tr("PDF je sačuvan:"), detail.title)

    def on_delete(self) -> None:
        row = self.selected()
        if row is None or not dialogs.confirm(self, tr(
                "Obrisati reklamaciju {0}? Brišu se i upisani odgovori kurira. Pošiljke ostaju, a poštarinu i dalje "
                "plaća onaj ko je sada upisan. Brisanje se upisuje u istoriju.", row.number), tr("Brisanje")):
            return
        with self.db.session() as s:
            claims.delete_claim(s, row.id)
        self.changed = True
        self.reload()
