"""Šifarnici: firme, kurirske službe, primaoci; pregled istorije statusa i pošiljaka primaoca."""

from __future__ import annotations

import wx

from dnevnik.db.models import DeliveryStatus, RecipientKind
from dnevnik.dates import format_date
from dnevnik.db.session import Database
from dnevnik.services.companies import list_companies, set_company_archived
from dnevnik.services.couriers import list_couriers
from dnevnik.services.recipients import search_recipients
from dnevnik.services.shipments import ShipmentFilter, list_rows
from dnevnik.ui.dialogs import ArticleDialog, CompanyDialog, CourierDialog, RecipientDialog, confirm
from dnevnik.ui.widgets import fit_to_screen


class _ListDialog(wx.Dialog):
    """Lista sa dugmadima desno; dupli klik = izmena."""

    columns: list[tuple[str, int]] = []

    def __init__(self, parent, db: Database, title: str, size=(820, 480)):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, *size)
        self.db = db
        self.ids: list[int] = []
        self.changed = False
        self.top = wx.BoxSizer(wx.HORIZONTAL)
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        for i, (label, width) in enumerate(self.columns):
            self.list.InsertColumn(i, label, width=width)
        self.buttons = wx.BoxSizer(wx.VERTICAL)
        body = wx.BoxSizer(wx.HORIZONTAL)
        body.Add(self.list, 1, wx.EXPAND | wx.RIGHT, 10)
        body.Add(self.buttons, 0, wx.EXPAND)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.top, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(body, 1, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.on_edit(None))
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.update_buttons())
        self.list.Bind(wx.EVT_LIST_ITEM_DESELECTED, lambda e: self.update_buttons())

    def add_button(self, label: str, handler, needs_selection: bool = False) -> wx.Button:
        b = wx.Button(self, label=label)
        b.Bind(wx.EVT_BUTTON, handler)
        b.needs_selection = needs_selection
        self.buttons.Add(b, 0, wx.EXPAND | wx.BOTTOM, 6)
        return b

    def finish(self) -> None:
        self.buttons.AddStretchSpacer()
        close = wx.Button(self, wx.ID_CLOSE, "Zatvori")
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.buttons.Add(close, 0, wx.EXPAND)
        self.SetEscapeId(wx.ID_CLOSE)
        self.reload()
        self.CentreOnParent()

    def selected_id(self) -> int | None:
        idx = self.list.GetFirstSelected()
        return self.ids[idx] if 0 <= idx < len(self.ids) else None

    def select_id(self, item_id: int | None) -> None:
        if item_id in self.ids:
            idx = self.ids.index(item_id)
            self.list.Select(idx)
            self.list.EnsureVisible(idx)
        self.update_buttons()

    def fill(self, rows: list[tuple[int, list[str]]], keep: int | None = None) -> None:
        self.list.DeleteAllItems()
        self.ids = []
        for item_id, values in rows:
            idx = self.list.InsertItem(self.list.GetItemCount(), values[0])
            for col, value in enumerate(values[1:], start=1):
                self.list.SetItem(idx, col, value)
            self.ids.append(item_id)
        self.select_id(keep)

    def update_buttons(self) -> None:
        has = self.selected_id() is not None
        for item in self.buttons.GetChildren():
            w = item.GetWindow()
            if w is not None and getattr(w, "needs_selection", False):
                w.Enable(has)

    def reload(self, keep: int | None = None) -> None:
        raise NotImplementedError

    def on_edit(self, _event) -> None:
        raise NotImplementedError


class CompaniesDialog(_ListDialog):
    columns = [("Naziv", 220), ("PIB", 100), ("Matični broj", 100), ("Mesto", 140), ("Stanje", 100)]

    def __init__(self, parent, db: Database):
        super().__init__(parent, db, "Firme (pošiljaoci)")
        self.add_button("Nova firma…", self.on_new)
        self.add_button("Izmeni…", self.on_edit, needs_selection=True)
        self.archive_button = self.add_button("Arhiviraj", self.on_archive, needs_selection=True)
        self.finish()

    def reload(self, keep: int | None = None) -> None:
        with self.db.session() as s:
            companies = list_companies(s, include_archived=True)
            self._archived = {c.id: c.is_archived for c in companies}
            rows = [(c.id, [c.name, c.pib or "", c.registration_number or "", c.city or "",
                            "Arhivirana" if c.is_archived else "Aktivna"]) for c in companies]
        self.fill(rows, keep)

    def update_buttons(self) -> None:
        super().update_buttons()
        sid = self.selected_id()
        if sid is not None:
            self.archive_button.SetLabel("Vrati iz arhive" if self._archived.get(sid) else "Arhiviraj")

    def on_new(self, _event) -> None:
        with CompanyDialog(self, self.db) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.changed = True
                self.reload(dlg.created_id)

    def on_edit(self, _event) -> None:
        sid = self.selected_id()
        if sid is None:
            return
        with CompanyDialog(self, self.db, sid) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.changed = True
                self.reload(sid)

    def on_archive(self, _event) -> None:
        sid = self.selected_id()
        if sid is None:
            return
        archived = self._archived.get(sid)
        if not archived and not confirm(
            self, "Arhivirana firma se više ne nudi za nove pošiljke.\n"
                  "Njene postojeće pošiljke ostaju u evidenciji. Arhivirati firmu?"
        ):
            return
        self.set_archived(sid, not archived)

    def set_archived(self, company_id: int, archived: bool) -> None:
        with self.db.session() as s:
            set_company_archived(s, company_id, archived)
        self.changed = True
        self.reload(company_id)


class CouriersDialog(_ListDialog):
    columns = [("Naziv", 130), ("Početci broja", 150), ("Oblik broja", 130), ("Primer broja", 140),
               ("Dužina", 70), ("Samo cifre", 75), ("Aktivna", 60), ("Stranica za praćenje", 260)]

    def __init__(self, parent, db: Database):
        super().__init__(parent, db, "Kurirske službe i formati brojeva", size=(1180, 420))
        self.add_button("Nova služba…", self.on_new)
        self.add_button("Izmeni…", self.on_edit, needs_selection=True)
        self.finish()

    def reload(self, keep: int | None = None) -> None:
        with self.db.session() as s:
            rows = []
            for c in list_couriers(s, only_active=False):
                length = ""
                if c.min_length or c.max_length:
                    length = f"{c.min_length or ''}–{c.max_length or ''}"
                rows.append((c.id, [c.name, ", ".join(c.prefixes), c.number_format or "", c.example or "", length,
                                    "Da" if c.digits_only else "", "Da" if c.is_active else "Ne",
                                    c.tracking_url or ""]))
        self.fill(rows, keep)

    def on_new(self, _event) -> None:
        with CourierDialog(self, self.db) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.changed = True
                self.reload(dlg.courier_id)

    def on_edit(self, _event) -> None:
        cid = self.selected_id()
        if cid is None:
            return
        with CourierDialog(self, self.db, cid) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.changed = True
                self.reload(cid)


class RecipientsDialog(_ListDialog):
    LIMIT = 500
    columns = [("Ime i prezime / naziv", 220), ("Vrsta", 95), ("Telefon", 115), ("Dodatni telefon", 115),
               ("Mesto", 110), ("PIB", 90)]

    def __init__(self, parent, db: Database):
        super().__init__(parent, db, "Primaoci", size=(920, 520))
        self.search = wx.SearchCtrl(self, size=(320, -1))
        self.search.SetDescriptiveText("Pretraga: ime, naziv, telefon, PIB")
        self.search.ShowCancelButton(True)
        self.info = wx.StaticText(self)
        self.top.Add(self.search, 0, wx.RIGHT, 12)
        self.top.Add(self.info, 0, wx.ALIGN_CENTER_VERTICAL)
        self._timer = wx.Timer(self)
        self.search.Bind(wx.EVT_TEXT, lambda e: self._timer.StartOnce(250))
        self.search.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, lambda e: self.search.SetValue(""))
        self.Bind(wx.EVT_TIMER, lambda e: self.reload(), self._timer)
        self.add_button("Novi primalac…", self.on_new)
        self.add_button("Izmeni…", self.on_edit, needs_selection=True)
        self.add_button("Pošiljke primaoca…", self.on_shipments, needs_selection=True)
        self.add_button("Uvoz iz fajla…", lambda _e: self.on_import())
        self.finish()

    def on_import(self) -> int:
        from dnevnik.ui.table_import import TableImportDialog, recipient_spec

        with TableImportDialog(self, self.db, recipient_spec()) as dlg:
            dlg.ShowModal()
            imported = dlg.imported
        if imported:
            self.reload()
        return imported

    def reload(self, keep: int | None = None) -> None:
        with self.db.session() as s:
            found = search_recipients(s, self.search.GetValue(), limit=self.LIMIT + 1)
            rows = [(r.id, [r.name, RecipientKind(r.kind).label, r.phone or "", r.phone2 or "", r.city or "",
                            r.pib or ""]) for r in found[: self.LIMIT]]
        self.fill(rows, keep)
        if len(found) > self.LIMIT:
            self.info.SetLabel(f"Prikazano prvih {self.LIMIT} — suzite pretragu.")
        else:
            self.info.SetLabel(f"Primalaca: {len(rows)}")
        self.Layout()

    def on_new(self, _event) -> None:
        with RecipientDialog(self, self.db) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.reload(dlg.recipient_id)

    def on_edit(self, _event) -> None:
        rid = self.selected_id()
        if rid is None:
            return
        with RecipientDialog(self, self.db, rid) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.reload(rid)

    def on_shipments(self, _event) -> None:
        rid = self.selected_id()
        if rid is None:
            return
        name = self.list.GetItemText(self.list.GetFirstSelected())
        with RecipientShipmentsDialog(self, self.db, rid, name) as dlg:
            dlg.ShowModal()


class ArticlesDialog(_ListDialog):
    """Šifarnici → Artikli: spisak artikala (šifra, naziv, težina), izmena, brisanje, uvoz iz fajla."""

    LIMIT = 500
    columns = [("Šifra", 120), ("Naziv", 360), ("Težina (kg)", 100)]

    def __init__(self, parent, db: Database):
        super().__init__(parent, db, "Artikli", size=(820, 520))
        self.search = wx.SearchCtrl(self, size=(320, -1))
        self.search.SetDescriptiveText("Pretraga: šifra ili naziv")
        self.search.ShowCancelButton(True)
        self.info = wx.StaticText(self)
        self.top.Add(self.search, 0, wx.RIGHT, 12)
        self.top.Add(self.info, 0, wx.ALIGN_CENTER_VERTICAL)
        self._timer = wx.Timer(self)
        self.search.Bind(wx.EVT_TEXT, lambda e: self._timer.StartOnce(250))
        self.search.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, lambda e: self.search.SetValue(""))
        self.Bind(wx.EVT_TIMER, lambda e: self.reload(), self._timer)
        self.add_button("Novi artikal…", self.on_new)
        self.add_button("Izmeni…", self.on_edit, needs_selection=True)
        self.add_button("Obriši", lambda _e: self.on_delete(), needs_selection=True)
        self.add_button("Uvoz iz fajla…", lambda _e: self.on_import())
        self.finish()

    def reload(self, keep: int | None = None) -> None:
        from dnevnik.services.articles import count_articles, search_articles
        from dnevnik.services.pricing import format_weight

        with self.db.session() as s:
            found = search_articles(s, self.search.GetValue(), limit=self.LIMIT + 1)
            rows = [(a.id, [a.code, a.name, format_weight(a.weight_g)]) for a in found[: self.LIMIT]]
            total = count_articles(s)
        self.fill(rows, keep)
        if len(found) > self.LIMIT:
            self.info.SetLabel(f"Prikazano prvih {self.LIMIT} od {total} — suzite pretragu.")
        else:
            self.info.SetLabel(f"Artikala: {len(rows)}" + (f" od {total}" if len(rows) != total else ""))
        self.Layout()

    def on_new(self, _event) -> None:
        with ArticleDialog(self, self.db) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.reload(dlg.article_id)

    def on_edit(self, _event) -> None:
        aid = self.selected_id()
        if aid is None:
            return
        with ArticleDialog(self, self.db, aid) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.reload(aid)

    def on_delete(self) -> bool:
        from dnevnik.services.articles import delete_article

        aid = self.selected_id()
        if aid is None:
            return False
        label = self.list.GetItemText(self.list.GetFirstSelected(), 1)
        if not confirm(self, f"Obrisati artikal „{label}“ iz spiska artikala?\n\nVeć unete pošiljke sa tim "
                             "artiklom ostaju iste."):
            return False
        with self.db.session() as s:
            delete_article(s, aid)
        self.reload()
        return True

    def on_import(self) -> int:
        from dnevnik.ui.table_import import TableImportDialog, article_spec

        with TableImportDialog(self, self.db, article_spec()) as dlg:
            dlg.ShowModal()
            imported = dlg.imported
        if imported:
            self.reload()
        return imported


class RecipientShipmentsDialog(wx.Dialog):
    """Sve ranije pošiljke jednog primaoca (sve firme i godine)."""

    def __init__(self, parent, db: Database, recipient_id: int, name: str):
        super().__init__(parent, title=f"Pošiljke primaoca: {name}", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 900, 440)
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT)
        for i, (label, width) in enumerate([("Datum slanja", 95), ("Firma", 150), ("Kurir", 100), ("Adresa", 160),
                                             ("Artikal", 130), ("Broj pošiljke", 140), ("Isporuka", 110)]):
            self.list.InsertColumn(i, label, width=width)
        with db.session() as s:
            rows = list_rows(s, ShipmentFilter(recipient_id=recipient_id), "sent_date", True)
        for r in rows:
            idx = self.list.InsertItem(self.list.GetItemCount(), format_date(r.sent_date))
            for col, value in enumerate([r.company_name, r.courier_name,
                                         ", ".join(x for x in (r.address, r.city) if x), r.article or "",
                                         r.tracking_number or "", DeliveryStatus(r.delivery_status).label], start=1):
                self.list.SetItem(idx, col, value)
        self.count = len(rows)
        close = wx.Button(self, wx.ID_CLOSE, "Zatvori")
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label=f"Pošiljaka: {len(rows)}"), 0, wx.ALL, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(close, 0, wx.ALIGN_RIGHT | wx.ALL, 12)
        self.SetSizer(sizer)
        self.CentreOnParent()
