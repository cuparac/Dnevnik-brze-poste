"""Šifarnici: firme, kurirske službe, primaoci; pregled istorije statusa i pošiljaka primaoca."""

from __future__ import annotations

import wx

from dnevnik.db.models import DeliveryStatus, RecipientKind
from dnevnik.dates import format_date
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.services.companies import list_companies, set_company_archived
from dnevnik.services.couriers import list_couriers
from dnevnik.services.recipients import search_recipients
from dnevnik.services.shipments import ShipmentFilter, list_rows
from dnevnik.ui.dialogs import ArticleDialog, CompanyDialog, CourierDialog, RecipientDialog, confirm
from dnevnik.ui.widgets import fit_to_screen, window_timer


class _ListDialog(wx.Dialog):
    """Lista sa dugmadima desno; dupli klik = izmena."""

    columns: list[tuple[str, int]] = []

    def __init__(self, parent, db: Database, title: str, size=(820, 480), multiple: bool = False):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, *size)
        self.db = db
        self.ids: list[int] = []
        self.changed = False
        self.top = wx.BoxSizer(wx.HORIZONTAL)
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | (0 if multiple else wx.LC_SINGLE_SEL))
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
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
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
    columns = [(tr("Naziv"), 220), ("PIB", 100), (tr("Matični broj"), 125), (tr("Mesto"), 140), (tr("Stanje"), 100)]

    def __init__(self, parent, db: Database):
        super().__init__(parent, db, tr("Firme (pošiljaoci)"))
        self.add_button(tr("Nova firma…"), self.on_new)
        self.add_button(tr("Izmeni…"), self.on_edit, needs_selection=True)
        self.archive_button = self.add_button(tr("Arhiviraj"), self.on_archive, needs_selection=True)
        self.finish()

    def reload(self, keep: int | None = None) -> None:
        with self.db.session() as s:
            companies = list_companies(s, include_archived=True)
            self._archived = {c.id: c.is_archived for c in companies}
            rows = [(c.id, [c.name, c.pib or "", c.registration_number or "", c.city or "",
                            tr("Arhivirana") if c.is_archived else tr("Aktivna")]) for c in companies]
        self.fill(rows, keep)

    def update_buttons(self) -> None:
        super().update_buttons()
        sid = self.selected_id()
        if sid is not None:
            self.archive_button.SetLabel(tr("Vrati iz arhive") if self._archived.get(sid) else tr("Arhiviraj"))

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
            self, tr("Arhivirana firma se više ne nudi za nove pošiljke.\n"
                  "Njene postojeće pošiljke ostaju u evidenciji. Arhivirati firmu?")
        ):
            return
        self.set_archived(sid, not archived)

    def set_archived(self, company_id: int, archived: bool) -> None:
        with self.db.session() as s:
            set_company_archived(s, company_id, archived)
        self.changed = True
        self.reload(company_id)


class CouriersDialog(_ListDialog):
    columns = [(tr("Naziv"), 130), (tr("Početci broja"), 150), (tr("Oblik broja"), 130), (tr("Primer broja"), 140),
               (tr("Dužina"), 70), (tr("Samo cifre"), 75), (tr("Aktivna"), 60), (tr("Stranica za praćenje"), 260)]

    def __init__(self, parent, db: Database):
        super().__init__(parent, db, tr("Kurirske službe i formati brojeva"), size=(1180, 420))
        self.add_button(tr("Nova služba…"), self.on_new)
        self.add_button(tr("Izmeni…"), self.on_edit, needs_selection=True)
        self.finish()

    def reload(self, keep: int | None = None) -> None:
        with self.db.session() as s:
            rows = []
            for c in list_couriers(s, only_active=False):
                length = ""
                if c.min_length or c.max_length:
                    length = f"{c.min_length or ''}–{c.max_length or ''}"
                rows.append((c.id, [c.name, ", ".join(c.prefixes), c.number_format or "", c.example or "", length,
                                    tr("Da") if c.digits_only else "", tr("Da") if c.is_active else tr("Ne"),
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
    columns = [(tr("Ime i prezime / naziv"), 220), (tr("Vrsta"), 95), (tr("Telefon"), 115), (tr("Dodatni telefon"), 115),
               (tr("Mesto"), 110), ("PIB", 90)]

    def __init__(self, parent, db: Database):
        super().__init__(parent, db, tr("Primaoci"), size=(920, 520))
        self.search = wx.SearchCtrl(self, size=(320, -1))
        self.search.SetDescriptiveText(tr("Pretraga: ime, naziv, telefon, PIB"))
        self.search.ShowCancelButton(True)
        self.info = wx.StaticText(self)
        self.top.Add(self.search, 0, wx.RIGHT, 12)
        self.top.Add(self.info, 0, wx.ALIGN_CENTER_VERTICAL)
        self._timer = window_timer(self, self.reload)
        self.search.Bind(wx.EVT_TEXT, lambda e: self._timer.StartOnce(250))
        self.search.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, lambda e: self.search.SetValue(""))
        self.add_button(tr("Novi primalac…"), self.on_new)
        self.add_button(tr("Izmeni…"), self.on_edit, needs_selection=True)
        self.add_button(tr("Pošiljke primaoca…"), self.on_shipments, needs_selection=True)
        self.add_button(tr("Uvoz iz fajla…"), lambda _e: self.on_import())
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
            self.info.SetLabel(tr("Prikazano prvih {0} — suzite pretragu.", self.LIMIT))
        else:
            self.info.SetLabel(tr("Primalaca: {0}", len(rows)))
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
    columns = [(tr("Šifra"), 120), (tr("Naziv"), 360), (tr("Težina (kg)"), 100)]

    def __init__(self, parent, db: Database):
        super().__init__(parent, db, tr("Artikli"), size=(820, 520), multiple=True)
        self.search = wx.SearchCtrl(self, size=(320, -1))
        self.search.SetDescriptiveText(tr("Pretraga: šifra ili naziv"))
        self.search.ShowCancelButton(True)
        self.info = wx.StaticText(self)
        self.top.Add(self.search, 0, wx.RIGHT, 12)
        self.top.Add(self.info, 0, wx.ALIGN_CENTER_VERTICAL)
        self._timer = window_timer(self, self.reload)
        self.search.Bind(wx.EVT_TEXT, lambda e: self._timer.StartOnce(250))
        self.search.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, lambda e: self.search.SetValue(""))
        self.add_button(tr("Novi artikal…"), self.on_new)
        self.edit_button = self.add_button(tr("Izmeni…"), self.on_edit, needs_selection=True)
        self.add_button(tr("Obriši"), lambda _e: self.on_delete(), needs_selection=True)
        self.delete_all_button = self.add_button(tr("Obriši sve…"), lambda _e: self.on_delete_all())
        self.add_button(tr("Uvoz iz fajla…"), lambda _e: self.on_import())
        self.list.Bind(wx.EVT_KEY_DOWN, self._on_key)
        self.finish()

    def reload(self, keep: int | None = None) -> None:
        from dnevnik.services.articles import count_articles, search_articles
        from dnevnik.services.pricing import format_weight

        with self.db.session() as s:
            found = search_articles(s, self.search.GetValue(), limit=self.LIMIT + 1)
            rows = [(a.id, [a.code, a.name, format_weight(a.weight_g)]) for a in found[: self.LIMIT]]
            self.total = total = count_articles(s)
        self.delete_all_button.Enable(total > 0)
        self.fill(rows, keep)
        if len(found) > self.LIMIT:
            self.info.SetLabel(tr("Prikazano prvih {0} od {1} — suzite pretragu.", self.LIMIT, total))
        else:
            self.info.SetLabel(tr("Artikala: {0}", len(rows)) + (tr(" od {0}", total) if len(rows) != total else ""))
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

    def selected_ids(self) -> list[int]:
        return [item_id for i, item_id in enumerate(self.ids) if self.list.IsSelected(i)]

    def update_buttons(self) -> None:
        super().update_buttons()
        self.edit_button.Enable(self.list.GetSelectedItemCount() == 1)

    def _on_key(self, event: wx.KeyEvent) -> None:
        if event.GetKeyCode() == ord("A") and event.CmdDown():
            for i in range(self.list.GetItemCount()):
                self.list.Select(i)
        elif event.GetKeyCode() == wx.WXK_DELETE:
            self.on_delete()
        else:
            event.Skip()

    def on_delete(self) -> bool:
        """Briše označene artikle (Ctrl, Shift ili Ctrl+A za više njih)."""
        from dnevnik.services.articles import delete_articles

        ids = self.selected_ids()
        if not ids:
            return False
        if len(ids) == 1:
            question = tr("Obrisati artikal „{0}“ iz spiska artikala?\n\nVeć unete pošiljke sa tim "
                          "artiklom ostaju iste.", self.list.GetItemText(self.list.GetFirstSelected(), 1))
        else:
            question = tr("Obrisati označene artikle ({0}) iz spiska artikala? Brisanje ne može da se poništi.\n\n"
                          "Već unete pošiljke ostaju iste.", len(ids))
        if not confirm(self, question):
            return False
        with self.db.session() as s:
            delete_articles(s, ids)
        self.reload()
        return True

    def on_delete_all(self) -> bool:
        """Prazni ceo spisak, i artikle koji se zbog pretrage trenutno ne vide."""
        from dnevnik.services.articles import delete_articles

        if not self.total or not confirm(self, tr(
                "Obrisati SVE artikle ({0}) iz spiska, i one koji trenutno nisu prikazani? Brisanje ne može da se "
                "poništi.\n\nVeć unete pošiljke ostaju iste.", self.total)):
            return False
        with self.db.session() as s:
            delete_articles(s, None)
        self.search.ChangeValue("")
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
        super().__init__(parent, title=tr("Pošiljke primaoca: {0}", name), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 900, 440)
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT)
        for i, (label, width) in enumerate([(tr("Datum slanja"), 95), (tr("Firma"), 150), (tr("Kurir"), 100), (tr("Adresa"), 160),
                                             (tr("Artikal"), 130), (tr("Broj pošiljke"), 140), (tr("Isporuka"), 110)]):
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
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label=tr("Pošiljaka: {0}", len(rows))), 0, wx.ALL, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(close, 0, wx.ALIGN_RIGHT | wx.ALL, 12)
        self.SetSizer(sizer)
        self.CentreOnParent()
