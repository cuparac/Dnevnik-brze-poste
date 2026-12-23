"""Prozori za finansije: faktura kurira za poštarinu, isplata otkupa i njihovi spiskovi."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import wx
import wx.grid as gridlib

from dnevnik.dates import DateError, format_date
from dnevnik.db.models import Company, Courier
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.money import ZERO, MoneyError, format_amount, parse_amount
from dnevnik.services import ValidationError
from dnevnik.services import finance as fin
from dnevnik.services.exports import FontNotFoundError, export_document_pdf
from dnevnik.ui import dialogs
from dnevnik.ui.preview import preview_and_save
from dnevnik.ui.widgets import DateField, date_row, fit_to_screen

ITEM_COLUMNS = [(tr("Datum slanja"), 95), (tr("Primalac"), 190), (tr("Broj pošiljke"), 140), (tr("Ukupno"), 95),
                (tr("Ranije"), 95), (tr("Iznos *"), 105)]
AMOUNT_COL = 5


class DocumentDialog(wx.Dialog):
    """Nova ili postojeća faktura / isplata otkupa. Iznos stavke se može smanjiti (delimično)."""

    def __init__(self, parent, db: Database, invoice: bool, doc_id: int | None = None,
                 shipment_ids: list[int] | None = None):
        self.invoice = invoice
        what = tr("faktura") if invoice else tr("isplata otkupa")
        title = (tr("Nova ") if doc_id is None else tr("Izmena: ")) + what
        super().__init__(parent, title=title[0].upper() + title[1:], style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 820, 560)
        self.db = db
        self.doc_id = doc_id
        self.saved_id: int | None = None
        with db.session() as s:
            if doc_id is None:
                items, company_id, courier_id = (fin.invoice_candidates if invoice else fin.payout_candidates)(
                    s, shipment_ids or [])
                data = fin.DocumentInput(company_id, courier_id, "", date.today())
            else:
                data = (fin.invoice_to_input if invoice else fin.payout_to_input)(s, doc_id)
                items = (fin.invoice_items if invoice else fin.payout_items)(s, doc_id)
            company_name = s.get(Company, data.company_id).name
            courier_name = s.get(Courier, data.courier_id).name
        self.company_id, self.courier_id = data.company_id, data.courier_id
        self.items = items

        form = wx.FlexGridSizer(cols=2, vgap=8, hgap=12)
        form.AddGrowableCol(1, 1)

        def add(label, ctrl):
            form.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            form.Add(ctrl, 1, wx.EXPAND)

        add(tr("Firma"), wx.StaticText(self, label=company_name))
        add(tr("Kurirska služba"), wx.StaticText(self, label=courier_name))
        self.number = wx.TextCtrl(self, value=data.number)
        add(tr("Broj fakture *") if invoice else tr("Broj izvoda / naloga"), self.number)
        self.doc_date = DateField(self, data.doc_date)
        form.Add(wx.StaticText(self, label=(tr("Datum fakture *") if invoice else tr("Datum isplate *"))), 0,
                 wx.ALIGN_CENTER_VERTICAL)
        form.Add(date_row(self, self.doc_date), 1, wx.EXPAND)
        self.note = wx.TextCtrl(self, value=data.note)
        add(tr("Napomena"), self.note)

        self.grid = gridlib.Grid(self)
        self.grid.CreateGrid(len(items), len(ITEM_COLUMNS))
        self.grid.SetRowLabelSize(0)
        self.grid.SetSelectionMode(gridlib.Grid.GridSelectRows)
        for col, (label, width) in enumerate(ITEM_COLUMNS):
            self.grid.SetColLabelValue(col, label)
            self.grid.SetColSize(col, self.FromDIP(width))
            attr = gridlib.GridCellAttr()
            if col >= 3:
                attr.SetAlignment(wx.ALIGN_RIGHT, wx.ALIGN_CENTRE)
            if col != AMOUNT_COL:
                attr.SetReadOnly(True)
                attr.SetBackgroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE))
            self.grid.SetColAttr(col, attr)
        for row, it in enumerate(items):
            for col, value in enumerate([format_date(it.sent_date), it.recipient_name, it.tracking_number or "",
                                         format_amount(it.total), format_amount(it.covered),
                                         format_amount(it.amount)]):
                self.grid.SetCellValue(row, col, value)
        self.grid.Bind(gridlib.EVT_GRID_CELL_CHANGED, lambda e: self.update_total())

        self.total_label = wx.StaticText(self)
        hint = (tr("Iznos je deo poštarine koji pokriva ova faktura; manji iznos = delimično fakturisano.")
                if invoice else tr("Iznos je deo otkupa isplaćen ovom uplatom; manji iznos = delimična isplata."))
        remove = wx.Button(self, label=tr("Ukloni označenu stavku"))
        remove.Bind(wx.EVT_BUTTON, lambda e: self.remove_selected())
        self.remove_button = remove

        buttons = wx.StdDialogButtonSizer()
        self.ok_button = wx.Button(self, wx.ID_OK, tr("Sačuvaj"))
        self.ok_button.SetDefault()
        buttons.AddButton(self.ok_button)
        cancel = wx.Button(self, wx.ID_CANCEL, tr("Otkaži"))
        buttons.AddButton(cancel)
        buttons.Realize()
        self.ok_button.Bind(wx.EVT_BUTTON, self._on_ok)
        cancel.Bind(wx.EVT_BUTTON, lambda e: self.cancel())
        self.Bind(wx.EVT_CLOSE, lambda e: self.cancel())
        self.SetEscapeId(wx.ID_NONE)
        self.Bind(wx.EVT_CHAR_HOOK, self._on_key)

        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(remove, 0, wx.RIGHT, 12)
        row.Add(self.total_label, 1, wx.ALIGN_CENTER_VERTICAL)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(form, 0, wx.EXPAND | wx.ALL, 12)
        sizer.Add(wx.StaticText(self, label=hint), 0, wx.LEFT | wx.RIGHT, 12)
        sizer.Add(self.grid, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.update_total()
        self.CentreOnParent()
        self.number.SetFocus()
        self._snapshot = self._state()

    # --- stanje ----------------------------------------------------------------
    def _state(self):
        return (self.number.GetValue(), self.doc_date.GetValue(), self.note.GetValue(),
                [(it.shipment_id, self.grid.GetCellValue(r, AMOUNT_COL)) for r, it in enumerate(self.items)])

    def is_dirty(self) -> bool:
        return self._state() != self._snapshot

    def cancel(self) -> bool:
        if self.is_dirty() and not dialogs.confirm(
                self, tr("Uneti podaci nisu sačuvani. Da li želite da ih odbacite?"), tr("Odbaciti izmene?")):
            return False
        if self.IsModal():
            self.EndModal(wx.ID_CANCEL)
        return True

    def _on_key(self, event: wx.KeyEvent) -> None:
        if event.GetKeyCode() == wx.WXK_ESCAPE and not self.grid.IsCellEditControlShown():
            self.cancel()
            return
        event.Skip()

    def set_amount(self, row: int, text: str) -> None:
        self.grid.SetCellValue(row, AMOUNT_COL, text)
        self.update_total()

    def update_total(self) -> None:
        total = ZERO
        for r in range(self.grid.GetNumberRows()):
            try:
                total += parse_amount(self.grid.GetCellValue(r, AMOUNT_COL))
            except MoneyError:
                pass
        self.total = total
        self.total_label.SetLabel(tr("Stavki: {0}   ·   Ukupno: {1} RSD", self.grid.GetNumberRows(), format_amount(total)))
        self.Layout()

    def remove_selected(self) -> None:
        rows = sorted(set(self.grid.GetSelectedRows()) | ({self.grid.GetGridCursorRow()}
                                                         if not self.grid.GetSelectedRows() else set()),
                      reverse=True)
        rows = [r for r in rows if 0 <= r < len(self.items)]
        if not rows:
            return
        if len(self.items) - len(rows) < 1:
            wx.MessageBox(tr("Dokument mora imati bar jednu stavku. Ceo dokument se briše iz spiska."),
                          tr("Uklanjanje stavke"), wx.OK | wx.ICON_INFORMATION, self)
            return
        for r in rows:
            self.grid.DeleteRows(r, 1)
            del self.items[r]
        self.update_total()

    def _input(self) -> fin.DocumentInput:
        if self.grid.IsCellEditControlShown():
            self.grid.SaveEditControlValue()
            self.grid.HideCellEditControl()
        try:
            when = self.doc_date.get_date()
        except DateError:
            when = None
        return fin.DocumentInput(
            self.company_id, self.courier_id, self.number.GetValue(), when, self.note.GetValue(),
            [(it.shipment_id, self.grid.GetCellValue(r, AMOUNT_COL)) for r, it in enumerate(self.items)],
        )

    def save(self) -> bool:
        data = self._input()
        errors = []
        if data.doc_date is None:
            errors.append(tr("Datum nije ispravan (dan.mesec.godina)."))
        if not errors:
            try:
                with self.db.session() as s:
                    if self.invoice:
                        doc = (fin.create_invoice(s, data) if self.doc_id is None
                               else fin.update_invoice(s, self.doc_id, data))
                    else:
                        doc = (fin.create_payout(s, data) if self.doc_id is None
                               else fin.update_payout(s, self.doc_id, data))
                    self.saved_id = doc.id
            except ValidationError as err:
                errors = err.errors
        if errors:
            dialogs.show_errors(self, errors)
            return False
        self._snapshot = self._state()
        return True

    def _on_ok(self, _event) -> None:
        if self.save():
            self.EndModal(wx.ID_OK)


class DocumentsDialog(wx.Dialog):
    """Spisak faktura ili isplata otkupa (za izabranu firmu i godinu): izmena i brisanje."""

    def __init__(self, parent, db: Database, invoice: bool, company_id: int | None, year: int | None):
        title = tr("Fakture kurira (poštarina)") if invoice else tr("Isplate otkupa")
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 900, 480)
        self.db, self.invoice, self.company_id, self.year = db, invoice, company_id, year
        self.ids: list[int] = []
        self.changed = False
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        cols = [(tr("Datum"), 95), (tr("Broj fakture") if invoice else tr("Izvod / nalog"), 130), (tr("Firma"), 150),
                (tr("Kurir"), 110), (tr("Pošiljaka"), 75), (tr("Iznos (RSD)"), 110), (tr("Napomena"), 180)]
        for i, (label, width) in enumerate(cols):
            self.list.InsertColumn(i, label, width=self.FromDIP(width),
                                   format=wx.LIST_FORMAT_RIGHT if i in (4, 5) else wx.LIST_FORMAT_LEFT)
        self.info = wx.StaticText(self)
        edit = wx.Button(self, label=tr("Izmeni…"))
        edit.Bind(wx.EVT_BUTTON, lambda e: self.on_edit())
        delete = wx.Button(self, label=tr("Obriši…"))
        delete.Bind(wx.EVT_BUTTON, lambda e: self.on_delete())
        pdf = wx.Button(self, label=tr("PDF za štampu…"))
        pdf.Bind(wx.EVT_BUTTON, lambda e: self.on_pdf())
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        self.edit_button, self.delete_button, self.pdf_button = edit, delete, pdf
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.on_edit())
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.update_buttons())
        self.list.Bind(wx.EVT_LIST_ITEM_DESELECTED, lambda e: self.update_buttons())
        side = wx.BoxSizer(wx.VERTICAL)
        for b in (edit, delete, pdf):
            side.Add(b, 0, wx.EXPAND | wx.BOTTOM, 6)
        side.AddStretchSpacer()
        side.Add(close, 0, wx.EXPAND)
        body = wx.BoxSizer(wx.HORIZONTAL)
        body.Add(self.list, 1, wx.EXPAND | wx.RIGHT, 10)
        body.Add(side, 0, wx.EXPAND)
        hint = (tr("Nova faktura: označite pošiljke u glavnoj tabeli → „Fakturiši…“.") if invoice
                else tr("Nova isplata: označite pošiljke u glavnoj tabeli → „Isplata otkupa…“."))
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.info, 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(wx.StaticText(self, label=hint), 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(body, 1, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.reload()
        self.CentreOnParent()

    def reload(self, keep: int | None = None) -> None:
        with self.db.session() as s:
            rows = (fin.list_invoices if self.invoice else fin.list_payouts)(s, self.company_id, self.year)
        self.list.DeleteAllItems()
        self.ids = []
        total = ZERO
        for r in rows:
            idx = self.list.InsertItem(self.list.GetItemCount(), format_date(r.doc_date))
            for col, value in enumerate([r.number, r.company_name, r.courier_name, str(r.count),
                                         format_amount(r.total), r.note], start=1):
                self.list.SetItem(idx, col, value)
            self.ids.append(r.id)
            total += r.total
        if keep in self.ids:
            self.list.Select(self.ids.index(keep))
        self.info.SetLabel(tr("Dokumenata: {0}   ·   Ukupno: {1} RSD", len(rows), format_amount(total)))
        self.update_buttons()

    def selected_id(self) -> int | None:
        idx = self.list.GetFirstSelected()
        return self.ids[idx] if 0 <= idx < len(self.ids) else None

    def select_id(self, doc_id: int) -> None:
        self.list.Select(self.ids.index(doc_id))
        self.update_buttons()

    def update_buttons(self) -> None:
        has = self.selected_id() is not None
        self.edit_button.Enable(has)
        self.delete_button.Enable(has)
        self.pdf_button.Enable(has)

    def default_pdf_name(self, doc_id: int) -> str:
        with self.db.session() as s:
            d = fin.document_detail(s, self.invoice, doc_id)
        base = (f"faktura_{d.number}_{d.courier_name}" if self.invoice
                else f"isplata_otkupa_{d.doc_date.strftime('%Y%m%d')}_{d.courier_name}")
        return re.sub(r"[^\w\-]+", "_", base).strip("_") + ".pdf"

    def write_pdf(self, doc_id: int, path: Path, pages: list | None = None) -> bool:
        try:
            with wx.BusyCursor(), self.db.session() as s:
                export_document_pdf(fin.document_detail(s, self.invoice, doc_id), path, pages)
        except (OSError, FontNotFoundError) as err:
            wx.MessageBox(tr("PDF nije napravljen:\n{0}", err), self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
            return False
        return True

    def ask_path(self, name: str) -> Path | None:
        with wx.FileDialog(self, tr("Sačuvaj PDF"), defaultFile=name, wildcard="PDF (*.pdf)|*.pdf",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            return Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None

    def on_pdf(self) -> None:
        doc_id = self.selected_id()
        if doc_id is None:
            return
        path = preview_and_save(self, self.GetTitle(), lambda draft, pages: self.write_pdf(doc_id, draft, pages),
                                self.default_pdf_name(doc_id), self.ask_path)
        if path is not None:
            dialogs.offer_open(self, path, tr("PDF je sačuvan:"), self.GetTitle())

    def on_edit(self) -> None:
        doc_id = self.selected_id()
        if doc_id is None:
            return
        try:
            dlg = DocumentDialog(self, self.db, self.invoice, doc_id)
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return
        with dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.changed = True
        self.reload(doc_id)

    def delete(self, doc_id: int) -> None:
        with self.db.session() as s:
            (fin.delete_invoice if self.invoice else fin.delete_payout)(s, doc_id)
        self.changed = True
        self.reload()

    def on_delete(self) -> None:
        doc_id = self.selected_id()
        if doc_id is None:
            return
        idx = self.list.GetFirstSelected()
        what = (tr("fakturu {0}", self.list.GetItemText(idx, 1)) if self.invoice
                else tr("isplatu od {0}", self.list.GetItemText(idx, 0)))
        if dialogs.confirm(self, tr("Obrisati {0}? Pošiljke na njoj ponovo postaju ", what)
                                 + (tr("nefakturisane.") if self.invoice else tr("neisplaćene."))
                                 + tr(" Brisanje se upisuje u istoriju."), tr("Brisanje")):
            self.delete(doc_id)


class ShipmentFinanceDialog(wx.Dialog):
    """Istorija pošiljke: promene statusa, finansijske izmene, fakture i isplate na kojima je."""

    def __init__(self, parent, db: Database, shipment_id: int, title: str):
        from dnevnik.services.shipments import status_history

        super().__init__(parent, title=tr("Istorija — {0}", title), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 760, 420)
        with db.session() as s:
            statuses = status_history(s, shipment_id)
            changes = fin.finance_history(s, shipment_id)
            documents = fin.shipment_documents(s, shipment_id)
        book = wx.Notebook(self)

        def page(label, columns, rows):
            lst = wx.ListCtrl(book, style=wx.LC_REPORT)
            for i, (text, width) in enumerate(columns):
                lst.InsertColumn(i, text, width=self.FromDIP(width))
            for values in rows:
                idx = lst.InsertItem(lst.GetItemCount(), values[0])
                for col, value in enumerate(values[1:], start=1):
                    lst.SetItem(idx, col, value)
            book.AddPage(lst, f"{label} ({len(rows)})")
            return lst

        stamp = "%d.%m.%Y. %H:%M:%S"
        self.status_list = page(tr("Statusi"), [(tr("Datum i vreme"), 140), ("Status", 110), (tr("Prethodni"), 150),
                                             (tr("Novi"), 150), (tr("Izvor"), 110)],
                                [[e.changed_at.strftime(stamp), e.kind, e.old_label, e.new_label, e.source]
                                 for e in statuses])
        self.finance_list = page(tr("Finansije"), [(tr("Datum i vreme"), 140), (tr("Polje"), 110), (tr("Staro"), 260),
                                               (tr("Novo"), 260)],
                                 [[e.changed_at.strftime(stamp), e.field, e.old_value, e.new_value] for e in changes])
        self.documents_list = page(tr("Fakture i isplate"), [(tr("Vrsta"), 110), (tr("Dokument"), 330), (tr("Iznos (RSD)"), 110)],
                                   [[d.kind, d.label, format_amount(d.amount)] for d in documents])
        self.count = len(statuses)
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(book, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(close, 0, wx.ALIGN_RIGHT | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizer(sizer)
        self.CentreOnParent()
