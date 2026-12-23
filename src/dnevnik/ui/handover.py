"""Prozor „Predaja kuriru“ (1.2.2, zahtev vlasnika): pošiljke koje čekaju kurira, štiklira se šta kurir nosi, sve se
odjednom označi kao „Kurir preuzeo“, a spisak za potpis se čuva kao PDF."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import wx

from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.money import ZERO, format_amount
from dnevnik.services import ValidationError
from dnevnik.services.companies import list_companies
from dnevnik.services.couriers import list_couriers
from dnevnik.services.exports import FontNotFoundError, export_handover_pdf
from dnevnik.services.handover import HandoverLine, hand_over, handover_detail, waiting_counts, waiting_lines
from dnevnik.services.pricing import format_weight
from dnevnik.ui import dialogs
from dnevnik.ui.preview import preview_and_save
from dnevnik.ui.widgets import fit_to_screen

COLUMNS = [(tr("Primalac"), 210), (tr("Mesto"), 150), (tr("Broj pošiljke"), 160), (tr("Težina (kg)"), 90),
           (tr("Otkup"), 100)]
RIGHT_COLS = (3, 4)


class HandoverDialog(wx.Dialog):
    def __init__(self, parent, db: Database, company_id: int | None = None, courier_id: int | None = None):
        super().__init__(parent, title=tr("Predaja kuriru"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 800, 560)
        self.db = db
        self.lines: list[HandoverLine] = []
        self.companies: list[tuple[int, str]] = []
        self.couriers: list[tuple[int, str]] = []
        self.handed_ids: list[int] = []
        self._pdf_for: list[int] | None = None  # za koje pošiljke je spisak već sačuvan

        self.company = wx.Choice(self)
        self.courier = wx.Choice(self)
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        self.list.EnableCheckBoxes(True)
        for i, (label, width) in enumerate(COLUMNS):
            self.list.InsertColumn(i, label, width=self.FromDIP(width),
                                   format=wx.LIST_FORMAT_RIGHT if i in RIGHT_COLS else wx.LIST_FORMAT_LEFT)
        self.info = wx.StaticText(self)
        all_btn = wx.Button(self, label=tr("Označi sve"))
        none_btn = wx.Button(self, label=tr("Poništi oznake"))
        self.pdf_btn = wx.Button(self, label=tr("PDF spisak…"))
        self.hand_btn = wx.Button(self, label=tr("Kurir preuzeo"))
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        self.SetEscapeId(wx.ID_CLOSE)

        self.company.Bind(wx.EVT_CHOICE, lambda e: self._load_couriers())
        self.courier.Bind(wx.EVT_CHOICE, lambda e: self._load_lines())
        self.list.Bind(wx.EVT_LIST_ITEM_CHECKED, lambda e: self._update())
        self.list.Bind(wx.EVT_LIST_ITEM_UNCHECKED, lambda e: self._update())
        all_btn.Bind(wx.EVT_BUTTON, lambda e: self.check_all(True))
        none_btn.Bind(wx.EVT_BUTTON, lambda e: self.check_all(False))
        self.pdf_btn.Bind(wx.EVT_BUTTON, lambda e: self.on_pdf(self.checked_ids()))
        self.hand_btn.Bind(wx.EVT_BUTTON, lambda e: self.on_hand_over())
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))

        top = wx.BoxSizer(wx.HORIZONTAL)
        for label, ctrl in ((tr("Firma:"), self.company), (tr("Kurir:"), self.courier)):
            ctrl.SetMinSize(self.FromDIP(wx.Size(230, -1)))
            top.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
            top.Add(ctrl, 0, wx.RIGHT, 16)
        marks = wx.BoxSizer(wx.HORIZONTAL)
        marks.Add(all_btn, 0, wx.RIGHT, 6)
        marks.Add(none_btn, 0, wx.RIGHT, 12)
        marks.Add(self.info, 1, wx.ALIGN_CENTER_VERTICAL)
        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.AddStretchSpacer()
        for button in (self.pdf_btn, self.hand_btn):
            bottom.Add(button, 0, wx.RIGHT, 6)
        bottom.Add(close, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 0, wx.ALL, 12)
        sizer.Add(wx.StaticText(self, label=tr("Pošiljke koje čekaju kurira. Štiklirajte one koje kurir nosi.")), 0,
                  wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(marks, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(bottom, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.reload(company_id, courier_id)
        self.CentreOnParent()

    # --- izbor firme i kurira ----------------------------------------------------------
    def reload(self, company_id: int | None, courier_id: int | None) -> None:
        """Nude se samo firme i kuriri za koje neka pošiljka čeka (uz broj pošiljaka)."""
        with self.db.session() as s:
            self.counts = waiting_counts(s)
            companies = [(c.id, c.name) for c in list_companies(s, include_archived=True)]
            self.all_couriers = [(c.id, c.name) for c in list_couriers(s, only_active=False)]
        with_waiting = {company for company, _courier in self.counts}
        self.companies = [c for c in companies if c[0] in with_waiting]
        self.company.Set([name for _i, name in self.companies])
        ids = [i for i, _n in self.companies]
        if ids:
            self.company.SetSelection(ids.index(company_id) if company_id in ids else 0)
        self._load_couriers(courier_id)

    def _company_id(self) -> int | None:
        idx = self.company.GetSelection()
        return self.companies[idx][0] if 0 <= idx < len(self.companies) else None

    def _courier_id(self) -> int | None:
        idx = self.courier.GetSelection()
        return self.couriers[idx][0] if 0 <= idx < len(self.couriers) else None

    def _load_couriers(self, keep: int | None = None) -> None:
        keep = keep if keep is not None else self._courier_id()
        company = self._company_id()
        self.couriers = [c for c in self.all_couriers if (company, c[0]) in self.counts]
        self.courier.Set([f"{name} ({self.counts[company, i]})" for i, name in self.couriers])
        ids = [i for i, _n in self.couriers]
        if ids:
            self.courier.SetSelection(ids.index(keep) if keep in ids else 0)
        self._load_lines()

    def _load_lines(self) -> None:
        company, courier = self._company_id(), self._courier_id()
        with self.db.session() as s:
            self.lines = waiting_lines(s, company, courier) if company and courier else []
        self.list.DeleteAllItems()
        for r, line in enumerate(self.lines):
            self.list.InsertItem(r, line.recipient_name)
            for col, value in enumerate((line.city, line.tracking_number, format_weight(line.weight_g),
                                         format_amount(line.cod_amount) if line.cod_amount else ""), start=1):
                self.list.SetItem(r, col, value)
        self.check_all(True)

    # --- oznake ------------------------------------------------------------------------
    def check_all(self, checked: bool) -> None:
        for r in range(len(self.lines)):
            self.list.CheckItem(r, checked)
        self._update()

    def checked_ids(self) -> list[int]:
        return [line.id for r, line in enumerate(self.lines)
                if r < self.list.GetItemCount() and self.list.IsItemChecked(r)]

    def _update(self) -> None:
        ids = set(self.checked_ids())
        chosen = [line for line in self.lines if line.id in ids]
        text = tr("Označeno {0} od {1}", len(chosen), len(self.lines))
        if chosen:
            text += tr("   ·   otkup {0} RSD", format_amount(sum((line.cod_amount for line in chosen), ZERO)))
            weight = sum(line.weight_g or 0 for line in chosen)
            if weight:
                text += tr("   ·   težina {0} kg", format_weight(weight))
        self.info.SetLabel(text if self.lines else tr("Nema pošiljaka koje čekaju kurira."))
        self.pdf_btn.Enable(bool(chosen))
        self.hand_btn.Enable(bool(chosen))

    # --- predaja i PDF ------------------------------------------------------------------
    def on_hand_over(self) -> int:
        ids = self.checked_ids()
        if not ids:
            return 0
        if not dialogs.confirm(self, tr("Označiti kao „Kurir preuzeo“ (broj pošiljaka: {0})?\n\nDatum slanja biće "
                                        "današnji.", len(ids)), self.GetTitle()):
            return 0
        courier = self._courier_id()
        with self.db.session() as s:
            count = hand_over(s, ids)
        self.handed_ids += ids
        if self._pdf_for != ids and dialogs.confirm(
                self, tr("Pošiljke su označene kao preuzete.\n\nDa li želite PDF spisak sa mestom za potpis kurira?"),
                self.GetTitle()):
            self.on_pdf(ids)
        self.reload(self._company_id(), courier)
        return count

    def default_pdf_name(self, ids: list[int]) -> str:
        with self.db.session() as s:
            courier = handover_detail(s, ids).courier_name
        return re.sub(r"[^\w\-]+", "_", f"predaja_{date.today():%Y%m%d}_{courier}").strip("_") + ".pdf"

    def write_pdf(self, ids: list[int], path: Path, pages: list | None = None) -> bool:
        try:
            with wx.BusyCursor(), self.db.session() as s:
                export_handover_pdf(handover_detail(s, ids), path, pages)
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return False
        except (OSError, FontNotFoundError) as err:
            wx.MessageBox(tr("PDF nije napravljen:\n{0}", err), self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
            return False
        return True

    def ask_path(self, name: str) -> Path | None:
        with wx.FileDialog(self, tr("Sačuvaj PDF"), defaultFile=name, wildcard="PDF (*.pdf)|*.pdf",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            return Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None

    def on_pdf(self, ids: list[int]) -> bool:
        if not ids:
            return False
        path = preview_and_save(self, self.GetTitle(), lambda draft, pages: self.write_pdf(ids, draft, pages),
                                self.default_pdf_name(ids), self.ask_path, on_print=lambda: setattr(self, "_pdf_for", ids))
        if path is None:
            return False
        self._pdf_for = ids
        dialogs.offer_open(self, path, tr("PDF je sačuvan:"), self.GetTitle())
        return True
