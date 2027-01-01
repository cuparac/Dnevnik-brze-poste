"""Provera glavnog prozora i formi (zahteva grafičko okruženje)."""

from datetime import date
from decimal import Decimal

import pytest

wx = pytest.importorskip("wx")

from dnevnik.db.models import DeliveryStatus, Shipment  # noqa: E402
from dnevnik.services.recipients import RecipientInput, create_recipient  # noqa: E402
from dnevnik.services.settings import get_setting  # noqa: E402
from dnevnik.services.shipments import PRESET_VIEWS, status_history  # noqa: E402
from dnevnik.ui import dialogs, main_window  # noqa: E402
from dnevnik.ui.finance import DocumentDialog, DocumentsDialog, ShipmentFinanceDialog  # noqa: E402
from dnevnik.ui.dialogs import CompanyDialog, CourierDialog, RecipientDialog, ShipmentDialog  # noqa: E402
from dnevnik.ui.main_window import MainFrame  # noqa: E402
from dnevnik.ui.registers import (  # noqa: E402
    CompaniesDialog,
    CouriersDialog,
    RecipientsDialog,
    RecipientShipmentsDialog,
)
from dnevnik.ui.shipment_table import COLUMNS  # noqa: E402
from dnevnik.ui.widgets import CalendarDialog, DateField  # noqa: E402


def col(key):
    return [c.key for c in COLUMNS].index(key)


@pytest.fixture(scope="module")
def app():
    a = wx.App.Get() or wx.App(False)
    yield a
    # Zatvori preostale prozore da Windows ne javlja „Class still has open windows“ pri izlasku.
    for w in wx.GetTopLevelWindows():
        w.Destroy()
    wx.SafeYield()


@pytest.fixture
def frame(app, db):
    f = MainFrame(db)
    f.Show()
    yield f
    f.Destroy()


@pytest.fixture
def no_dialogs(monkeypatch):
    """Poruke i potvrde se ne prikazuju; potvrde vraćaju „Da“, a greške se pamte."""
    shown = []
    monkeypatch.setattr(dialogs, "show_errors", lambda parent, errors: shown.append(errors))
    monkeypatch.setattr(main_window, "show_errors", lambda parent, errors: shown.append(errors))
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: True)
    monkeypatch.setattr(main_window, "confirm", lambda *a, **k: True)
    monkeypatch.setattr(wx, "MessageBox", lambda *a, **k: wx.OK)
    return shown


def _add_company(frame, db, name):
    dlg = CompanyDialog(frame, db)
    dlg.name.SetValue(name)
    saved = dlg.save()
    created = dlg.created_id
    dlg.Destroy()
    assert saved
    frame.reload_choices(select_company_id=created)
    frame.refresh()
    return created


def _add_shipment(frame, db, recipient, postage="350,00", tracking="12345678", **fields):
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.recipient.SetValue(recipient)
    dlg.postage.SetValue(postage)
    dlg.cod.SetValue("1.000,00")
    dlg.tracking.SetValue(tracking)  # City Express: početak 688001 je izabran, kuca se ostatak
    for name, value in fields.items():
        getattr(dlg, name).SetValue(value)
    saved = dlg.save()
    saved_id = dlg.saved_id
    dlg.Destroy()
    if saved:
        frame.after_change([saved_id])
    return saved_id if saved else None


def test_main_window_starts_empty(frame):
    assert frame.grid.GetNumberRows() == 0
    assert frame.company_choice.GetStringSelection() == "Sve firme"
    assert "Pošiljaka: 0" in frame.status.GetStatusText(0)


def test_add_company_and_shipment_through_forms(frame, db):
    _add_company(frame, db, "Firma Šabac")
    assert frame.company_choice.GetStringSelection() == "Firma Šabac"
    assert _add_shipment(frame, db, "Đura Jakšić", address="Glavna 1", city="Šabac")
    assert frame.grid.GetNumberRows() == 1
    assert frame.grid.GetCellValue(0, col("recipient_name")) == "Đura Jakšić"
    assert frame.grid.GetCellValue(0, col("postage")) == "350,00"
    assert frame.grid.GetCellValue(0, col("tracking_number")) == "688 001/12345678"
    assert frame.grid.GetCellValue(0, col("city")) == "Šabac"
    assert "Pošiljaka: 1" in frame.status.GetStatusText(0)


def test_validation_shows_errors_and_saves_nothing(frame, db, no_dialogs):
    _add_company(frame, db, "Firma X")
    assert not _add_shipment(frame, db, "", postage="")
    assert no_dialogs and "Primalac je obavezan." in no_dialogs[0]
    assert frame.grid.GetNumberRows() == 0


def test_switching_company_refreshes_table_and_is_remembered(frame, db):
    a = _add_company(frame, db, "Firma A")
    _add_shipment(frame, db, "Primalac A")
    _add_company(frame, db, "Firma B")
    _add_shipment(frame, db, "Primalac B1")
    _add_shipment(frame, db, "Primalac B2")

    frame.company_choice.SetSelection(frame.company_ids.index(a))
    frame._on_company_changed(None)
    assert frame.grid.GetNumberRows() == 1
    with db.session() as s:
        assert get_setting(s, "active_company") == str(a)
    # Novi prozor (novo pokretanje) otvara poslednju aktivnu firmu.
    second = MainFrame(db)
    assert second.current_company_id() == a
    second.Destroy()
    frame.company_choice.SetSelection(0)  # Sve firme
    frame.refresh()
    assert frame.grid.GetNumberRows() == 3


def test_sort_by_column_click(frame, db):
    _add_company(frame, db, "Firma S")
    for name in ["Bojan", "Ana", "Ceca"]:
        _add_shipment(frame, db, name)

    c = col("recipient_name")
    frame.sort_by_column(c)
    assert [frame.grid.GetCellValue(r, c) for r in range(3)] == ["Ana", "Bojan", "Ceca"]
    frame.sort_by_column(c)
    assert [frame.grid.GetCellValue(r, c) for r in range(3)] == ["Ceca", "Bojan", "Ana"]


def test_app_configuration_used_at_startup(app):
    from dnevnik.__main__ import configure_app

    configure_app(app)
    assert app.GetAppName() == "Dnevnik brze pošte"
    assert app.locale.IsOk()


# --- datum ---------------------------------------------------------------------
def test_picked_up_checkbox_fills_sent_date(frame, db):
    _add_company(frame, db, "Firma K")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    assert dlg.sent.GetValue() == ""
    dlg.picked_up.SetValue(True)
    dlg._on_picked_up()  # isto što i klik na „Kurir preuzeo“
    assert dlg.sent.get_date() == date.today()
    dlg.sent.SetValue("01.12.2026.")  # zaboravljeno: datum se ispravi ručno
    dlg.recipient.SetValue("Primalac K")
    dlg.postage.SetValue("100")
    assert dlg.save()
    dlg.Destroy()
    with db.session() as s:
        from dnevnik.db.models import Shipment
        assert s.get(Shipment, dlg.saved_id).sent_date == date(2026, 12, 1)
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.picked_up.SetValue(True)
    dlg._on_picked_up()
    dlg.picked_up.SetValue(False)
    dlg._on_picked_up()  # poništeno: datum se briše
    assert dlg.sent.GetValue() == ""
    dlg.Destroy()


def test_city_field_suggests_postal_codes(frame, db):
    _add_company(frame, db, "Firma M")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.city.SetFocus()
    dlg.city.SetValue("160")  # kao kucanje: otvara listu predloga
    popup = dlg.place_suggestions
    assert popup.is_shown() and popup.listbox.GetString(0) == "16000 Leskovac"
    assert dlg.handle_special_key(wx.WXK_DOWN, dlg.city)
    assert dlg.handle_special_key(wx.WXK_RETURN, dlg.city)  # Enter bira predlog
    assert dlg.city.GetValue() == "16000 Leskovac" and not popup.is_shown()
    dlg.Destroy()


def test_date_field_is_day_month_year(frame, db):
    _add_company(frame, db, "Firma D")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    assert dlg.sent.GetValue() == ""  # nova pošiljka nema datum slanja (upisuje se kad kurir preuzme)
    dlg.sent.SetValue("3.4.2026")
    dlg.recipient.SetValue("Primalac D")
    dlg.postage.SetValue("100")
    assert dlg.save()
    dlg.Destroy()
    frame.after_change([])
    assert frame.grid.GetCellValue(0, col("sent_date")) == "03.04.2026."


def test_date_field_adds_dots_automatically(app):
    f = wx.Frame(None)
    field = DateField(f)
    field.type_text("05122026")
    assert field.GetValue() == "05.12.2026."
    assert field.get_date() == date(2026, 12, 5)
    field.set_date(None)
    field.type_text("5.3.")  # korisnik sam kuca tačke: ostaje kako je ukucao
    assert field.GetValue() == "5.3."
    field.set_date(None)
    field.type_text("0503")
    assert field.GetValue() == "05.03."
    f.Destroy()


def test_invalid_date_is_rejected(frame, db, no_dialogs):
    _add_company(frame, db, "Firma E")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.sent.SetValue("31.02.2026")
    dlg.recipient.SetValue("X")
    dlg.postage.SetValue("100")
    assert not dlg.save()
    dlg.Destroy()
    assert any("ne postoji" in e for errors in no_dialogs for e in errors)


def test_calendar_dialog_starts_on_current_date(frame):
    dlg = CalendarDialog(frame, date(2026, 3, 7))
    assert dlg.pick() == date(2026, 3, 7)
    dlg.Destroy()


# --- broj pošiljke ---------------------------------------------------------------
def test_city_express_prefix_choice(frame, db):
    _add_company(frame, db, "Firma F")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    names = [c[1] for c in dlg.couriers]
    dlg.courier.SetSelection(names.index("City Express"))
    dlg._update_prefixes()
    assert dlg.prefix.IsShown()
    assert [dlg.prefix.GetString(i) for i in range(dlg.prefix.GetCount())] == ["688001", "688002", "688005"]
    assert "8 cifara" in dlg.tracking.GetHint()
    dlg.prefix.SetSelection(2)
    dlg.tracking.SetValue("1234 5678")
    assert dlg.tracking_number() == "68800512345678"
    dlg.tracking.SetValue("688 002/99998888")  # ceo broj ukucan: početak se ne dodaje dvaput
    assert dlg.tracking_number() == "68800299998888"
    dlg.courier.SetSelection(names.index("BEX"))
    dlg._update_prefixes()
    assert not dlg.prefix.IsShown()
    dlg.tracking.SetValue("BX 1")
    assert dlg.tracking_number() == "BX1"
    dlg.Destroy()


# --- primaoci i predlozi -------------------------------------------------------
def test_recipient_suggestions_fill_form(frame, db):
    _add_company(frame, db, "Firma P")
    with db.session() as s:
        r = create_recipient(s, RecipientInput(name="Milica Milić", phone="064 555 444", address="Kralja Petra 3",
                                               city="Valjevo"))
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.recipient.SetFocus()
    dlg.recipient.SetValue("mili")
    assert dlg.suggestions.is_shown()
    assert dlg.suggestions.listbox.GetString(0).startswith("Milica Milić")
    assert dlg.handle_special_key(wx.WXK_DOWN, dlg.recipient)
    assert dlg.handle_special_key(wx.WXK_RETURN, dlg.recipient)
    assert not dlg.suggestions.is_shown()
    assert (dlg.recipient.GetValue(), dlg.phone.GetValue(), dlg.address.GetValue(), dlg.city.GetValue()) == (
        "Milica Milić", "064 555 444", "Kralja Petra 3", "Valjevo")
    assert dlg.recipient_id == r.id
    dlg.postage.SetValue("200")
    dlg.tracking.SetValue("11112222")
    assert dlg.save()
    with db.session() as s:
        assert s.get(Shipment, dlg.saved_id).recipient_id == r.id
    dlg.Destroy()


def test_unsaved_form_asks_before_closing(frame, db, monkeypatch):
    _add_company(frame, db, "Firma U")
    asked = []
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: asked.append(a[1]) or False)
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    assert not dlg.is_dirty()
    assert dlg.cancel()  # bez izmena: zatvara se bez pitanja
    assert asked == []
    dlg.recipient.SetValue("Nešto")
    assert dlg.is_dirty()
    assert not dlg.cancel()  # korisnik je odgovorio „Ne“: forma ostaje otvorena
    assert asked and "nisu sačuvani" in asked[0]
    dlg.Destroy()


# --- izmena, kopiranje, brisanje, statusi -------------------------------------
def test_edit_copy_delete_through_main_window(frame, db, no_dialogs):
    _add_company(frame, db, "Firma I")
    sid = _add_shipment(frame, db, "Original", article="Knjiga", address="Ulica 5", city="Niš")
    frame.refresh([sid])
    assert frame.selected_ids() == [sid]

    from dnevnik.services.shipments import copy_input, shipment_to_input

    with db.session() as s:
        initial = shipment_to_input(s, sid)
    dlg = ShipmentDialog(frame, db, None, shipment_id=sid, initial=initial)
    assert dlg.GetTitle() == "Izmena pošiljke"
    assert dlg.prefix.GetStringSelection() == "688001" and dlg.tracking.GetValue() == "12345678"
    assert (dlg.article.GetValue(), dlg.address.GetValue(), dlg.city.GetValue()) == ("Knjiga", "Ulica 5", "Niš")
    dlg.article.SetValue("Dve knjige")
    dlg.delivery.SetSelection(list(DeliveryStatus).index(DeliveryStatus.DELIVERED))
    assert dlg.save()
    dlg.Destroy()
    frame.after_change([sid])
    assert frame.grid.GetCellValue(0, col("article")) == "Dve knjige"
    assert frame.grid.GetCellValue(0, col("delivery_status")) == "Isporučena"

    with db.session() as s:
        copy = copy_input(s, sid)
    dlg = ShipmentDialog(frame, db, None, initial=copy)
    assert dlg.GetTitle() == "Nova pošiljka (kopija)"
    assert dlg.tracking.GetValue() == "" and dlg.recipient.GetValue() == "Original"
    dlg.tracking.SetValue("87654321")
    assert dlg.save()
    copy_id = dlg.saved_id
    dlg.Destroy()
    frame.after_change([copy_id])
    assert frame.grid.GetNumberRows() == 2

    frame.select_rows([0, 1])
    assert sorted(frame.selected_ids()) == sorted([sid, copy_id])
    frame.on_delete(None)  # potvrda je u testu uvek „Da“
    assert frame.grid.GetNumberRows() == 0
    with db.session() as s:
        assert s.get(Shipment, sid).is_deleted


def test_pickup_checkbox_and_group_status(frame, db, no_dialogs):
    _add_company(frame, db, "Firma K")
    a = _add_shipment(frame, db, "Prvi")
    b = _add_shipment(frame, db, "Drugi", tracking="22223333")
    frame.refresh([])
    row_a = [r.id for r in frame.table.rows].index(a)
    assert frame.grid.GetCellValue(row_a, col("picked_up")) == ""
    assert frame.grid.GetCellValue(row_a, col("sent_date")) == ""
    frame.toggle_pickup(row_a)
    assert frame.grid.GetCellValue(row_a, col("picked_up")) == "1"
    # datum slanja se odmah vidi u tabeli (prijava vlasnika za 1.0.1: tek posle osvežavanja)
    assert frame.grid.GetCellValue(row_a, col("sent_date")) == date.today().strftime("%d.%m.%Y.")
    # Ponovni klik ne poništava preuzimanje (zahtev vlasnika 2026-12-10): poruka upućuje na Izmenu / Čeka kurira.
    assert not frame.toggle_pickup(row_a)
    assert frame.grid.GetCellValue(row_a, col("picked_up")) == "1"
    assert frame.grid.GetCellValue(row_a, col("sent_date")) == date.today().strftime("%d.%m.%Y.")
    frame.grid.SelectRow(row_a)
    frame.set_pickup_selected(False)  # meni „Čeka kurira“ i dalje poništava
    assert frame.grid.GetCellValue(row_a, col("picked_up")) == ""
    assert frame.grid.GetCellValue(row_a, col("sent_date")) == ""
    assert frame.toggle_pickup(row_a)
    frame.change_status([a, b], None, DeliveryStatus.PROBLEM)
    assert {frame.grid.GetCellValue(r, col("delivery_status")) for r in range(2)} == {"Problem sa isporukom"}
    with db.session() as s:
        assert len(status_history(s, a)) == 4  # kvačica, Čeka kurira, kvačica i isporuka
        assert len(status_history(s, b)) == 1
    dlg = ShipmentFinanceDialog(frame, db, a, "Prvi")
    assert dlg.count == 4 and dlg.status_list.GetItemText(0, 1) == "Isporuka"
    dlg.Destroy()

    frame.pickup_choice.SetSelection(1)  # Čeka kurira
    frame._on_status_filter()
    assert [r.id for r in frame.table.rows] == [b]
    assert frame.view_choice.GetStringSelection() == "Čekaju preuzimanje"
    frame.reset_filters()
    assert frame.grid.GetNumberRows() == 2


def test_filters_and_preset_views(frame, db):
    _add_company(frame, db, "Firma V")
    first = _add_shipment(frame, db, "Prvi")
    second = _add_shipment(frame, db, "Drugi", tracking="33334444")
    from dnevnik.services.shipments import set_delivery_status

    with db.session() as s:
        set_delivery_status(s, [first], DeliveryStatus.DELIVERED)
    frame.apply_view(3)  # Nisu isporučene
    assert [r.id for r in frame.table.rows] == [second]
    frame.apply_view(0)
    assert frame.grid.GetNumberRows() == 2
    frame.date_from.SetValue("01.01.2000.")
    frame.date_to.SetValue(date.today().strftime("%d.%m.%Y."))
    frame.refresh()
    assert frame.grid.GetNumberRows() == 2
    frame.date_from.SetValue("01.01.2999.")
    frame.refresh()
    assert frame.grid.GetNumberRows() == 0
    frame.reset_filters()
    frame.courier_choice.SetSelection(frame.courier_choice.FindString("BEX"))
    frame.refresh()
    assert frame.grid.GetNumberRows() == 0


def test_column_visibility_is_saved(frame, db):
    idx = col("note")
    frame.set_column_visible(idx, False)
    assert not frame.grid.IsColShown(idx)
    second = MainFrame(db)
    assert not second.grid.IsColShown(idx)
    second.set_column_visible(idx, True)
    second.Destroy()
    third = MainFrame(db)
    assert third.grid.IsColShown(idx)
    third.Destroy()


def test_copy_tracking_number(frame, db, no_dialogs):
    _add_company(frame, db, "Firma C")
    sid = _add_shipment(frame, db, "Kopija broja")
    frame.refresh([sid])
    assert frame.copy_tracking_numbers() == "688 001/12345678"


# --- šifarnici -------------------------------------------------------------------
def test_companies_dialog_edit_and_archive(frame, db, monkeypatch):
    cid = _add_company(frame, db, "Firma Arhiva")
    dlg = CompaniesDialog(frame, db)
    assert dlg.list.GetItemCount() == 1
    dlg.select_id(cid)
    assert dlg.archive_button.GetLabel() == "Arhiviraj"
    dlg.set_archived(cid, True)
    assert dlg.list.GetItemText(0, 4) == "Arhivirana"
    assert dlg.archive_button.GetLabel() == "Vrati iz arhive"
    dlg.Destroy()
    frame.reload_choices()
    assert "Firma Arhiva (arhivirana)" in frame.company_choice.GetItems()
    edit = CompanyDialog(frame, db, cid)
    assert edit.name.GetValue() == "Firma Arhiva"
    edit.city.SetValue("Kragujevac")
    assert edit.save()
    edit.Destroy()


def test_couriers_dialog_and_new_format(frame, db, no_dialogs):
    dlg = CourierDialog(frame, db)
    dlg.name.SetValue("Moj Kurir")
    dlg.prefixes.SetValue("55")
    dlg.number_format.SetValue("##-######")
    assert dlg.save()
    new_id = dlg.courier_id
    dlg.Destroy()
    lst = CouriersDialog(frame, db)
    assert "Moj Kurir" in [lst.list.GetItemText(i) for i in range(lst.list.GetItemCount())]
    lst.Destroy()
    edit = CourierDialog(frame, db, new_id)
    assert (edit.prefixes.GetValue(), edit.number_format.GetValue()) == ("55", "##-######")
    edit.number_format.SetValue("abc")
    assert not edit.save()
    edit.Destroy()
    assert no_dialogs


def test_recipients_dialog_search_and_history(frame, db):
    _add_company(frame, db, "Firma R")
    _add_shipment(frame, db, "Zoran Zorić", phone="061 222 333")
    dlg = RecipientDialog(frame, db)
    dlg.name.SetValue("Ivana Ivić")
    dlg.phone.SetValue("062 111 000")
    assert dlg.save()
    dlg.Destroy()
    lst = RecipientsDialog(frame, db)
    assert lst.list.GetItemCount() == 2
    lst.search.SetValue("zor")
    lst.reload()
    assert lst.list.GetItemCount() == 1 and lst.list.GetItemText(0) == "Zoran Zorić"
    rid = lst.ids[0]
    lst.Destroy()
    hist = RecipientShipmentsDialog(frame, db, rid, "Zoran Zorić")
    assert hist.count == 1
    hist.Destroy()


# --- primer broja ------------------------------------------------------------------
def test_tracking_hint_shows_courier_example(frame, db):
    _add_company(frame, db, "Firma H")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    names = [c[1] for c in dlg.couriers]
    for name, hint in [("City Express", "ostatak broja (8 cifara), npr. 12345678"),
                       ("Post Express", "ostatak broja, npr. 123456789RS"),
                       ("BEX", "npr. 206897445"),
                       ("D Express", "npr. CE0000172147"),
                       ("AKS", "")]:
        dlg.courier.SetSelection(names.index(name))
        dlg._update_prefixes()
        assert dlg.tracking.GetHint() == hint, name
    dlg.Destroy()


def test_courier_dialog_example_field(frame, db, no_dialogs):
    dlg = CourierDialog(frame, db)
    dlg.name.SetValue("Kurir Primer")
    dlg.prefixes.SetValue("55")
    dlg.number_format.SetValue("##-######")
    dlg.example.SetValue("55123456")
    assert dlg.save()
    new_id = dlg.courier_id
    dlg.Destroy()
    edit = CourierDialog(frame, db, new_id)
    assert edit.example.GetValue() == "55-123456"
    edit.example.SetValue("99")
    assert not edit.save()
    edit.Destroy()
    lst = CouriersDialog(frame, db)
    row = [lst.list.GetItemText(i) for i in range(lst.list.GetItemCount())].index("Kurir Primer")
    assert lst.list.GetItemText(row, 3) == "55-123456"
    lst.Destroy()


# --- mali ekrani ---------------------------------------------------------------------
def test_form_scrolls_on_small_screen(frame, db, monkeypatch):
    """Na niskom ekranu forma pošiljke ne izlazi van ekrana: polja se skroluju, dugmad ostaju vidljiva."""
    _add_company(frame, db, "Firma S")
    monkeypatch.setattr(dialogs, "screen_area", lambda win: wx.Rect(0, 0, 800, 500))
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.Show()
    assert dlg.GetSize().height <= 500
    assert dlg.panel.GetVirtualSize().height > dlg.panel.GetClientSize().height  # ima šta da se skroluje
    ok = dlg.ok_button.GetPosition().y + dlg.ok_button.GetSize().height
    assert ok <= dlg.GetClientSize().height
    dlg.Destroy()


def test_main_window_wraps_on_narrow_screen(frame):
    """Na uskom prozoru dugmad i filteri prelaze u sledeći red umesto da nestanu desno."""
    frame.SetSize(frame.GetMinSize())
    frame.Layout()
    width = frame.GetClientSize().width
    controls = [w for w in frame.GetChildren()[0].GetChildren()
                if isinstance(w, (wx.Button, wx.CheckBox, wx.Choice, wx.SearchCtrl)) and w.IsShown()]
    assert controls
    assert all(w.GetPosition().x + w.GetSize().width <= width for w in controls)


# --- finansije -----------------------------------------------------------------------
def test_invoice_and_payout_through_main_window(frame, db, no_dialogs, monkeypatch):
    _add_company(frame, db, "Firma Fin")
    a = _add_shipment(frame, db, "Prvi", postage="300,00")  # otkup 1.000,00
    b = _add_shipment(frame, db, "Drugi", postage="200,00", tracking="22223333", cod="")
    frame.refresh([])
    assert "nefakturisano 500,00" in frame.status.GetStatusText(1)
    pos = {r.id: i for i, r in enumerate(frame.table.rows)}
    assert frame.grid.GetCellValue(pos[a], col("invoice_status")) == "Nije fakturisano"
    assert frame.grid.GetCellValue(pos[b], col("cod_status")) == ""

    # Faktura za obe pošiljke; druga delimično.
    frame.select_rows([pos[a], pos[b]])
    dlg = DocumentDialog(frame, db, True, shipment_ids=frame.selected_ids())
    assert dlg.grid.GetNumberRows() == 2 and dlg.total == Decimal("500.00")
    dlg.number.SetValue("F-77")
    row_b = [it.shipment_id for it in dlg.items].index(b)
    dlg.set_amount(row_b, "50,00")
    assert dlg.total == Decimal("350.00")
    assert dlg.save()
    dlg.Destroy()
    frame.refresh([])
    pos = {r.id: i for i, r in enumerate(frame.table.rows)}
    assert frame.grid.GetCellValue(pos[a], col("invoice_status")) == "Fakturisano"
    assert frame.grid.GetCellValue(pos[b], col("invoice_status")) == "Delimično fakturisano"
    assert "nefakturisano 150,00" in frame.status.GetStatusText(1)

    # Pregled „Nisu fakturisane“ i filter.
    frame.apply_view([n for n, _f in PRESET_VIEWS].index("Nisu fakturisane"))
    assert [r.id for r in frame.table.rows] == [b]
    assert frame.invoice_choice.GetStringSelection() == "Nije ili delimično fakturisano"
    frame.reset_filters()

    # Isplata otkupa: pošiljka bez otkupa se odbija, sa otkupom prolazi.
    pos = {r.id: i for i, r in enumerate(frame.table.rows)}
    frame.select_rows([pos[b]])
    assert not frame.new_document(False)
    assert no_dialogs and "nema otkupa" in no_dialogs[-1][0]
    payout = DocumentDialog(frame, db, False, shipment_ids=[a])
    assert payout.save()
    payout.Destroy()
    frame.refresh([])
    pos = {r.id: i for i, r in enumerate(frame.table.rows)}
    assert frame.grid.GetCellValue(pos[a], col("cod_status")) == "Isplaćen"

    # Brisanje pošiljke sa fakture nije dozvoljeno.
    frame.select_rows([pos[a]])
    assert frame.delete([a]) == 0
    assert "fakturi" in no_dialogs[-1][0]

    # Spisak faktura: izmena i brisanje.
    docs = DocumentsDialog(frame, db, True, None, None)
    assert docs.list.GetItemCount() == 1 and docs.list.GetItemText(0, 1) == "F-77"
    docs.select_id(docs.ids[0])
    docs.delete(docs.ids[0])
    assert docs.list.GetItemCount() == 0 and docs.changed
    docs.Destroy()
    frame.refresh([])
    pos = {r.id: i for i, r in enumerate(frame.table.rows)}
    assert frame.grid.GetCellValue(pos[b], col("invoice_status")) == "Nije fakturisano"

    hist = ShipmentFinanceDialog(frame, db, a, "Prvi")
    assert hist.documents_list.GetItemCount() == 1  # ostala je isplata otkupa
    assert hist.finance_list.GetItemCount() == 3  # faktura dodata, faktura obrisana, isplata
    hist.Destroy()


def test_document_dialog_validation(frame, db, no_dialogs):
    _add_company(frame, db, "Firma V")
    a = _add_shipment(frame, db, "Prvi", postage="300,00")
    dlg = DocumentDialog(frame, db, True, shipment_ids=[a])
    assert not dlg.save()  # nema broja fakture
    dlg.number.SetValue("F-1")
    dlg.set_amount(0, "999,00")
    assert not dlg.save()  # više od poštarine
    assert any("veći od preostalog" in e for e in no_dialogs[-1])
    dlg.set_amount(0, "100,00")
    dlg.doc_date.SetValue("31.02.2026.")
    assert not dlg.save()
    dlg.doc_date.SetValue("01.12.2026.")
    assert dlg.save()
    dlg.Destroy()


# --- statistika -----------------------------------------------------------------------
def test_statistics_dialog_opens_filtered_list(frame, db, no_dialogs):
    from dnevnik.services.stats import GROUPINGS
    from dnevnik.ui.stats import StatisticsDialog

    _add_company(frame, db, "Firma St")
    a = _add_shipment(frame, db, "Prvi", postage="300,00")  # otkup 1.000,00
    b = _add_shipment(frame, db, "Drugi", postage="200,00", tracking="22223333", cod="")
    frame.change_status([a], None, DeliveryStatus.DELIVERED)
    dlg = StatisticsDialog(frame, db, frame.current_company_id(), None)
    assert dlg.tile_text("count") == "2"
    assert dlg.tile_text("delivered") == "1"
    assert dlg.tile_text("not_invoiced") == "500,00 RSD"
    assert dlg.tile_text("cod_unpaid") == "1.000,00 RSD"
    assert dlg.list.GetItemCount() == 2  # City Express + red „Ukupno“
    assert dlg.list.GetItemText(0) == "City Express" and dlg.list.GetItemText(1) == "Ukupno"
    dlg.grouping.SetSelection([k for k, _l in GROUPINGS].index("delivery"))
    dlg.reload()
    labels = [dlg.list.GetItemText(i) for i in range(dlg.list.GetItemCount())]
    assert labels == ["U transportu", "Isporučena", "Ukupno"]
    dlg.open_row(labels.index("U transportu"))
    chosen = dlg.chosen_filter
    dlg.Destroy()
    frame.show_filter(chosen)
    assert [r.id for r in frame.table.rows] == [b]
    assert frame.delivery_choice.GetStringSelection() == "U transportu"
    assert frame.view_choice.GetStringSelection() == "U transportu"

    dlg = StatisticsDialog(frame, db, None, None)
    dlg.open_tile("cod_unpaid")
    frame.show_filter(dlg.chosen_filter)
    dlg.Destroy()
    assert [r.id for r in frame.table.rows] == [a]
    assert frame.view_choice.GetStringSelection() == "Otkupi nisu isplaćeni"
    assert frame.delivery_choice.GetSelection() == 0  # ranije postavljen filter je poništen


def test_app_icon(frame):
    from dnevnik.paths import icon_path
    from dnevnik.ui.widgets import set_app_icon

    assert icon_path().exists()
    bundle = wx.IconBundle(str(icon_path()), wx.BITMAP_TYPE_ICO)
    assert bundle.GetIconCount() >= 4
    assert set_app_icon(frame)


# --- izveštaji i uvoz -------------------------------------------------------------------
def test_columns_dialog_and_report(frame, db, no_dialogs, tmp_path):
    from openpyxl import load_workbook

    from dnevnik.ui.data_io import ColumnsDialog

    _add_company(frame, db, "Firma Iz")
    _add_shipment(frame, db, "Prvi")
    frame.set_column_visible(col("note"), False)
    keys = frame.visible_column_keys()
    assert "note" not in keys and "invoice_status" in keys
    dlg = ColumnsDialog(frame, "Kolone", keys)
    labels = [dlg.list.GetString(i) for i in range(dlg.list.GetCount())]
    assert not dlg.list.IsChecked(labels.index("Napomena"))
    dlg.set_all(False)
    dlg.list.Check(labels.index("Primalac"))
    dlg.list.Check(labels.index("Fakturisanje"))
    assert dlg.chosen() == ["rb", "recipient_name", "invoice_status"]
    dlg.Destroy()
    assert frame.make_report("xlsx", tmp_path / "r.xlsx", ["rb", "recipient_name", "invoice_status"])
    ws = load_workbook(tmp_path / "r.xlsx").active
    assert [c.value for c in ws[5] if c.value] == ["Rb.", "Primalac", "Fakturisanje"]
    assert ws.cell(row=6, column=3).value == "Nije fakturisano"
    assert frame.make_report("pdf", tmp_path / "r.pdf", keys)
    assert (tmp_path / "r.pdf").read_bytes().startswith(b"%PDF")


def test_import_dialog(frame, db, no_dialogs, tmp_path):
    from openpyxl import Workbook

    from dnevnik.ui.data_io import ImportDialog

    _add_company(frame, db, "Firma Uv")
    wb = Workbook()
    wb.active.append(["Datum slanja", "Kurir", "Primalac", "Poštarina"])
    wb.active.append(["01.12.2026", "BEX", "Uvezeni Primalac", "250"])
    wb.active.append(["01.12.2026", "Nepoznat", "Loš red", "250"])
    wb.save(tmp_path / "u.xlsx")
    dlg = ImportDialog(frame, db, frame.current_company_id())
    assert dlg.load(tmp_path / "u.xlsx")
    assert dlg.grid.GetNumberRows() == 2
    assert dlg.grid.GetCellValue(0, 1) == "Novo" and dlg.grid.GetCellValue(1, 1) == "Greška"
    assert "novo: 1" in dlg.info.GetLabel() and "greške: 1" in dlg.info.GetLabel()
    assert dlg.import_button.IsEnabled()
    assert dlg.on_import()
    assert dlg.result.created == 1 and dlg.imported
    assert dlg.grid.GetCellValue(0, 1) == "Duplikat"  # posle upisa
    assert not dlg.import_button.IsEnabled()
    dlg.Destroy()
    frame.after_change([])
    assert "Uvezeni Primalac" in [r.recipient_name for r in frame.table.rows]


# --- rezervne kopije ------------------------------------------------------------------
def test_backup_dialog_restore_and_settings(frame, db, no_dialogs, tmp_path):
    from dnevnik.ui.backup import BackupDialog

    _add_company(frame, db, "Firma Bk")
    _add_shipment(frame, db, "Pre kopije")
    target = tmp_path / "kopije"
    target.mkdir()
    dlg = BackupDialog(frame, db, frame.set_database)
    copy = dlg.backup_to(target)
    assert copy and dlg.list.GetItemCount() == 1
    assert dlg.list.GetItemText(0, 1) == "Ručna kopija" and dlg.list.GetItemText(0, 2) == "U redu"
    _add_shipment(frame, db, "Posle kopije", tracking="22223333")
    assert frame.grid.GetNumberRows() == 2
    # Neispravan fajl se odbija pre bilo kakve izmene.
    bad = tmp_path / "los.sqlite3"
    bad.write_text("x")
    assert not dlg.restore_from(bad)
    assert dlg.restore_from(copy)
    assert frame.db is dlg.db and frame.db is not db
    assert [r.recipient_name for r in frame.table.rows] == ["Pre kopije"]
    kinds = [dlg.list.GetItemText(i, 1) for i in range(dlg.list.GetItemCount())]
    assert kinds[:2] == ["Vraćanje baze", "Kopija pre vraćanja"]
    # Podešavanja automatske kopije.
    dlg.auto.SetValue(True)
    dlg.folder.SetPath(str(tmp_path / "auto"))
    dlg.keep.SetValue(3)
    assert dlg.save_settings()
    # Sažmi i proveri: kopija pre sažimanja ide u folder automatskih kopija, podaci ostaju.
    assert dlg.on_compact()
    assert dlg.list.GetItemText(0, 1) == "Sažimanje i provera" and dlg.list.GetItemText(0, 2) == "U redu"
    assert dlg.list.GetItemText(1, 1) == "Kopija pre sažimanja"
    assert len(list((tmp_path / "auto").glob("dnevnik_pre_sazimanja_*.sqlite3"))) == 1
    frame.refresh([])
    assert [r.recipient_name for r in frame.table.rows] == ["Pre kopije"]
    dlg.Destroy()
    assert frame.close_with_backup()
    assert len(list((tmp_path / "auto").glob("dnevnik_auto_*.sqlite3"))) == 1
    frame.db.close()


def test_deleted_shipments_dialog_restores(frame, db, no_dialogs):
    from dnevnik.ui.deleted import DeletedShipmentsDialog

    _add_company(frame, db, "Firma Obr")
    a = _add_shipment(frame, db, "Prvi")
    b = _add_shipment(frame, db, "Drugi", tracking="22223333")
    frame.refresh([])
    assert frame.delete([a, b]) == 2
    assert frame.grid.GetNumberRows() == 0
    dlg = DeletedShipmentsDialog(frame, db, frame.current_company_id(), "Firma Obr")
    assert dlg.list.GetItemCount() == 2 and not dlg.restore_button.IsEnabled()
    dlg.list.Select(dlg.ids.index(a))
    dlg.update_buttons()
    assert dlg.restore_button.IsEnabled()
    assert dlg.on_restore() == 1  # potvrda je u testu uvek „Da“
    assert dlg.ids == [b] and dlg.restored == [a]
    dlg.Destroy()
    frame.after_change([a])
    assert [r.id for r in frame.table.rows] == [a] and frame.selected_ids() == [a]


def test_documents_dialog_pdf(frame, db, no_dialogs, tmp_path):
    _add_company(frame, db, "Firma Pdf")
    a = _add_shipment(frame, db, "Prvi", postage="300,00")
    dlg = DocumentDialog(frame, db, True, shipment_ids=[a])
    dlg.number.SetValue("F 1/26")
    assert dlg.save()
    dlg.Destroy()
    docs = DocumentsDialog(frame, db, True, None, None)
    assert not docs.pdf_button.IsEnabled()
    docs.select_id(docs.ids[0])
    assert docs.pdf_button.IsEnabled()
    assert docs.default_pdf_name(docs.ids[0]) == "faktura_F_1_26_City_Express.pdf"
    assert docs.write_pdf(docs.ids[0], tmp_path / "f.pdf")
    assert (tmp_path / "f.pdf").read_bytes().startswith(b"%PDF")
    docs.Destroy()


def test_column_order_is_saved_and_used_in_reports(frame, db):
    from dnevnik.ui.data_io import ColumnsDialog

    default = frame.column_order()
    frame.grid.SetColPos(col("note"), 2)  # kao prevlačenje „Napomena“ odmah iza Rb. (mesto 0: kolona sa kućicama)
    frame.save_column_order()
    assert frame.column_order()[:2] == ["rb", "note"]
    assert frame.visible_column_keys()[0] == "note"
    dlg = ColumnsDialog(frame, "Kolone", frame.visible_column_keys(), frame.column_order())
    assert dlg.chosen()[:2] == ["rb", "note"]
    dlg.Destroy()
    second = MainFrame(db)
    assert second.column_order()[:2] == ["rb", "note"]
    second.reset_column_order()
    assert second.column_order() == default
    second.Destroy()
    third = MainFrame(db)
    assert third.column_order() == default
    third.Destroy()


def test_unknown_column_order_setting_is_ignored(frame, db):
    frame._save_setting("column_order", "nepoznata|city|rb")
    second = MainFrame(db)
    assert second.column_order()[:2] == ["city", "rb"]  # ostale kolone idu redom posle
    assert sorted(second.column_order()) == sorted(frame.column_order())
    second.Destroy()


def _header_mouse(frame, kind, x, down):
    """Miš nad zaglavljem tabele: isti događaji kao pravi miš, obrađuje ih wx Grid."""
    win = frame.grid.GetGridColLabelWindow()
    event = wx.MouseEvent(kind)
    event.SetPosition(wx.Point(x, frame.grid.GetColLabelSize() // 2))
    event.SetLeftDown(down)
    event.SetEventObject(win)
    win.GetEventHandler().ProcessEvent(event)


def _header_x(frame, key):
    return frame.grid.GetColLeft(col(key)) + 20


def _settle():
    for _ in range(3):
        wx.SafeYield()


def test_column_drag_with_mouse_moves_and_saves_order(frame, db):
    """Korak 9 (greška u 0.2.0/0.2.1): prevlačenje zaglavlja mišem premešta kolonu, ne sortira, i redosled se pamti."""
    start = _header_x(frame, "recipient_name")
    target = frame.grid.GetColLeft(frame.grid.GetColAt(2)) + 5  # iza Rb. (mesto 0: kolona sa kućicama)
    _header_mouse(frame, wx.wxEVT_LEFT_DOWN, start, True)
    for x in range(start, target, -15):
        _header_mouse(frame, wx.wxEVT_MOTION, x, True)
    _header_mouse(frame, wx.wxEVT_LEFT_UP, target, False)
    _settle()
    assert frame.column_order()[:2] == ["rb", "recipient_name"]
    assert frame.sort_key == "id"  # prevlačenje ne sortira
    with db.session() as s:
        assert get_setting(s, "column_order", "").split("|")[:2] == ["rb", "recipient_name"]
    second = MainFrame(db)
    assert second.column_order()[:2] == ["rb", "recipient_name"]
    second.Destroy()


def test_header_click_with_mouse_sorts(frame, db):
    _add_company(frame, db, "Firma K")
    for name in ["Bojan", "Ana", "Ceca"]:
        _add_shipment(frame, db, name)
    c, x = col("recipient_name"), _header_x(frame, "recipient_name")
    order = frame.column_order()
    _header_mouse(frame, wx.wxEVT_LEFT_DOWN, x, True)
    _header_mouse(frame, wx.wxEVT_LEFT_UP, x, False)
    _settle()
    assert [frame.grid.GetCellValue(r, c) for r in range(3)] == ["Ana", "Bojan", "Ceca"]
    _header_mouse(frame, wx.wxEVT_LEFT_DOWN, x, True)
    _header_mouse(frame, wx.wxEVT_LEFT_UP, x, False)
    _settle()
    assert [frame.grid.GetCellValue(r, c) for r in range(3)] == ["Ceca", "Bojan", "Ana"]
    assert frame.column_order() == order  # klik ne premešta kolonu


# --- FAZA 3a/3b: stranica za praćenje i provera statusa ---------------------------
def _set_clipboard(text):
    assert wx.TheClipboard.Open()
    try:
        wx.TheClipboard.SetData(wx.TextDataObject(text))
    finally:
        wx.TheClipboard.Close()


def _clipboard_text():
    data = wx.TextDataObject()
    assert wx.TheClipboard.Open()
    try:
        wx.TheClipboard.GetData(data)
    finally:
        wx.TheClipboard.Close()
    return data.GetText()


@pytest.fixture
def opened_pages(monkeypatch):
    from dnevnik.ui import status_check as status_check_ui

    pages = []
    monkeypatch.setattr(status_check_ui, "launch_browser", lambda url: pages.append(url) or True)
    return pages


def test_open_tracking_page_copies_number(frame, db, no_dialogs, opened_pages):
    _add_company(frame, db, "Firma P")
    sid = _add_shipment(frame, db, "Ana", tracking="12345678")
    frame.select_rows([0])
    assert frame.open_tracking_page()
    assert opened_pages == ["https://www.cityexpress.rs/pracenje-posiljke"]
    # City Express: samo broj posle početka 688001 (početak se na stranici bira iz padajućeg menija)
    assert _clipboard_text() == "12345678"
    assert frame.status.GetStatusText(0) == ("Broj 12345678 je kopiran — na stranici kurira izaberite 688001, "
                                             "pa nalepite ga (Ctrl+V).")
    assert sid


def test_open_tracking_page_without_number_shows_message(frame, db, no_dialogs, opened_pages, monkeypatch):
    messages = []
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text) or wx.OK)
    _add_company(frame, db, "Firma Q")
    _add_shipment(frame, db, "Bojan", tracking="")
    frame.select_rows([0])
    assert not frame.open_tracking_page()
    assert opened_pages == [] and "nema broj" in messages[-1]


def test_status_check_dialog_walks_through_shipments(frame, db, no_dialogs, opened_pages):
    from dnevnik.services.shipments import status_history
    from dnevnik.ui.status_check import StatusCheckDialog

    _add_company(frame, db, "Firma R")
    first = _add_shipment(frame, db, "Ana", tracking="11111111")
    second = _add_shipment(frame, db, "Bojan", tracking="22222222")
    dlg = StatusCheckDialog(frame, db, [first, second])
    dlg.Show()
    assert dlg.index == 0 and _clipboard_text() == "11111111"  # broj prve se kopira odmah
    assert dlg.save_button.GetLabel() == "Upiši i sledeća"
    assert dlg.open_page() and opened_pages == ["https://www.cityexpress.rs/pracenje-posiljke"]
    dlg.picked_up.SetValue(True)
    dlg.delivery.SetSelection(list(DeliveryStatus).index(DeliveryStatus.DELIVERED))
    assert dlg.save_current() == 2
    assert dlg.index == 1 and _clipboard_text() == "22222222"  # prelazi na sledeću i kopira njen broj
    assert dlg.list.GetItemText(0, 5) == f"Isporučena ({date.today():%d.%m.%Y.})"
    assert (dlg.save_button.GetLabel(), dlg.skip_button.GetLabel()) == ("Upiši i zatvori", "Zatvori bez izmene")
    dlg.skip()  # poslednja: prozor se zatvara
    assert not dlg.IsShown() and dlg.GetReturnCode() == wx.ID_OK
    assert dlg.changed_ids == [first]
    dlg.select(0)  # izbor ranije pošiljke vraća obične nazive dugmadi
    assert dlg.save_button.GetLabel() == "Upiši i sledeća"
    dlg.select(1)
    dlg.Show()
    dlg.delivery.SetSelection(list(DeliveryStatus).index(DeliveryStatus.RETURNED))
    assert dlg.save_current() == 1  # upis poslednje takođe zatvara prozor
    assert not dlg.IsShown() and dlg.changed_ids == [first, second]
    dlg.Destroy()
    with db.session() as s:
        sources = {h.source for h in status_history(s, first)}
        assert "Provera statusa kod kurira" in sources
        assert any(h.source == "Provera statusa kod kurira" for h in status_history(s, second))


def test_status_check_from_main_window_refreshes(frame, db, no_dialogs, opened_pages, monkeypatch):
    from dnevnik.ui import status_check as status_check_ui

    _add_company(frame, db, "Firma S2")
    _add_shipment(frame, db, "Ana", tracking="33333333")

    def fake_modal(dlg):
        dlg.delivery.SetSelection(list(DeliveryStatus).index(DeliveryStatus.RETURNED))
        dlg.save_current()
        return wx.ID_CLOSE

    monkeypatch.setattr(status_check_ui.StatusCheckDialog, "ShowModal", fake_modal)
    frame.select_rows([0])
    assert len(frame.on_status_check()) == 1
    assert frame.table.rows[0].delivery_status == DeliveryStatus.RETURNED.value


def test_status_check_dialog_courier_without_page(frame, db, no_dialogs, opened_pages):
    from dnevnik.ui.status_check import StatusCheckDialog

    _add_company(frame, db, "Firma T")
    sid = _add_shipment(frame, db, "Ceca", tracking="")
    dlg = StatusCheckDialog(frame, db, [sid])
    assert not dlg.open_button.IsEnabled() and "nema broj" in dlg.hint.GetLabel()
    assert dlg.save_button.IsEnabled()  # status može da se upiše i bez stranice
    dlg.Destroy()
    empty = StatusCheckDialog(frame, db, [])
    assert not empty.save_button.IsEnabled() and "Nema pošiljaka" in empty.title.GetLabel()
    empty.Destroy()


def test_status_check_copy_number_button(frame, db, no_dialogs, opened_pages):
    """Predlog vlasnika (4d, stavka 7.3): broj se kopira dugmetom, bez ponovnog otvaranja stranice kurira."""
    from dnevnik.ui.status_check import StatusCheckDialog

    _add_company(frame, db, "Firma K")
    first = _add_shipment(frame, db, "Ana", tracking="66666666")
    second = _add_shipment(frame, db, "Bojan", tracking="77777777")
    empty = _add_shipment(frame, db, "Ceca", tracking="")
    dlg = StatusCheckDialog(frame, db, [first, second, empty])
    assert dlg.copy_button.GetLabel() == "Kopiraj broj" and dlg.copy_button.IsEnabled()
    _set_clipboard("nešto drugo")
    dlg.copy_button.Command(wx.CommandEvent(wx.wxEVT_BUTTON))  # klik
    assert _clipboard_text() == "66666666" and opened_pages == []  # stranica se ne otvara
    assert "66666666" in dlg.hint.GetLabel()
    dlg.skip()
    _set_clipboard("nešto drugo")
    assert dlg.copy_number() and _clipboard_text() == "77777777"
    dlg.skip()  # pošiljka bez broja: nema šta da se kopira
    assert not dlg.copy_button.IsEnabled() and not dlg.copy_number()
    dlg.Destroy()


def test_courier_dialog_tracking_page_field(frame, db, no_dialogs):
    dlg = CourierDialog(frame, db)
    dlg.name.SetValue("Kurir Stranica")
    dlg.tracking_url.SetValue("https://kurir.rs/pracenje")
    assert dlg.save()
    cid = dlg.courier_id
    dlg.Destroy()
    edit = CourierDialog(frame, db, cid)
    assert edit.tracking_url.GetValue() == "https://kurir.rs/pracenje"
    edit.tracking_url.SetValue("kurir.rs")
    assert not edit.save()
    edit.Destroy()


class _BusyClipboard:
    """Clipboard koji je zauzet prvih `busy` pokušaja (kao kada ga drži drugi program na Windows-u)."""

    def __init__(self, busy):
        self.busy, self.opens, self.data, self.log_enabled = busy, 0, None, []

    def Open(self):  # noqa: N802 - isti nazivi kao wx.Clipboard
        self.opens += 1
        return self.opens > self.busy

    def SetData(self, obj):  # noqa: N802
        self.log_enabled.append(wx.Log.IsEnabled())  # wx poruke o grešci moraju biti isključene
        self.data = obj.GetText()
        return True

    def Flush(self):  # noqa: N802
        return True

    def Close(self):  # noqa: N802
        pass


def test_status_check_copies_number_once_per_shipment(frame, db, no_dialogs, monkeypatch):
    """v0.3.0 je kopirao dvaput zaredom; na Windows-u je drugi pokušaj nalazio zauzet clipboard i javljao grešku."""
    from dnevnik.ui import status_check as status_check_ui

    _add_company(frame, db, "Firma U")
    ids = [_add_shipment(frame, db, n, tracking=t) for n, t in [("Ana", "44444444"), ("Bojan", "55555555")]]
    copies = []
    real = status_check_ui.copy_to_clipboard
    monkeypatch.setattr(status_check_ui, "copy_to_clipboard", lambda text: copies.append(text) or real(text))
    dlg = status_check_ui.StatusCheckDialog(frame, db, ids)
    assert copies == ["44444444"]
    dlg.save_current()
    assert copies == ["44444444", "55555555"]
    dlg.list.Select(0)  # klik na red u spisku
    assert copies[-1] == "44444444" and len(copies) == 3
    dlg.Destroy()


def test_busy_clipboard_is_retried_without_error(app, monkeypatch):
    from dnevnik.ui import status_check as status_check_ui

    monkeypatch.setattr(status_check_ui, "CLIPBOARD_WAIT_MS", 0)
    clip = _BusyClipboard(busy=2)
    monkeypatch.setattr(status_check_ui, "_clipboard", lambda: clip)
    assert status_check_ui.copy_to_clipboard("688001")
    assert clip.opens == 3 and clip.data == "688001" and clip.log_enabled == [False]
    always = _BusyClipboard(busy=99)
    monkeypatch.setattr(status_check_ui, "_clipboard", lambda: always)
    assert not status_check_ui.copy_to_clipboard("688001")
    assert always.opens == status_check_ui.CLIPBOARD_TRIES


def test_status_check_with_busy_clipboard_shows_number_without_error(frame, db, no_dialogs, opened_pages,
                                                                    monkeypatch):
    from dnevnik.ui import status_check as status_check_ui

    messages = []
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text) or wx.OK)
    monkeypatch.setattr(status_check_ui, "CLIPBOARD_WAIT_MS", 0)
    monkeypatch.setattr(status_check_ui, "_clipboard", lambda: _BusyClipboard(busy=99))
    _add_company(frame, db, "Firma V")
    sid = _add_shipment(frame, db, "Ana", tracking="66666666")
    dlg = status_check_ui.StatusCheckDialog(frame, db, [sid])
    assert "izaberite 688001, pa prepišite ga ručno: 66666666" in dlg.hint.GetLabel()
    assert dlg.open_page() and "ručno" in dlg.hint.GetLabel()  # stranica se ipak otvara
    dlg.delivery.SetSelection(list(DeliveryStatus).index(DeliveryStatus.DELIVERED))
    assert dlg.save_current() == 1  # upis ne zavisi od clipboard-a
    assert messages == []
    dlg.Destroy()
    frame.refresh()
    frame.select_rows([0])
    assert frame.open_tracking_page() and "ručno" in frame.status.GetStatusText(0)
    assert frame.copy_tracking_numbers() == "" and "zauzet" in frame.status.GetStatusText(0)
    assert messages == []


# --- FAZA 4b: Pomoć — O programu i ažuriranja ----------------------------------------
def test_help_menu_items(frame):
    bar = frame.GetMenuBar()
    help_menu = bar.GetMenu(bar.FindMenu("Pomoć"))
    labels = [i.GetItemLabelText() for i in help_menu.GetMenuItems() if not i.IsSeparator()]
    assert labels == ["Korisničko uputstvo", "Izmene po verzijama…", "Proveri ažuriranja…",
                      "Proveravaj ažuriranja pri pokretanju", "O programu…"]


def test_manual_opens_in_browser(frame):
    from dnevnik.paths import manual_path

    opened = []
    frame.launch_manual = lambda url: opened.append(url) or True
    assert frame.on_manual()
    assert opened == [manual_path().as_uri()] and opened[0].startswith("file://")


def test_manual_menu_paths_exist_in_program(frame):
    """Svaka putanja „Meni → Stavka“ iz uputstva mora postojati u meniju programa (pravilo 5)."""
    import html
    import re

    from dnevnik.paths import manual_path

    text = manual_path().read_text(encoding="utf-8")
    bar = frame.GetMenuBar()
    menus = {bar.GetMenuLabelText(i): [item.GetItemLabelText() for item in bar.GetMenu(i).GetMenuItems()
                                       if not item.IsSeparator()] for i in range(bar.GetMenuCount())}
    paths = [html.unescape(m) for m in re.findall(r'<span class="meni">([^<]*→[^<]*)</span>', text)]
    assert len(paths) > 20
    for path in paths:
        menu, item = [part.strip() for part in path.split("→")]
        assert menu in menus, path
        assert item in menus[menu], f"{path} — u meniju „{menu}“: {menus[menu]}"


def test_about_dialog_shows_author_rights_and_icon(frame, db):
    from dnevnik import __version__
    from dnevnik.ui.about import AboutDialog, copyright_text

    dlg = AboutDialog(frame, db)
    assert dlg.author.GetLabel() == "Autor: Milan Janković"
    assert dlg.copyright.GetLabel() == copyright_text()  # tekuća godina; tekst po godinama je proveren ispod
    assert __version__ in dlg.version.GetLabel()
    bitmap = dlg.icon.GetBitmap()
    assert bitmap.IsOk() and bitmap.GetWidth() >= 96
    links = dlg.folder_links
    assert links["db"].GetLabel() == str(db.path) and "rezervne-kopije" in links["backup"].GetLabel()
    dlg.Destroy()
    assert copyright_text(date(2026, 12, 31)) == "© 2026 Milan Janković. Sva prava zadržana."
    assert copyright_text(date(2027, 1, 1)) == "© 2026–2027 Milan Janković. Sva prava zadržana."
    assert copyright_text(date(2028, 1, 1)) == "© 2026–2028 Milan Janković. Sva prava zadržana."


def test_about_dialog_contact_email(frame, db, monkeypatch):
    """Zahtev vlasnika: kontakt (e-mail) u prozoru „O programu“; klik otvara novu poruku ili kopira adresu."""
    from dnevnik.ui.about import CONTACT_EMAIL, AboutDialog

    assert CONTACT_EMAIL == "crazy.cuparac@gmail.com"
    dlg = AboutDialog(frame, db)
    assert dlg.contact.GetLabel() == CONTACT_EMAIL and dlg.contact.GetURL() == f"mailto:{CONTACT_EMAIL}"
    opened, copied, messages = [], [], []
    dlg.launch = lambda url: opened.append(url) or True
    dlg.copy_text = lambda text: copied.append(text) or True
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text) or wx.OK)
    dlg.contact.ProcessEvent(wx.adv.HyperlinkEvent(dlg.contact, dlg.contact.GetId(), dlg.contact.GetURL()))
    assert opened == [f"mailto:{CONTACT_EMAIL}"] and copied == [] and messages == []  # klik kao korisnik
    dlg.launch = lambda url: False  # nema programa za e-poštu
    assert not dlg.write_email()
    assert copied == [CONTACT_EMAIL] and "kopirana" in messages[-1] and CONTACT_EMAIL in messages[-1]
    dlg.Destroy()


def test_about_dialog_folder_links_open_folders(frame, db, monkeypatch):
    """Zahtev vlasnika (15.1): putanje u „O programu“ su linkovi koji otvaraju folder."""
    from dnevnik.services.backup import auto_settings
    from dnevnik.ui.about import AboutDialog

    dlg = AboutDialog(frame, db)
    opened, messages = [], []
    dlg.launch_folder = lambda path: opened.append(path) or True
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text) or wx.OK)
    link = dlg.folder_links["db"]
    link.ProcessEvent(wx.adv.HyperlinkEvent(link, link.GetId(), link.GetURL()))  # klik kao korisnik
    assert opened == [str(db.path.parent)] and messages == []
    with db.session() as s:
        backup = auto_settings(s, db.path).folder
    link = dlg.folder_links["backup"]
    if not backup.is_dir():  # pre prve automatske kopije folder ne postoji: poruka umesto otvaranja
        link.ProcessEvent(wx.adv.HyperlinkEvent(link, link.GetId(), link.GetURL()))
        assert len(opened) == 1 and "još ne postoji" in messages[-1]
        backup.mkdir(parents=True)
    link.ProcessEvent(wx.adv.HyperlinkEvent(link, link.GetId(), link.GetURL()))
    assert opened[-1] == str(backup)
    dlg.Destroy()


def _update_info(version="9.0.0", platform="windows-x86"):
    import hashlib

    from dnevnik.services import updates as u

    data = b"novi program"
    name = f"DnevnikBrzePoste-{version}-{platform}.exe"
    releases = u.parse_releases([{
        "tag_name": f"v{version}", "body": "Šta je novo", "published_at": "2026-12-07T10:00:00Z",
        "html_url": f"{u.RELEASE_PAGE_PREFIX}tag/v{version}",
        "assets": [{"name": name, "size": len(data), "browser_download_url": f"{u.DOWNLOAD_PREFIX}v{version}/{name}",
                    "digest": "sha256:" + hashlib.sha256(data).hexdigest()}]}])
    return u.check_for_update("0.4.0", fetch=lambda: releases, platform=platform)


def test_check_updates_latest_version_message(frame, monkeypatch):
    from dnevnik.services import updates as u
    from dnevnik.ui import updates as updates_ui

    messages = []
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text) or wx.OK)
    monkeypatch.setattr(updates_ui, "check_for_update",
                        lambda: u.UpdateInfo((9, 9, 9), _update_info().latest, "windows-x86"))
    frame.on_check_updates()
    assert "Imate najnoviju verziju" in messages[-1]

    def offline():
        raise u.UpdateError("Nema veze sa GitHub-om.")

    monkeypatch.setattr(updates_ui, "check_for_update", offline)
    frame.on_check_updates()
    assert messages[-1] == "Nema veze sa GitHub-om."


def test_update_dialog_without_self_update_opens_release_page(frame, monkeypatch):
    from dnevnik.ui import updates as updates_ui

    info = _update_info()
    dlg = updates_ui.UpdateDialog(frame, info, self_update=False)  # npr. macOS ili izvorni kod
    assert dlg.download_button is None and "9.0.0" in dlg.GetChildren()[0].GetLabel()
    dlg.Destroy()
    dlg = updates_ui.UpdateDialog(frame, info, self_update=True)
    assert dlg.download_button is not None and info.asset.name in dlg.hint.GetLabel()
    dlg.Destroy()

    pages = []
    monkeypatch.setattr(updates_ui, "check_for_update", lambda: info)
    monkeypatch.setattr(updates_ui, "launch_browser", lambda url: pages.append(url) or True)
    monkeypatch.setattr(updates_ui.UpdateDialog, "ShowModal", lambda self: updates_ui.ID_PAGE)
    frame.on_check_updates()
    assert pages == ["https://github.com/cuparac/Dnevnik-brze-poste/releases/tag/v9.0.0"]


def test_update_dialog_shows_only_changes_of_newer_versions(frame):
    from dnevnik.services import changes
    from dnevnik.ui import updates as updates_ui

    info = _update_info()
    log = ("## 9.0.0 — 07.12.2026.\n- Nova **funkcija**.\n\n## 0.5.0 — 01.12.2026.\n- Preskočena verzija.\n\n"
           "## 0.4.0 — 01.11.2026.\n- Već instalirana.\n")
    info.latest.notes = "Opis.\n\n" + changes.release_notes(log, "9.0.0") + "\n\n| Fajl | Za |\n|---|---|\n"
    dlg = updates_ui.UpdateDialog(frame, info, self_update=True)
    text = dlg.changes_text
    assert text.startswith("Verzija 9.0.0 (07.12.2026.)") and "Nova funkcija." in text
    assert "Preskočena verzija." in text and "Već instalirana" not in text
    assert "**" not in text and "|" not in text and "Opis" not in text
    dlg.Destroy()


def test_update_choose_skipped_version(frame, monkeypatch):
    """1.2.8: nude se samo verzije novije od korisnikove; bira se koja se preuzima, a najnovija je unapred izabrana."""
    from dnevnik.services import changes
    from dnevnik.services import updates as u
    from dnevnik.ui import updates as updates_ui

    log = "".join(f"## 1.2.{i} — 0{i + 1}.12.2026.\n- Izmena {i}.\n\n" for i in (4, 3, 2, 1, 0))

    def item(i, platform="windows-x86"):
        name = f"DnevnikBrzePoste-1.2.{i}-{platform}.exe"
        return {"tag_name": f"v1.2.{i}", "body": changes.release_notes(log, f"1.2.{i}"),
                "published_at": f"2026-12-0{i + 1}T10:00:00Z", "html_url": f"{u.RELEASE_PAGE_PREFIX}tag/v1.2.{i}",
                "assets": [{"name": name, "size": 5, "browser_download_url": f"{u.DOWNLOAD_PREFIX}v1.2.{i}/{name}",
                            "digest": "sha256:" + "0" * 64}]}

    releases = u.parse_releases([item(2), item(4), item(0), item(3, "windows-x64"), item(1)])
    info = u.check_for_update("1.2.1", fetch=lambda: releases, platform="windows-x86")
    assert [r.version_text for r in info.choices] == ["1.2.4", "1.2.2"]  # bez 1.2.1, starijih i one bez programa
    assert u.check_for_update("1.2.4", fetch=lambda: releases, platform="windows-x86").choices == []
    dlg = updates_ui.UpdateDialog(frame, info, self_update=True)
    assert dlg.version.GetStrings() == ["1.2.4 (najnovija, preporučeno)", "1.2.2 (objavljena 03.12.2026.)"]
    assert dlg.chosen_info().asset.name.endswith("1.2.4-windows-x86.exe") and dlg.older_note.GetLabel() == ""
    assert "Izmena 4" in dlg.notes.GetValue() and "Izmena 1" not in dlg.notes.GetValue()
    dlg.version.SetSelection(1)
    dlg.version.ProcessEvent(wx.CommandEvent(wx.wxEVT_CHOICE, dlg.version.GetId()))
    assert dlg.chosen_info().asset.name.endswith("1.2.2-windows-x86.exe") and "1.2.2-windows" in dlg.hint.GetLabel()
    assert "Izmena 2" in dlg.notes.GetValue() and "Izmena 4" not in dlg.notes.GetValue()
    assert "Nema ispravke" in dlg.older_note.GetLabel()
    dlg.Destroy()
    dlg = updates_ui.UpdateDialog(frame, u.check_for_update("1.2.2", fetch=lambda: releases, platform="windows-x86"), True)
    assert dlg.version is None  # samo jedna novija: nema šta da se bira
    dlg.Destroy()

    # izabrana verzija stvarno ide na preuzimanje, i sa klika i pri pokretanju; podsećanje važi za najnoviju
    downloads = []
    monkeypatch.setattr(updates_ui, "check_for_update", lambda: info)
    monkeypatch.setattr(u, "can_self_update", lambda: True)
    monkeypatch.setattr(updates_ui, "download_with_progress", lambda p, asset, folder: downloads.append(asset.name))
    monkeypatch.setattr(updates_ui.UpdateDialog, "ShowModal",
                        lambda self: self.version.SetSelection(1) or updates_ui.ID_DOWNLOAD)
    frame.on_check_updates()
    assert frame.on_startup_update(info) == "ažuriraj"
    assert downloads == ["DnevnikBrzePoste-1.2.2-windows-x86.exe"] * 2
    monkeypatch.setattr(wx, "MessageBox", lambda *a, **k: wx.OK)
    monkeypatch.setattr(updates_ui.UpdateDialog, "ShowModal",
                        lambda self: self.version.SetSelection(1) or updates_ui.ID_REMIND)
    assert frame.on_startup_update(info) == "podseti"
    with frame.db.session() as s:
        assert u.reminder(s)[0] == "1.2.4"


def test_update_download_then_restart_after_close(app, db, tmp_path, monkeypatch, no_dialogs):
    from dnevnik.services import updates as u
    from dnevnik.ui import main_window
    from dnevnik.ui import updates as updates_ui

    info = _update_info()
    downloaded = tmp_path / info.asset.name
    calls = []

    def fake_download(asset, folder, progress=None):
        assert progress(6, 12) and progress(12, 12)  # prozor napretka radi
        downloaded.write_bytes(b"novi program")
        return downloaded

    monkeypatch.setattr(updates_ui, "check_for_update", lambda: info)
    monkeypatch.setattr(updates_ui, "download_asset", fake_download)
    monkeypatch.setattr(updates_ui.UpdateDialog, "ShowModal", lambda self: updates_ui.ID_DOWNLOAD)
    monkeypatch.setattr(u, "can_self_update", lambda: True)
    monkeypatch.setattr(u, "download_dir", lambda: tmp_path)
    old = tmp_path / "DnevnikBrzePoste-0.4.1-windows-x86.exe"  # stara verzija u istom folderu

    f = MainFrame(db)
    f.program_path = old
    f.popen = lambda command, **kw: calls.append((command, bool(db_closed)))
    db_closed = []
    original_close = db.close
    monkeypatch.setattr(db, "close", lambda: db_closed.append(True) or original_close())
    f.Show()
    monkeypatch.setattr(main_window, "confirm", lambda *a, **k: pytest.fail("ažuriranje ne pita ništa posle preuzimanja"))
    f.on_check_updates()
    # nova verzija se pokreće tek posle zatvaranja baze i dobija staru da je obriše
    assert calls == [([str(downloaded), "--obrisi-staru", str(old)], True)]
    for _ in range(5):  # wx uklanja zatvoren prozor u sledećem trenutku mirovanja
        wx.Yield()
    assert not f  # stara verzija je zatvorena
    assert list((db.path.parent / "rezervne-kopije").glob("dnevnik_auto_*.sqlite3"))  # automatska kopija


def test_installed_version_updates_with_installer(app, db, tmp_path, monkeypatch, no_dialogs):
    """FAZA 4e: instalirana verzija preuzima instalaciju u privremeni folder i pokreće je posle zatvaranja baze."""
    import hashlib

    from dnevnik.services import updates as u
    from dnevnik.ui import updates as updates_ui

    data = b"instalacija"
    names = ["DnevnikBrzePoste-9.0.0-windows-x86.exe", "DnevnikBrzePoste-9.0.0-windows-x86-setup.exe"]
    releases = u.parse_releases([{
        "tag_name": "v9.0.0", "body": "", "published_at": "2026-12-07T10:00:00Z",
        "html_url": f"{u.RELEASE_PAGE_PREFIX}tag/v9.0.0",
        "assets": [{"name": n, "size": len(data), "browser_download_url": f"{u.DOWNLOAD_PREFIX}v9.0.0/{n}",
                    "digest": "sha256:" + hashlib.sha256(data).hexdigest()} for n in names]}])
    info = u.check_for_update("0.4.0", fetch=lambda: releases, platform="windows-x86", installed=True)
    temp = tmp_path / "privremeno"
    folders, calls = [], []

    def fake_download(asset, folder, progress=None):
        folders.append(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / asset.name
        path.write_bytes(data)
        return path

    labels = []
    real_init = updates_ui.UpdateDialog.__init__

    def spy_init(self, *a, **k):
        real_init(self, *a, **k)
        labels.append((self.download_button.GetLabel(), self.hint.GetLabel()))

    monkeypatch.setattr(updates_ui.UpdateDialog, "__init__", spy_init)
    monkeypatch.setattr(updates_ui, "check_for_update", lambda: info)
    monkeypatch.setattr(updates_ui, "download_asset", fake_download)
    monkeypatch.setattr(updates_ui.UpdateDialog, "ShowModal", lambda self: updates_ui.ID_DOWNLOAD)
    monkeypatch.setattr(u, "can_self_update", lambda: True)
    monkeypatch.setattr(u, "installer_dir", lambda: temp)
    monkeypatch.setattr(u, "download_dir", lambda: pytest.fail("portable folder se ne koristi"))
    f = MainFrame(db)
    db_closed = []
    original_close = db.close
    monkeypatch.setattr(db, "close", lambda: db_closed.append(True) or original_close())
    f.popen = lambda command, **kw: calls.append((command, bool(db_closed)))
    f.Show()
    f.on_check_updates()
    setup = temp / "DnevnikBrzePoste-9.0.0-windows-x86-setup.exe"
    assert labels[0][0] == "Preuzmi i instaliraj" and "instalira" in labels[0][1]
    assert folders == [temp]
    assert calls == [([str(setup), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], True)]
    for _ in range(5):
        wx.Yield()
    assert not f


def test_update_restart_keeps_old_when_downloaded_elsewhere(frame, tmp_path, monkeypatch, no_dialogs):
    calls = []
    frame.popen = lambda command, **kw: calls.append(command)
    (tmp_path / "program").mkdir()
    frame.program_path = tmp_path / "program" / "DnevnikBrzePoste-0.4.1-windows-x86.exe"
    frame._launch_new_version(tmp_path / "DnevnikBrzePoste-0.5.0-windows-x86.exe")  # npr. u Preuzimanja
    assert calls == [[str(tmp_path / "DnevnikBrzePoste-0.5.0-windows-x86.exe"), "--posle-azuriranja"]]


def test_download_progress_fixed_width_and_abort(app, frame):
    from dnevnik.services.updates import Asset
    from dnevnik.ui import updates as updates_ui

    asset = Asset("DnevnikBrzePoste-0.5.0-windows-x86.exe", "https://x", 30 * 1024 * 1024, None)
    dlg = updates_ui.DownloadProgress(frame, asset)
    dlg.Show()
    width = dlg.GetSize().width
    dlg.show_progress(1024, asset.size)
    assert "0.0 MB od 30.0 MB (0 %)" == dlg.detail.GetLabel()
    dlg.show_progress(29 * 1024 * 1024, asset.size)
    assert "(96 %)" in dlg.detail.GetLabel() and dlg.report(29 * 1024 * 1024, asset.size)
    assert dlg.gauge.GetValue() == 966 and dlg.GetSize().width == width  # veličina se ne menja
    dlg._abort()
    assert not dlg.report(30 * 1024 * 1024, asset.size)  # „Prekini“ zaustavlja preuzimanje
    dlg.Destroy()


def test_download_runs_in_thread_and_can_be_stopped(frame, tmp_path, monkeypatch):
    """1.2.8: preuzimanje ide u pomoćnoj niti; „Prekini“ reaguje i dok veza stoji, a greška se prikazuje."""
    import threading

    from dnevnik.services.updates import Asset, UpdateError
    from dnevnik.ui import updates as updates_ui

    asset = Asset("DnevnikBrzePoste-0.5.0-windows-x86.exe", "https://x", 100, None)
    main, messages, windows = threading.get_ident(), [], []
    monkeypatch.setattr(wx, "MessageBox", lambda msg, *a, **k: messages.append(msg) or wx.OK)

    class Progress(updates_ui.DownloadProgress):
        def __init__(self, *a):
            super().__init__(*a)
            windows.append(self)

    monkeypatch.setattr(updates_ui, "DownloadProgress", Progress)
    pressed = threading.Event()

    def stalled(asset, folder, progress=None):
        assert threading.get_ident() != main and progress(10, 100)
        assert pressed.wait(10), "prozor nije reagovao"
        if not progress(20, 100):
            raise UpdateError("Preuzimanje je prekinuto.")
        return folder / asset.name

    def press_stop():
        button = windows[-1].cancel
        button.ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId()))
        pressed.set()

    monkeypatch.setattr(updates_ui, "download_asset", stalled)
    wx.CallLater(100, press_stop)
    assert updates_ui.download_with_progress(frame, asset, tmp_path) is None
    assert messages == ["Preuzimanje je prekinuto."] and frame.IsEnabled()
    monkeypatch.setattr(updates_ui, "download_asset", lambda a, folder, progress=None: folder / a.name)
    assert updates_ui.download_with_progress(frame, asset, tmp_path) == tmp_path / asset.name

    def broken(asset, folder, progress=None):
        raise ValueError("greška u programu")

    monkeypatch.setattr(updates_ui, "download_asset", broken)
    with pytest.raises(ValueError):  # neočekivana greška se ne guta (ide u dnevnik grešaka)
        updates_ui.download_with_progress(frame, asset, tmp_path)


def test_update_restart_cancelled_when_close_vetoed(frame, tmp_path, monkeypatch, no_dialogs):
    calls = []
    frame.popen = lambda command, **kw: calls.append(command)
    monkeypatch.setattr(frame, "close_with_backup", lambda: False)  # korisnik odustao od zatvaranja
    assert not frame.restart_into(tmp_path / "novi.exe")
    assert calls == [] and frame.launch_after_close is None and frame.IsShown()


# --- izgled: sistemski / svetli / tamni ---------------------------------------------------
def test_appearance_menu_saved_and_restored(frame, db, monkeypatch):
    from dnevnik.ui import appearance

    asked = []
    monkeypatch.setattr(frame, "ask_restart", lambda language: asked.append(language) or False)  # „Kasnije“
    applied = []
    monkeypatch.setattr(appearance, "apply_now", lambda app, value: applied.append(value) or appearance.RESTART)
    assert frame.appearance_items[appearance.default_appearance()].IsChecked()  # podrazumevano
    assert appearance.default_appearance("win32") == appearance.LIGHT
    assert appearance.default_appearance("darwin") == appearance.SYSTEM
    assert frame.set_appearance(appearance.DARK) == appearance.RESTART
    assert applied == [appearance.DARK] and asked == [False]
    with db.session() as s:
        assert appearance.saved_appearance(s) == appearance.DARK
    other = MainFrame(db)  # novi prozor (npr. posle ponovnog pokretanja) prikazuje sačuvan izbor
    assert other.appearance_items[appearance.DARK].IsChecked()
    other.Destroy()


def test_appearance_menu_lists_three_choices(frame):
    bar = frame.GetMenuBar()
    file_menu = bar.GetMenu(bar.FindMenu("Datoteka"))
    look = next(i for i in file_menu.GetMenuItems() if i.GetItemLabelText() == "Izgled").GetSubMenu()
    assert [i.GetItemLabelText() for i in look.GetMenuItems()] == [
        "Sistemski (kao operativni sistem)", "Svetli", "Tamni"]


class _FakeApp:
    def __init__(self, result=None):
        self.calls = []
        self.result = wx.App.AppearanceResult.Ok if result is None else result

    def MSWEnableDarkMode(self, flags):
        self.calls.append(("msw", flags))
        return True

    def SetAppearance(self, value):
        self.calls.append(("set", value))
        return self.result


def test_apply_appearance_on_windows():
    from dnevnik.ui import appearance

    app = _FakeApp()
    assert appearance.apply_at_startup(app, appearance.LIGHT, "win32") == appearance.APPLIED
    assert app.calls == []  # svetli = kao do sada, ništa se ne uključuje
    appearance.apply_at_startup(app, appearance.DARK, "win32")
    appearance.apply_at_startup(app, appearance.SYSTEM, "win32")
    assert app.calls == [("msw", wx.PyApp.DarkMode_Always), ("msw", wx.PyApp.DarkMode_Auto)]
    assert appearance.apply_now(app, appearance.DARK, "win32") == appearance.RESTART


def test_apply_appearance_on_macos():
    from dnevnik.ui import appearance

    app = _FakeApp()
    assert appearance.apply_now(app, appearance.DARK, "darwin") == appearance.APPLIED
    assert app.calls == [("set", wx.App.Appearance.Dark)]
    assert appearance.apply_now(_FakeApp(wx.App.AppearanceResult.CannotChange), appearance.LIGHT,
                                "darwin") == appearance.RESTART
    assert appearance.apply_at_startup(_FakeApp(wx.App.AppearanceResult.Failure), appearance.SYSTEM,
                                       "darwin") == appearance.FAILED


def test_colours_follow_dark_background(app, monkeypatch):
    from dnevnik.ui import appearance, data_io

    monkeypatch.setattr(appearance, "is_dark", lambda: True)
    monkeypatch.setattr(data_io, "is_dark", lambda: True)
    bg, fg = appearance.tile_colours()
    assert bg.GetLuminance() < 0.5 < fg.GetLuminance()  # svetao tekst na tamnoj pozadini
    assert appearance.error_field_bg().GetLuminance() < 0.5
    row_bg, row_fg = data_io.action_colours(data_io.ACTION_NEW)
    assert row_bg.GetLuminance() < 0.5 and row_fg == wx.WHITE
    monkeypatch.setattr(appearance, "is_dark", lambda: False)
    monkeypatch.setattr(data_io, "is_dark", lambda: False)
    bg, fg = appearance.tile_colours()
    assert bg.GetLuminance() > 0.5 > fg.GetLuminance()
    assert data_io.action_colours(data_io.ACTION_ERROR)[1] == wx.BLACK


# --- kućice za označavanje (Prikaz → Kućice za označavanje) --------------------------------
class _FakeGridEvent:
    """Imitira wx.grid.GridEvent (ima ControlDown/ShiftDown, nema CmdDown) i, za razmak, wx.KeyEvent."""

    def __init__(self, row=-1, col=-1, key=None, modifiers=False):
        self.row, self.col, self.key, self.modifiers, self.skipped = row, col, key, modifiers, False

    def GetRow(self):
        return self.row

    def GetCol(self):
        return self.col

    def GetKeyCode(self):
        return self.key

    def CmdDown(self):
        if self.key is None:
            raise AttributeError("GridEvent nema CmdDown")
        return False

    def ControlDown(self):
        return self.modifiers

    def ShiftDown(self):
        return False

    def HasAnyModifiers(self):
        return self.modifiers

    def Skip(self, skip=True):
        self.skipped = skip


def _three_shipments(frame, db):
    _add_company(frame, db, "Kućice")
    for name, number in (("Prvi", "11111111"), ("Drugi", "22222222"), ("Treći", "33333333")):
        assert _add_shipment(frame, db, name, tracking=number)
    assert frame.grid.GetNumberRows() == 3


def test_checkboxes_hidden_by_default_menu_shows_and_remembers(frame, db):
    from dnevnik.ui.shipment_table import SELECT_COL

    bar = frame.GetMenuBar()
    view = bar.GetMenu(bar.FindMenu("Prikaz"))
    assert [i.GetItemLabelText() for i in view.GetMenuItems()] == [
        "Pretraga", "", "Kućice za označavanje", "Prikaz po stranama",
        "Redosled po unosu (najnovije prvo)", "", "Donja traka"]
    assert not frame.checkboxes_shown() and not frame.checkbox_item.IsChecked()  # podrazumevano kao ranije
    frame.set_checkboxes(True)
    assert frame.checkboxes_shown() and frame.checkbox_item.IsChecked()
    assert frame.grid.GetColAt(0) == SELECT_COL and frame.grid.GetColAt(1) == 0  # ispred rednog broja
    second = MainFrame(db)  # izbor se pamti
    assert second.checkboxes_shown() and second.checkbox_item.IsChecked()
    second.set_checkboxes(False)
    second.Destroy()
    third = MainFrame(db)
    assert not third.checkboxes_shown()
    third.Destroy()


def test_checkbox_marks_row_without_losing_other_marks(frame, db):
    from dnevnik.ui.shipment_table import SELECT_COL

    _three_shipments(frame, db)
    frame.set_checkboxes(True)
    frame.grid.ClearSelection()
    ids = [r.id for r in frame.table.rows]
    for row in (0, 2):  # klik na kućicu, bez Ctrl-a
        frame._on_cell_click(_FakeGridEvent(row, SELECT_COL))
    assert frame.selected_ids() == [ids[0], ids[2]]
    assert [frame.table.GetValue(r, SELECT_COL) for r in range(3)] == ["1", "", "1"]  # kućice prate oznake
    frame._on_cell_click(_FakeGridEvent(0, SELECT_COL))  # ponovni klik skida oznaku samo tog reda
    assert frame.selected_ids() == [ids[2]]
    frame.grid.SetGridCursor(1, 1)
    event = _FakeGridEvent(key=wx.WXK_SPACE)
    frame._on_grid_key(event)  # razmak štiklira red na kome je kursor
    assert frame.selected_ids() == [ids[1], ids[2]] and not event.skipped
    frame.refresh()  # oznake ostaju posle osvežavanja tabele
    assert frame.selected_ids() == [ids[1], ids[2]]


def test_checkbox_header_marks_all_then_none_and_actions_use_marks(frame, db, no_dialogs):
    from dnevnik.ui.shipment_table import SELECT_COL

    _three_shipments(frame, db)
    frame.set_checkboxes(True)
    frame.grid.ClearSelection()
    frame._pressed_col, frame._col_moved = SELECT_COL, False
    frame._finish_label_click()  # klik na zaglavlje „Sve“
    assert len(frame.selected_ids()) == 3
    assert [frame.table.GetValue(r, SELECT_COL) for r in range(3)] == ["1", "1", "1"]
    frame._pressed_col, frame._col_moved = SELECT_COL, False
    frame._finish_label_click()  # ponovni klik poništava sve
    assert frame.selected_ids() == []
    frame._on_cell_click(_FakeGridEvent(1, SELECT_COL))
    marked = frame.selected_ids()
    frame.set_pickup_selected(True)  # postojeće radnje rade nad štikliranim pošiljkama
    with db.session() as s:
        assert [s.get(Shipment, i).picked_up for i in [r.id for r in frame.table.rows]].count(True) == 1
        assert s.get(Shipment, marked[0]).picked_up


def test_space_without_checkboxes_keeps_grid_behaviour(frame):
    event = _FakeGridEvent(key=wx.WXK_SPACE)
    frame._on_grid_key(event)
    assert event.skipped


def test_checkbox_column_stays_first_and_out_of_saved_settings(frame, db):
    from dnevnik.ui.shipment_table import SELECT_COL

    frame.set_checkboxes(True)
    frame.grid.SetColPos(col("note"), 0)  # druga kolona prevučena skroz levo
    frame.save_column_order()
    assert frame.grid.GetColAt(0) == SELECT_COL and frame.column_order()[0] == "note"
    assert "oznaka" not in frame.column_order() and "oznaka" not in frame.visible_column_keys()
    frame.set_column_visible(col("city"), False)
    with db.session() as s:
        assert get_setting(s, "hidden_columns", "") == "city"  # kućice se ne pamte kao sakrivena kolona
    frame.reset_column_order()
    assert frame.grid.GetColAt(0) == SELECT_COL and frame.column_order()[0] == "rb"


@pytest.mark.parametrize("saved", ["city|note", "Mesto|Napomena", "City|Note"])  # do 1.2.15: naziv na tadašnjem jeziku
def test_hidden_columns_survive_language_change(frame, db, saved):
    from dnevnik.services.settings import set_setting

    with db.session() as s:
        set_setting(s, "hidden_columns", saved)
        s.commit()
    other = main_window.MainFrame(db)
    try:
        assert not other.grid.IsColShown(col("city")) and not other.grid.IsColShown(col("note"))
        other.set_column_visible(col("note"), True)
        with db.session() as s:
            assert get_setting(s, "hidden_columns", "") == "city"
    finally:
        other.Destroy()


# --- prikaz po stranama (Prikaz → Prikaz po stranama) --------------------------------------
def _many_shipments(frame, db, count):
    from dnevnik.services.couriers import list_couriers
    from dnevnik.services.shipments import ShipmentInput, create_shipment

    company = _add_company(frame, db, "Strane")
    with db.session() as s:
        courier = next(c.id for c in list_couriers(s) if c.name == "BEX")
        for i in range(count):
            create_shipment(s, ShipmentInput(company_id=company, courier_id=courier, sent_date=date(2026, 3, 1),
                                             recipient_name=f"Primalac {i + 1:02d}", postage="300,00",
                                             tracking_number=""))
        s.commit()
    frame.sort_key, frame.sort_desc = "recipient_name", False
    frame.refresh()


def test_paged_view_off_by_default_shows_all(frame, db):
    _many_shipments(frame, db, 25)
    assert not frame.paged and not frame.pages_item.IsChecked() and not frame.pager.IsShown()
    assert frame.grid.GetNumberRows() == 25


def test_paged_view_pages_buttons_numbers_and_remembers(frame, db, monkeypatch):
    _many_shipments(frame, db, 25)
    monkeypatch.setattr(frame, "page_size", lambda: 10)  # koliko staje u tabelu (u testu stalno)
    frame.set_paged(True)
    assert frame.pager.IsShown() and frame.page_count() == 3 and frame.grid.GetNumberRows() == 10
    assert frame.page_label.GetLabel() == "Strana 1 od 3  ·  pošiljke 1–10 od 25"
    assert not frame.prev_button.IsEnabled() and frame.next_button.IsEnabled()
    frame.next_button.Command(wx.CommandEvent(wx.wxEVT_BUTTON))  # klik na „Sledeća ›“
    assert frame.page == 1 and frame.table.GetValue(0, 0) == "11"  # redni broj po unosu
    assert frame.table.GetValue(0, col("recipient_name")) == "Primalac 11"
    frame.last_button.Command(wx.CommandEvent(wx.wxEVT_BUTTON))
    assert frame.grid.GetNumberRows() == 5 and not frame.next_button.IsEnabled()
    assert frame.page_label.GetLabel() == "Strana 3 od 3  ·  pošiljke 21–25 od 25"
    assert frame.status.GetStatusText(0) == "Pošiljaka: 25"  # zbirovi su za ceo prikaz, ne za stranu
    frame.first_button.Command(wx.CommandEvent(wx.wxEVT_BUTTON))
    assert frame.page == 0
    frame.go_to_page(99)  # van opsega: poslednja strana
    assert frame.page == 2
    second = MainFrame(db)  # izbor se pamti
    assert second.paged and second.pages_item.IsChecked() and second.pager.IsShown()
    second.Destroy()
    frame.set_paged(False)
    assert frame.grid.GetNumberRows() == 25 and not frame.pager.IsShown()


def test_paged_view_opens_page_of_changed_shipment_and_exports_all(frame, db, monkeypatch, tmp_path, no_dialogs):
    _many_shipments(frame, db, 25)
    monkeypatch.setattr(frame, "page_size", lambda: 10)
    frame.set_paged(True)
    target = frame.all_rows[22].id
    frame.refresh(select_ids=[target])  # npr. posle izmene te pošiljke
    assert frame.page == 2 and frame.selected_ids() == [target]
    frame.go_to_page(0)
    assert frame.selected_ids() == []  # oznake važe za prikazanu stranu
    frame.toggle_all_marks()  # „Sve“ označava pošiljke na strani
    assert len(frame.selected_ids()) == 10
    assert frame.make_report("xlsx", tmp_path / "sve.xlsx")
    from openpyxl import load_workbook

    sheet = load_workbook(tmp_path / "sve.xlsx").active
    names = [c.value for row in sheet.iter_rows() for c in row if isinstance(c.value, str)]
    assert "Primalac 25" in names and "Primalac 01" in names  # izvoz sadrži sve pošiljke, ne samo stranu


def test_page_size_follows_table_height(frame, db):
    _many_shipments(frame, db, 60)
    frame.set_paged(True)
    for _ in range(3):
        wx.Yield()
    height = frame.grid.GetGridWindow().GetClientSize().height
    expected = max(1, height // frame.grid.GetDefaultRowSize())
    assert frame.page_size() == expected
    frame._repaginate()
    assert frame.grid.GetNumberRows() == min(expected, 60)


def test_click_beside_checkboxes_keeps_two_or_more_marks(frame, db):
    """Prijava vlasnika (0.4.3): slučajan klik na red poništavao je štiklirane pošiljke."""
    from dnevnik.ui.shipment_table import PICKED_UP_COL, SELECT_COL

    _three_shipments(frame, db)
    frame.set_checkboxes(True)
    frame.grid.ClearSelection()
    ids = [r.id for r in frame.table.rows]
    for row in (0, 2):
        frame._on_cell_click(_FakeGridEvent(row, SELECT_COL))
    event = _FakeGridEvent(1, col("recipient_name"))
    frame._on_cell_click(event)  # običan klik na drugi red
    assert frame.selected_ids() == [ids[0], ids[2]] and not event.skipped  # oznake ostaju
    assert frame.grid.GetGridCursorRow() == 1  # pomeren je samo kursor
    event = _FakeGridEvent(1, PICKED_UP_COL)
    frame._on_cell_click(event)  # kvačica „Preuzeto“ i dalje radi, oznake ostaju
    assert sorted(frame.selected_ids()) == sorted([ids[0], ids[2]])
    with db.session() as s:
        assert s.get(Shipment, ids[1]).picked_up
    event = _FakeGridEvent(1, col("recipient_name"), modifiers=True)
    frame._on_cell_click(event)  # uz Ctrl klik ide gridu kao ranije
    assert event.skipped


def test_click_selects_row_normally_with_one_mark_or_without_checkboxes(frame, db):
    from dnevnik.ui.shipment_table import SELECT_COL

    _three_shipments(frame, db)
    frame.set_checkboxes(True)
    frame.grid.ClearSelection()
    frame._on_cell_click(_FakeGridEvent(0, SELECT_COL))
    event = _FakeGridEvent(1, col("recipient_name"))
    frame._on_cell_click(event)  # jedna oznaka: klik bira red kao ranije (obrađuje grid)
    assert event.skipped
    frame.set_checkboxes(False)
    frame.select_rows([0, 2])
    event = _FakeGridEvent(1, col("recipient_name"))
    frame._on_cell_click(event)  # bez kućica: ponašanje kao ranije
    assert event.skipped


def _key(code, ctrl=False, shift=False):
    event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)  # pravi događaj tastera
    event.SetKeyCode(code)
    event.SetControlDown(ctrl)
    event.SetShiftDown(shift)
    return event


def test_arrows_move_cursor_and_keep_two_or_more_marks(frame, db):
    """Zahtev vlasnika: strelice biraju red (kursor), ali ne poništavaju štiklirane pošiljke."""
    from dnevnik.ui.shipment_table import SELECT_COL

    _three_shipments(frame, db)
    frame.set_checkboxes(True)
    frame.grid.ClearSelection()
    ids = [r.id for r in frame.table.rows]
    for row in (0, 2):
        frame._on_cell_click(_FakeGridEvent(row, SELECT_COL))
    frame.grid.SetGridCursor(0, col("recipient_name"))
    frame._on_grid_key(_key(wx.WXK_DOWN))
    assert frame.grid.GetGridCursorRow() == 1 and frame.selected_ids() == [ids[0], ids[2]]
    frame._on_grid_key(_key(wx.WXK_DOWN))
    frame._on_grid_key(_key(wx.WXK_DOWN))  # na poslednjem redu ostaje
    assert frame.grid.GetGridCursorRow() == 2
    frame._on_grid_key(_key(wx.WXK_PAGEUP))
    assert frame.grid.GetGridCursorRow() == 0
    frame._on_grid_key(_key(wx.WXK_RIGHT))  # sledeća vidljiva kolona, redom kao u tabeli
    assert frame.grid.GetGridCursorCol() == frame.grid.GetColAt(frame.grid.GetColPos(col("recipient_name")) + 1)
    frame._on_grid_key(_key(wx.WXK_HOME))
    assert frame.grid.GetGridCursorCol() == 0  # Rb. (kolona sa kućicama se preskače)
    frame._on_grid_key(_key(wx.WXK_LEFT))
    assert frame.grid.GetGridCursorCol() == 0
    frame._on_grid_key(_key(wx.WXK_SPACE))  # razmak i dalje štiklira red sa kursorom
    assert frame.selected_ids() == [ids[2]]


def test_arrows_behave_as_before_with_one_mark_or_shift(frame, db):
    from dnevnik.ui.shipment_table import SELECT_COL

    _three_shipments(frame, db)
    frame.set_checkboxes(True)
    frame.grid.ClearSelection()
    frame._on_cell_click(_FakeGridEvent(0, SELECT_COL))
    event = _key(wx.WXK_DOWN)
    frame._on_grid_key(event)  # jedna oznaka: tabela bira red kao ranije
    assert event.GetSkipped()
    frame._on_cell_click(_FakeGridEvent(2, SELECT_COL))
    event = _key(wx.WXK_DOWN, shift=True)
    frame._on_grid_key(event)  # Shift: proširivanje izbora radi tabela
    assert event.GetSkipped()


def test_window_size_and_position_remembered(frame, db):
    frame.Maximize(False)
    frame.SetSize(wx.Rect(60, 70, 900, 620))
    for _ in range(3):
        wx.Yield()
    frame.save_window_state()
    with db.session() as s:
        x, y, w, h, maximized = (int(v) for v in get_setting(s, "prozor").split(","))
    assert (w, h, maximized) == (900, 620, 0)
    second = MainFrame(db)
    assert second.GetSize() == wx.Size(900, 620) and not second.IsMaximized()
    assert second.GetPosition() == wx.Point(x, y)
    second.Destroy()


def test_window_maximized_remembered_with_normal_size(frame, db):
    frame._save_setting("prozor", "40,50,880,600,1")
    second = MainFrame(db)
    second.Show()
    for _ in range(3):
        wx.Yield()
    assert second.IsMaximized()
    assert second.window_state().endswith(",1")
    assert second.window_state().split(",")[2:4] == ["880", "600"]  # obična veličina za vraćanje iz uvećanja
    second.Destroy()


def test_window_state_invalid_or_off_screen(frame, db):
    frame._save_setting("prozor", "nije,ispravno")
    second = MainFrame(db)  # neispravan zapis: podrazumevana veličina
    assert second.GetSize().width > 0
    second.Destroy()
    frame._save_setting("prozor", "-30000,-30000,900,600,0")  # npr. isključen drugi monitor
    third = MainFrame(db)
    display = wx.Display(0).GetClientArea()
    assert display.Contains(third.GetRect().GetTopLeft()) and third.GetSize() == wx.Size(900, 600)
    third.Destroy()


def test_window_state_saved_on_close(app, db, monkeypatch, no_dialogs):
    import sqlite3

    f = MainFrame(db)
    f.Show()
    f.Maximize(False)
    f.SetSize(wx.Rect(80, 90, 940, 640))
    for _ in range(3):
        wx.Yield()
    monkeypatch.setattr(f, "close_with_backup", lambda: True)
    f.Close()
    for _ in range(5):
        wx.Yield()
    with sqlite3.connect(db.path) as con:
        value = con.execute("select value from setting where key='prozor'").fetchone()[0]
    assert value.split(",")[2:] == ["940", "640", "0"]


# --- širine kolona ------------------------------------------------------------------------
def test_column_widths_remembered_and_reset(frame, db):
    city = col("city")
    frame.grid.SetColSize(city, 230)
    frame.save_column_widths()
    with db.session() as s:
        assert get_setting(s, "column_widths") == "city:230"  # čuvaju se samo promenjene
    second = MainFrame(db)
    assert second.grid.GetColSize(city) == 230 and second.grid.GetColSize(col("note")) == COLUMNS[col("note")].width
    second.reset_column_widths()
    assert second.grid.GetColSize(city) == COLUMNS[city].width
    second.Destroy()
    third = MainFrame(db)
    assert third.grid.GetColSize(city) == COLUMNS[city].width
    third.Destroy()


def test_hidden_column_keeps_its_width(frame, db):
    city = col("city")
    frame.grid.SetColSize(city, 240)
    frame.save_column_widths()
    frame.set_column_visible(city, False)
    frame.grid.SetColSize(col("note"), 300)  # druga kolona promenjena dok je „Mesto“ skriveno
    frame.save_column_widths()
    with db.session() as s:
        assert sorted(get_setting(s, "column_widths").split("|")) == ["city:240", "note:300"]
    second = MainFrame(db)
    assert not second.grid.IsColShown(city)  # širina ne prikazuje skrivenu kolonu
    second.set_column_visible(city, True)
    assert second.grid.GetColSize(city) == 240
    second.reset_column_widths()  # i skrivena kolona dobija podrazumevanu širinu, ali ostaje skrivena
    second.set_column_visible(city, False)
    second.reset_column_widths()
    assert not second.grid.IsColShown(city)
    second.set_column_visible(city, True)
    assert second.grid.GetColSize(city) == COLUMNS[city].width
    second.Destroy()


def test_invalid_column_widths_setting_is_ignored(frame, db):
    frame._save_setting("column_widths", "nepostojeca:200|city:abc|note:5|address:210")
    second = MainFrame(db)
    assert second.grid.GetColSize(col("address")) == 210
    assert second.grid.GetColSize(col("city")) == COLUMNS[col("city")].width
    assert second.grid.GetColSize(col("note")) == COLUMNS[col("note")].width  # premala širina se ne prihvata
    second.Destroy()


def test_column_resize_with_mouse_is_saved(frame, db):
    """Prevlačenje ivice zaglavlja mišem (kao korisnik) menja širinu i pamti je."""
    name = col("recipient_name")
    edge = frame.grid.GetColRight(name) - 1
    _header_mouse(frame, wx.wxEVT_MOTION, edge, False)  # grid prepoznaje ivicu kolone
    _header_mouse(frame, wx.wxEVT_LEFT_DOWN, edge, True)
    for x in range(edge, edge + 61, 15):
        _header_mouse(frame, wx.wxEVT_MOTION, x, True)
    _header_mouse(frame, wx.wxEVT_LEFT_UP, edge + 60, False)
    _settle()
    width = frame.grid.GetColSize(name)
    assert width > COLUMNS[name].width
    with db.session() as s:
        assert f"recipient_name:{width}" in (get_setting(s, "column_widths") or "")
    assert frame.column_order() == [c.ident for c in COLUMNS if not c.select]  # nije premeštena ni sortirana
    assert frame.sort_col == 0  # promena širine ne sortira tabelu


# --- pitanje za otvaranje izveštaja ----------------------------------------------------
def test_report_offers_to_open_file(frame, db, monkeypatch, tmp_path, opened_files, previews):
    from dnevnik.ui import dialogs, main_window

    _add_company(frame, db, "Firma Iz")
    monkeypatch.setattr(wx, "MessageBox", lambda *a, **k: wx.OK)
    _add_shipment(frame, db, "Prvi")
    questions = []
    answer = {"value": False}

    def fake_confirm(parent, message, title="Potvrda"):
        questions.append(message)
        return answer["value"]

    monkeypatch.setattr(dialogs, "confirm", fake_confirm)
    monkeypatch.setattr(main_window.ColumnsDialog, "ShowModal", lambda self: wx.ID_OK)
    saved = {"PDF": tmp_path / "r.pdf", "Excel": tmp_path / "r.xlsx"}
    monkeypatch.setattr(frame, "_ask_save_path", lambda wildcard, name: saved[wildcard.split()[0]])
    frame._export("pdf")
    assert previews == [1] and saved["PDF"].read_bytes().startswith(b"%PDF")  # prvo pregled, pa čuvanje
    assert "Da li želite da ga otvorite?" in questions[-1] and str(tmp_path / "r.pdf") in questions[-1]
    assert opened_files == []  # „Ne“: fajl se ne otvara
    answer["value"] = True
    frame._export("xlsx")
    assert previews == [1]  # Excel nema pregled
    assert opened_files == [str(tmp_path / "r.xlsx")]
    warnings = []
    monkeypatch.setattr(dialogs, "open_file", lambda path: False)
    monkeypatch.setattr(wx, "MessageBox", lambda message, *a, **k: warnings.append(message) or wx.OK)
    assert not dialogs.offer_open(frame, tmp_path / "r.xlsx", "Sačuvano:", "Test")
    assert "nema programa" in warnings[-1]


def test_date_filter_calendar_button(frame, db, no_dialogs, monkeypatch):
    """Zahtev vlasnika (8.3): datum Od/Do se bira i u kalendaru, ne samo kucanjem."""
    from dnevnik.ui import widgets

    _add_company(frame, db, "Firma K")
    _add_shipment(frame, db, "Prvi")
    picks = iter([date(2999, 1, 1), date(2000, 1, 1)])

    class FakeCalendar:
        def __init__(self, parent, current):
            self.selected = next(picks)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def ShowModal(self):
            return wx.ID_OK

    monkeypatch.setattr(widgets, "CalendarDialog", FakeCalendar)
    button = frame.date_from.calendar_button
    # mala sličica kalendara umesto dugmeta sa tekstom (zahtev vlasnika 17.4)
    assert isinstance(button, wx.BitmapButton) and button.GetBitmap().IsOk()
    assert "Kalendar" in button.GetToolTipText() and frame.date_to.calendar_button.IsShown()
    assert button.GetSize().width < frame.date_from.GetSize().width / 2
    button.ProcessEvent(wx.CommandEvent(wx.EVT_BUTTON.typeId, button.GetId()))
    assert frame.date_from.GetValue() == "01.01.2999."
    frame._search_timer.Stop()
    frame.refresh()
    assert frame.grid.GetNumberRows() == 0  # izabran datum filtrira
    button.ProcessEvent(wx.CommandEvent(wx.EVT_BUTTON.typeId, button.GetId()))
    frame.refresh()
    assert frame.date_from.get_date() == date(2000, 1, 1) and frame.grid.GetNumberRows() == 1


def test_checkbox_column_width_remembered_and_reset(frame, db):
    """Prijava vlasnika (9.2): raširena kolona „Sve“ se vraća na podrazumevanu širinu."""
    from dnevnik.ui.shipment_table import SELECT_COL

    frame.set_checkboxes(True)
    frame.grid.SetColSize(SELECT_COL, 90)
    frame.save_column_widths()
    second = MainFrame(db)
    assert second.checkboxes_shown() and second.grid.GetColSize(SELECT_COL) == 90
    second.reset_column_widths()
    assert second.grid.GetColSize(SELECT_COL) == COLUMNS[SELECT_COL].width
    second.set_checkboxes(False)
    second.reset_column_widths()
    assert not second.checkboxes_shown()  # podrazumevana širina ne prikazuje skrivene kućice
    second.Destroy()


def test_rarely_used_buttons_only_in_menu(frame):
    """Odluka vlasnika: Statistika, PDF izveštaj, Excel izvoz i Rezervna kopija nisu dugmad, ostaju u meniju."""
    labels = {b.GetLabel() for b in frame.buttons.values()}
    assert not labels & {"Statistika", "PDF izveštaj", "Excel izvoz", "Rezervna kopija"}
    menu = frame.GetMenuBar()
    items = {menu.FindItemById(menu.FindMenuItem(m, i)).GetItemLabelText()
             for m, i in (("Izveštaji", "Statistika…"), ("Izveštaji", "PDF izveštaj…"), ("Izveštaji", "Excel izvoz…"),
                          ("Datoteka", "Rezervne kopije i vraćanje baze…"))}
    assert len(items) == 4


def test_changelog_dialog_shows_all_versions(frame):
    """Pomoć → Izmene po verzijama: sve verzije iz IZMENE.md, najnovija prva, bez Markdown oznaka."""
    from dnevnik import __version__
    from dnevnik.paths import changelog_path
    from dnevnik.ui.about import ChangelogDialog

    assert changelog_path().is_file()
    dlg = ChangelogDialog(frame)
    assert dlg.text.startswith(f"Verzija {__version__}")
    assert "Verzija 0.4.3" in dlg.text and "*" not in dlg.text
    dlg.Destroy()


def test_pib_field_only_for_company_and_saved_to_recipient(frame, db, no_dialogs):
    """Pravno lice: u prozoru pošiljke se pojavi PIB, čuva se kod primaoca i popunjava pri sledećem izboru."""
    from dnevnik.db.models import Recipient
    from dnevnik.ui.dialogs import RecipientDialog

    _add_company(frame, db, "Firma P")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    assert not dlg.pib.IsShown()  # fizičko lice: bez PIB-a
    dlg.kind.SetSelection(1)
    dlg._update_pib()
    assert dlg.pib.IsShown() and dlg.pib.label_ctrl.IsShown()
    dlg.recipient.SetValue("Kupac d.o.o.")
    dlg.postage.SetValue("300")
    dlg.pib.SetValue("12345")
    assert not dlg.save()  # PIB mora imati 9 cifara
    assert no_dialogs[-1] == ["PIB primaoca mora imati tačno 9 cifara."]
    dlg.pib.SetValue("101234567")
    assert dlg.save()
    dlg.Destroy()
    with db.session() as s:
        r = s.query(Recipient).filter_by(name="Kupac d.o.o.").one()
        assert (r.kind, r.pib) == ("pravno", "101234567")
        rid = r.id
    # Sledeća pošiljka: izbor primaoca popuni PIB; izmena pošiljke prikazuje PIB primaoca.
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.pick_recipient(rid)
    assert dlg.pib.GetValue() == "101234567" and dlg.pib.IsShown()
    dlg.Destroy()
    # Prozor primaoca: PIB samo za pravno lice
    rd = RecipientDialog(frame, db, rid)
    assert rd.pib.IsShown()
    rd.kind.SetSelection(0)
    rd.show_field(rd.pib, rd.kind.GetSelection() == 1)
    assert not rd.pib.IsShown()
    rd.Destroy()


def test_price_list_dialog_and_postage_from_price_list(frame, db, no_dialogs, tmp_path, monkeypatch):
    """Šifarnici → Cenovnik kurira: šablon, uvoz; pri unosu pošiljke poštarina se upiše iz cenovnika."""
    from openpyxl import load_workbook

    from dnevnik.services import pricing
    from dnevnik.ui import dialogs as dialogs_mod
    from dnevnik.ui.pricing import PriceListDialog

    monkeypatch.setattr(dialogs_mod, "offer_open", lambda *a, **k: False)
    _add_company(frame, db, "Firma C")
    dlg = PriceListDialog(frame, db)
    dlg.courier.SetStringSelection("City Express")
    dlg.load()
    assert dlg.list.GetItemCount() == 0
    template = tmp_path / "cenovnik.xlsx"
    with db.session() as s:
        pricing.export_template(s, template)
    wb = load_workbook(template)
    ws = wb[pricing.SHEET]
    ws.append(["City Express", "Paket", None, 1, 350])
    ws.append(["City Express", "Paket", None, 5, 500])
    ws.append(["City Express", "Posebno", "Putnička guma", None, 900])
    wb.save(template)
    assert dlg.import_file(template) == 3
    assert dlg.courier.GetStringSelection() == "City Express"
    assert [dlg.list.GetItemText(i, 1) for i in range(3)] == ["do 1 kg", "do 5 kg", "Putnička guma"]
    dlg.Destroy()

    sd = ShipmentDialog(frame, db, frame.current_company_id())
    sd.courier.SetStringSelection("City Express")
    sd._on_courier()
    assert sd.package.GetStrings()[:3] == [sd.MANUAL, pricing.PACKAGE, "Putnička guma"]
    assert "Paleta" in sd.package.GetStrings() and sd.package.GetStrings().count("Putnička guma") == 1
    assert not sd.packages_box.IsShown()
    sd.package.SetStringSelection(pricing.PACKAGE)
    sd._on_package()
    assert sd.packages_box.IsShown() and sd.packages_box.label_ctrl.IsShown()
    sd.weight.SetValue("2,5")  # EVT_TEXT → cena „do 5 kg“
    sd._apply_price()
    assert sd.postage.GetValue() == "500,00" and "do 5 kg" in sd.price_info.GetLabel()
    sd.weight.SetValue("9")
    sd._apply_price()
    assert "nema cene preko 5 kg" in sd.price_info.GetLabel()
    sd.weight.SetValue("0,8")
    sd._apply_price()
    assert sd.postage.GetValue() == "350,00"
    sd.postage.SetValue("380")  # ručna ispravka ostaje
    sd.recipient.SetValue("Kupac C")
    assert sd.save()
    sid = sd.saved_id
    sd.Destroy()
    with db.session() as s:
        from dnevnik.db.models import Shipment
        sh = s.get(Shipment, sid)
        assert (sh.package_type, sh.weight_g, str(sh.postage)) == (pricing.PACKAGE, 800, "380.00")
    from dnevnik.services.shipments import shipment_to_input
    with db.session() as s:
        initial = shipment_to_input(s, sid)
    ed = ShipmentDialog(frame, db, frame.current_company_id(), shipment_id=sid, initial=initial)
    assert ed.package_type() == pricing.PACKAGE and ed.package_list.GetStrings() == ["1. paket — 0,8 kg"]
    assert ed.total_weight.GetLabel() == "Ukupna težina: 0,8 kg"
    assert ed.postage.GetValue() == "380,00" and not ed.is_dirty()  # otvaranje izmene ne menja poštarinu
    assert ed.postage_manual and ed.price_info.GetLabel() == "ručno; po cenovniku: 350,00"
    assert ed.restore_price_btn.IsShown()
    # Više paketa: Enter u polju težine dodaje paket, ispod spiska je ukupna težina, poštarina je zbir cena.
    ed.weight.SetValue("2,5")
    assert ed.handle_special_key(wx.WXK_RETURN, ed.weight)
    ed.weight.SetValue("1")
    assert ed.add_package()
    assert ed.package_list.GetStrings() == ["1. paket — 0,8 kg", "2. paket — 2,5 kg", "3. paket — 1 kg"]
    assert ed.total_weight.GetLabel() == "Ukupna težina: 4,3 kg (3 paketa)"
    # Ručno upisana poštarina (380) se ne prepisuje; „Vrati“ upisuje cenu iz cenovnika (zbir 350 + 500 + 350)
    assert ed.postage.GetValue() == "380,00" and ed.price_info.GetLabel() == "ručno; po cenovniku: 1.200,00"
    assert ed.restore_price() and not ed.restore_price_btn.IsShown()
    assert ed.postage.GetValue() == "1.200,00" and "3 paketa" in ed.price_info.GetLabel()
    ed.weight.SetValue("abc")
    assert not ed.add_package() and len(ed.packages_g) == 3
    ed.weight.SetValue("")
    ed.package_list.SetSelection(1)
    ed.remove_package()
    assert ed.total_weight.GetLabel() == "Ukupna težina: 1,8 kg (2 paketa)" and ed.postage.GetValue() == "700,00"
    assert ed.handle_special_key(wx.WXK_RETURN, ed.weight)  # prazno polje: prelazi na sledeće polje
    assert ed.is_dirty() and ed.save()
    with db.session() as s:
        sh = s.get(Shipment, sid)
        assert (sh.weight_g, sh.package_weights, str(sh.postage)) == (1800, "800;1000", "700.00")
    ed.Destroy()
    with db.session() as s:
        initial = shipment_to_input(s, sid)
    ed = ShipmentDialog(frame, db, frame.current_company_id(), shipment_id=sid, initial=initial)
    assert ed.package_list.GetCount() == 2
    ed.package.SetStringSelection("Putnička guma")
    ed._on_package()
    assert ed.postage.GetValue() == "1.800,00" and ed.count.GetValue() == "2"  # bila su 2 paketa: 2 × 900
    ed.count.SetValue("1")
    assert ed.postage.GetValue() == "900,00" and ed.packages_g == [] and not ed.packages_box.IsShown()
    ed.Destroy()


def test_excel_export_has_package_type_and_weight(frame, db, tmp_path, no_dialogs):
    """Vrsta pošiljke i težina nisu u tabeli, a u Excel izvozu jesu (podrazumevano), odmah posle otkupa."""
    from openpyxl import load_workbook

    from dnevnik.services import pricing
    from dnevnik.services.couriers import list_couriers
    from dnevnik.services.exports import EXPORT_ONLY_COLUMNS
    from dnevnik.services.shipments import ShipmentInput, create_shipment
    from dnevnik.ui.data_io import ColumnsDialog

    _add_company(frame, db, "Firma E")
    with db.session() as s:
        cid = next(c.id for c in list_couriers(s) if c.name == "City Express")
        create_shipment(s, ShipmentInput(frame.current_company_id(), cid, None, "Paket Pera", postage="450",
                                         package_type=pricing.PACKAGE, weights=["2,5"]))
        create_shipment(s, ShipmentInput(frame.current_company_id(), cid, None, "Guma Mika", postage="900",
                                         package_type="Putnička guma"))
    frame.refresh()
    # Donja traka programa: ukupna težina prikazanih pošiljaka (guma nema upisanu težinu)
    assert frame.status.GetStatusText(2) == "Ukupna težina: 2,5 kg (1 od 2 pošiljaka)"
    frame.search.SetValue("Paket")
    frame.refresh()
    assert frame.status.GetStatusText(2) == "Ukupna težina: 2,5 kg"
    frame.search.SetValue("")
    frame.refresh()
    assert not any(c.key in EXPORT_ONLY_COLUMNS for c in COLUMNS)  # nisu u glavnoj tabeli
    selected, order = frame.report_columns("xlsx")
    assert order[order.index("cod_amount") + 1:order.index("cod_amount") + 5] == EXPORT_ONLY_COLUMNS
    dlg = ColumnsDialog(frame, "Kolone", selected, order)
    columns = dlg.chosen()
    dlg.Destroy()
    assert set(EXPORT_ONLY_COLUMNS) <= set(columns)
    pdf_selected, _ = frame.report_columns("pdf")
    assert not set(EXPORT_ONLY_COLUMNS) & set(pdf_selected)  # PDF: nude se, ali nisu uključene
    path = tmp_path / "izvoz.xlsx"
    assert frame.make_report("xlsx", path, columns)
    ws = load_workbook(path).active
    header = [c.value for c in ws[5]]
    vals = {ws.cell(row=r, column=header.index("Primalac") + 1).value:
            (ws.cell(row=r, column=header.index("Vrsta pošiljke") + 1).value,
             ws.cell(row=r, column=header.index("Težina (kg)") + 1).value) for r in (6, 7)}
    assert vals["Paket Pera"] == (pricing.PACKAGE, 2.5)
    assert vals["Guma Mika"] == ("Putnička guma", None)


def test_article_import_window_with_column_choice_and_pick_by_code(frame, db, no_dialogs, tmp_path):
    """Uvoz artikala iz .xls drugog programa (kolone se biraju), spisak artikala i unos artikla po šifri."""
    from pathlib import Path

    from dnevnik.db.models import Shipment
    from dnevnik.services import pricing
    from dnevnik.services.articles import find_by_code
    from dnevnik.ui.registers import ArticlesDialog
    from dnevnik.ui.table_import import TableImportDialog, article_spec

    dlg = TableImportDialog(frame, db, article_spec())
    assert dlg.load(Path(__file__).parent / "fixtures" / "artikli-knjigovodstvo.xls")
    assert dlg.columns["code"].GetStringSelection() == "Šifra artikla"
    assert dlg.columns["weight"].GetStringSelection() == "Neto težina"
    dlg.set_column("code", None)  # bez šifre: uvoz nije moguć
    assert not dlg.import_button.IsEnabled() and "Šifra" in dlg.info.GetLabel()
    dlg.set_column("code", "Rb")  # ista kolona za dva podatka nije dozvoljena
    dlg.set_column("name", "Rb")
    assert not dlg.import_button.IsEnabled()
    dlg.set_column("code", "Šifra artikla")
    dlg.set_column("name", "Naziv proizvoda")
    assert dlg.import_button.IsEnabled() and dlg.grid.GetNumberRows() == 3
    assert dlg.on_import() and dlg.imported == 3
    assert dlg.grid.GetCellValue(0, 1) == "Bez izmene"  # posle upisa
    dlg.Destroy()

    lst = ArticlesDialog(frame, db)
    assert lst.list.GetItemCount() == 3
    lst.search.SetValue("pločice")
    lst.reload()
    assert lst.list.GetItemCount() == 1 and lst.list.GetItemText(0) == "A-17"
    lst.Destroy()

    # Unos pošiljke: tačna šifra + Enter upisuje naziv i dodaje paket težine artikla
    _add_company(frame, db, "Firma A")
    tmp = tmp_path / "c.xlsx"
    from openpyxl import Workbook
    wb = Workbook()
    wb.active.title = pricing.SHEET
    wb.active.append(pricing.COLUMNS)
    wb.active.append(["City Express", "Paket", None, 2, 400])
    wb.active.append(["City Express", "Paket", None, 10, 700])
    wb.save(tmp)
    with db.session() as s:
        pricing.apply_price_list(s, pricing.preview_price_list(s, tmp))
    sd = ShipmentDialog(frame, db, frame.current_company_id())
    sd.courier.SetStringSelection("City Express")
    sd._on_courier()
    assert [label for label, _id in sd._fetch_articles("1001")][0] == "1001 — Guma 205/55 R16 (9,5 kg)"
    sd.article.ChangeValue("a-17")
    assert sd.handle_special_key(wx.WXK_RETURN, sd.article)
    assert sd.article.GetValue() == "Kočione pločice prednje"
    assert sd.package_type() == pricing.PACKAGE and sd.packages_g == [1250]
    assert sd.postage.GetValue() == "400,00"
    with db.session() as s:
        sd.pick_article(find_by_code(s, "1001").id)  # izbor iz liste predloga
    assert sd.packages_g == [1250, 9500] and sd.total_weight.GetLabel() == "Ukupna težina: 10,75 kg (2 paketa)"
    with db.session() as s:
        sd.pick_article(find_by_code(s, "2002").id)  # artikal bez težine: paket se ne dodaje
    assert len(sd.packages_g) == 2 and sd.article.GetValue() == (
        "Kočione pločice prednje, Guma 205/55 R16, Ulje 5W30 4L")  # od 1.2.12: artikli svih paketa
    sd.article.ChangeValue("nepostojeća")
    assert not sd._pick_exact_code()
    sd.recipient.SetValue("Kupac")
    assert sd.save()
    with db.session() as s:
        assert s.get(Shipment, sd.saved_id).article == "nepostojeća"  # slobodan tekst i dalje može
    sd.Destroy()


def test_recipient_import_from_recipients_window(frame, db, no_dialogs, tmp_path, monkeypatch):
    from openpyxl import Workbook

    from dnevnik.ui import table_import
    from dnevnik.ui.registers import RecipientsDialog

    path = tmp_path / "kupci.xlsx"
    wb = Workbook()
    wb.active.append(["Naziv kupca", "PIB", "Grad"])
    wb.active.append(["Gume d.o.o.", "101234567", "Šabac"])
    wb.save(path)

    def fake_show(dlg):  # umesto klikova: izbor fajla i potvrda uvoza
        assert dlg.load(path) and dlg.on_import()
        return wx.ID_CLOSE

    monkeypatch.setattr(table_import.TableImportDialog, "ShowModal", fake_show)
    rd = RecipientsDialog(frame, db)
    assert rd.on_import() == 1
    assert rd.list.GetItemCount() == 1 and rd.list.GetItemText(0, 1) == "Pravno lice"
    rd.Destroy()
    labels = [i.GetItemLabelText() for i in frame.GetMenuBar().GetMenu(frame.GetMenuBar().FindMenu("Šifarnici"))
              .GetMenuItems()]
    assert "Artikli…" in labels


def test_price_list_manual_items_and_shipment_without_price_list(frame, db, no_dialogs, monkeypatch):
    """1.1.4: stavke cenovnika se dodaju u programu; vrste pošiljke postoje i bez cenovnika; ručna poštarina."""
    from dnevnik.db.models import Shipment
    from dnevnik.services import pricing
    from dnevnik.services.couriers import list_couriers
    from dnevnik.ui import pricing as pricing_ui

    _add_company(frame, db, "Firma A")
    dlg = pricing_ui.PriceListDialog(frame, db)
    dlg.courier.SetStringSelection("City Express")
    dlg.load()
    assert dlg.list.GetItemCount() == 0 and not any(b.IsEnabled() for b in dlg.item_buttons)

    def fill(values):
        def show(form):
            form.kind.SetSelection(0 if values[0] == pricing.KIND_WEIGHT else 1)
            form._update_kind()
            assert form.weight.IsShown() == (values[0] == pricing.KIND_WEIGHT)
            form.weight.SetValue(values[1])
            form.name.SetValue(values[2])
            form.price.SetValue(values[3])
            return wx.ID_OK if form.save() else wx.ID_CANCEL
        monkeypatch.setattr(pricing_ui.PriceItemDialog, "ShowModal", show)

    fill((pricing.KIND_WEIGHT, "2", "", "400"))
    assert dlg.on_add()
    fill((pricing.KIND_WEIGHT, "5", "", "550"))
    assert dlg.on_add()
    fill((pricing.KIND_WEIGHT, "5", "", "1"))  # isti razred: greška, ništa se ne dodaje
    assert dlg.on_add() is None and no_dialogs
    fill((pricing.KIND_SPECIAL, "", "Paleta", "3000"))
    assert dlg.on_add()
    assert [dlg.list.GetItemText(i, 1) for i in range(3)] == ["do 2 kg", "do 5 kg", "Paleta"]
    assert dlg.selected_item() is not None and all(b.IsEnabled() for b in dlg.item_buttons)
    dlg.list.Select(0)
    fill((pricing.KIND_WEIGHT, "2", "", "420"))
    assert dlg.on_edit() and dlg.list.GetItemText(0, 2) == "420,00"
    dlg.list.Select(2)
    assert dlg.on_delete_item() and dlg.list.GetItemCount() == 2
    dlg.Destroy()

    # Kurir bez cenovnika: vrste se nude, poštarina se unosi ručno
    sd = ShipmentDialog(frame, db, frame.current_company_id())
    sd.courier.SetStringSelection("BEX")
    sd._on_courier()
    assert sd.package.GetStrings() == [sd.MANUAL, pricing.PACKAGE] + pricing.BASIC_KINDS
    sd.package.SetStringSelection("Paleta")
    sd._on_package()
    assert sd.postage.GetValue() == "" and sd.price_info.GetLabel() == pricing.NO_PRICE
    sd.postage.SetValue("2.500")
    sd.recipient.SetValue("Kupac P")
    assert sd.save()
    with db.session() as s:
        sh = s.get(Shipment, sd.saved_id)
        assert (sh.package_type, sh.weight_g, str(sh.postage)) == ("Paleta", None, "2500.00")
    sd.Destroy()

    # Ručno upisana poštarina pre izbora paketa ostaje; cenovnik se ne menja
    sd = ShipmentDialog(frame, db, frame.current_company_id())
    sd.courier.SetStringSelection("City Express")
    sd._on_courier()
    sd.postage.SetValue("390")
    sd.package.SetStringSelection(pricing.PACKAGE)
    sd._on_package()
    sd.weight.SetValue("1,5")
    assert sd.add_package()
    assert sd.postage.GetValue() == "390" and sd.price_info.GetLabel() == "ručno; po cenovniku: 420,00"
    sd.postage.SetValue("")  # prazno polje: program ponovo upisuje cenu
    sd.weight.SetValue("3")
    assert sd.add_package() and sd.postage.GetValue() == "970,00"  # 420 + 550
    sd.Destroy()
    with db.session() as s:
        city = next(c.id for c in list_couriers(s) if c.name == "City Express")
        assert [pricing.item_label(i)[2] for i in pricing.list_items(s, city)] == ["420,00", "550,00"]


def test_update_check_at_startup(frame, db, monkeypatch):
    """1.1.5: pri pokretanju — „Ne sada“ (pita opet), „Podseti me za N dana“, isključivanje provere."""
    from dnevnik.services import updates as u
    from dnevnik.ui import updates as updates_ui

    messages = []
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text) or wx.OK)
    info = _update_info()
    shown = []

    def answer(choice, days=None, auto=True):
        def show(dlg):
            assert dlg.at_startup and dlg.remind_button is not None
            assert dlg.FindWindow(wx.ID_CANCEL).GetLabel() == "Ne sada"
            if days is not None:
                dlg.remind_days.SetStringSelection(updates_ui.days_label(days))
            dlg.auto_check.SetValue(auto)
            shown.append(choice)
            return choice
        monkeypatch.setattr(updates_ui.UpdateDialog, "ShowModal", show)

    answer(wx.ID_CANCEL)
    assert frame.on_startup_update(info) == "ne sada"
    assert frame.on_startup_update(info) == "ne sada"  # „Ne sada“ ne pamti ništa: pita opet
    answer(updates_ui.ID_REMIND, days=14)
    assert frame.on_startup_update(info) == "podseti" and "Pomoć → Proveri ažuriranja" in messages[-1]
    assert frame.on_startup_update(info) == "ne pita" and len(shown) == 3
    from datetime import timedelta

    with db.session() as s:
        assert u.should_ask_at_startup(s, info, date.today() + timedelta(days=14))
    assert [updates_ui.days_label(d) for d in (1, 3, 21)] == ["1 dan", "3 dana", "21 dan"]

    # Provera u pozadini: bez interneta nema poruke ni prozora
    def offline():
        raise u.UpdateError("Nema veze")

    called = []
    monkeypatch.setattr(updates_ui, "check_for_update", offline)
    monkeypatch.setattr(wx, "CallAfter", lambda *a, **k: called.append(a))
    frame._update_check_worker()
    assert called == []
    monkeypatch.setattr(updates_ui, "check_for_update", lambda: info)
    frame._update_check_worker()
    assert called == [(frame.on_startup_update, info)]

    # Isključivanje: iz prozora (kvačica) ili iz menija Pomoć
    from dnevnik.services.settings import set_setting

    with db.session() as s:
        set_setting(s, u.SETTING_REMIND_VERSION, None)
    answer(wx.ID_CANCEL, auto=False)
    assert frame.on_startup_update(info) == "ne sada"
    assert not frame.auto_update_item.IsChecked() and not frame.start_update_check()
    assert frame.on_startup_update(info) == "ne pita"
    frame.set_auto_update(True)
    later = []
    monkeypatch.setattr(wx, "CallLater", lambda ms, fn, *a: later.append((ms, fn)))
    assert frame.auto_update_item.IsChecked() and frame.start_update_check()
    assert later == [(frame.STARTUP_CHECK_DELAY_MS, frame._begin_update_check)]


def test_settings_dialog(frame, db, no_dialogs, tmp_path, monkeypatch):
    """1.1.5: Podešavanja na jednom mestu; pitanje pri zatvaranju; vraćanje podrazumevanih vrednosti."""
    from datetime import date

    from dnevnik.services import updates as u
    from dnevnik.services.backup import DEFAULT_KEEP, auto_settings, default_auto_folder
    from dnevnik.ui import appearance
    from dnevnik.ui import settings as st

    assert "Podešavanja…" in [i.GetItemLabelText() for i in frame.GetMenuBar().GetMenu(
        frame.GetMenuBar().FindMenu("Datoteka")).GetMenuItems()]
    dlg = st.SettingsDialog(frame, db)
    assert not dlg.is_dirty() and dlg.on_cancel() == st.DISCARD  # bez izmena: zatvara se bez pitanja
    dlg.Destroy()

    # Izmene i „Sačuvaj“: primenjuju se i usklađuju sa menijima
    dlg = st.SettingsDialog(frame, db)
    dlg.checkboxes.SetValue(True)
    dlg.paged.SetValue(True)
    dlg.backup_keep.SetValue(12)
    dlg.backup_folder.SetPath(str(tmp_path / "kopije"))
    dlg.update_check.SetValue(False)
    assert dlg.is_dirty()
    dlg.on_save()
    assert frame.checkboxes_shown() and frame.paged and frame.checkbox_item.IsChecked()
    assert not frame.auto_update_item.IsChecked()
    with db.session() as s:
        cfg = auto_settings(s, db.path)
        assert (cfg.keep, cfg.folder) == (12, tmp_path / "kopije") and not u.auto_check_enabled(s)
    dlg.Destroy()

    # Zatvaranje sa izmenama: „Vrati se“ ostavlja prozor, „Ne čuvaj“ ništa ne menja, „Sačuvaj“ čuva
    dlg = st.SettingsDialog(frame, db)
    dlg.backup_keep.SetValue(30)
    for answer, keep in ((st.BACK, 12), (st.DISCARD, 12)):
        monkeypatch.setattr(dlg, "ask_unsaved", lambda a=answer: a)
        assert dlg.on_cancel() == answer
        with db.session() as s:
            assert auto_settings(s, db.path).keep == keep
    monkeypatch.setattr(dlg, "ask_unsaved", lambda: st.SAVE)
    assert dlg.on_cancel() == st.SAVE and not dlg.is_dirty()
    with db.session() as s:
        assert auto_settings(s, db.path).keep == 30
    dlg.Destroy()

    # Prazan folder se ne čuva
    dlg = st.SettingsDialog(frame, db)
    dlg.backup_folder.SetPath("")
    assert not dlg.save() and no_dialogs
    dlg.Destroy()

    # Podsećanje za ažuriranje se vidi i može poništiti; „Vrati podrazumevana“ vraća sve
    with db.session() as s:
        u.remind_later(s, "9.0.0", 7)
    dlg = st.SettingsDialog(frame, db)
    assert "9.0.0" in dlg.reminder_label.GetLabel() and dlg.clear_reminder_btn.IsEnabled()
    dlg.reset_defaults()
    v = dlg.values()
    assert (v.appearance, v.checkboxes, v.paged, v.backup_enabled, v.backup_keep, v.update_check) == (
        appearance.default_appearance(), False, False, True, DEFAULT_KEEP, True)
    assert v.backup_folder == str(default_auto_folder(db.path)) and "poništeno" in dlg.reminder_label.GetLabel()
    assert dlg.is_dirty()
    dlg.on_save()
    assert not frame.checkboxes_shown() and not frame.paged and frame.auto_update_item.IsChecked()
    with db.session() as s:
        assert u.reminder(s) is None and auto_settings(s, db.path).keep == DEFAULT_KEEP
        assert u.reminder(s, date(2000, 1, 1)) is None
    dlg.Destroy()


def test_ctrl_f_focuses_search(frame):
    """1.1.7: Prikaz → Pretraga (Ctrl+F) vodi u polje za pretragu i označi postojeći tekst."""
    bar = frame.GetMenuBar()
    view = bar.GetMenu(bar.FindMenu("Prikaz"))
    item = next(i for i in view.GetMenuItems() if i.GetItemLabelText() == "Pretraga")
    accel = item.GetAccel()
    assert accel.GetKeyCode() == ord("F") and accel.GetFlags() & wx.ACCEL_CTRL
    frame.search.ChangeValue("Ana")
    frame.grid.SetFocus()
    frame.ProcessEvent(wx.CommandEvent(wx.wxEVT_MENU, item.GetId()))
    for _ in range(5):
        wx.Yield()
    assert frame.search.GetSelection() == (0, 3)


def test_new_shipment_remembers_last_courier(frame, db, no_dialogs):
    """1.1.7: nova pošiljka nudi kurira poslednje unete pošiljke; izmena i kopija zadržavaju svog kurira."""
    _add_company(frame, db, "Firma K")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    assert dlg.courier.GetSelection() == 0  # prvi put: prvi na spisku
    dlg.courier.SetSelection(2)
    dlg._on_courier()
    chosen = dlg.courier.GetStringSelection()
    dlg.recipient.SetValue("Ana")
    dlg.postage.SetValue("300,00")
    assert dlg.save()
    first_id = dlg.saved_id
    dlg.Destroy()
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    assert dlg.courier.GetStringSelection() == chosen
    dlg.Destroy()
    from dnevnik.services.shipments import shipment_to_input

    with db.session() as s:
        initial = shipment_to_input(s, first_id)
    edit = ShipmentDialog(frame, db, frame.current_company_id(), initial=initial, shipment_id=first_id)
    assert edit.courier.GetStringSelection() == chosen
    edit.Destroy()


def test_status_check_summary_in_status_bar(frame, db, no_dialogs, opened_pages, monkeypatch):
    """1.1.7: posle provere statusa donja traka kaže koliko je pošiljaka promenjeno."""
    from dnevnik.ui import status_check as status_check_ui

    assert status_check_ui.summary_text(0, 3) == "Provera statusa: bez promena (3 proverenih)."
    assert status_check_ui.summary_text(2, 3) == "Provera statusa: promenjeno 2 od 3 pošiljaka."
    _add_company(frame, db, "Firma S3")
    _add_shipment(frame, db, "Ana", tracking="44444444")
    _add_shipment(frame, db, "Bojan", tracking="55555555")

    def fake_modal(dlg):
        dlg.delivery.SetSelection(list(DeliveryStatus).index(DeliveryStatus.DELIVERED))
        dlg.save_current()
        dlg.skip()
        return wx.ID_OK

    monkeypatch.setattr(status_check_ui.StatusCheckDialog, "ShowModal", fake_modal)
    frame.select_rows([0, 1])
    assert len(frame.on_status_check()) == 1
    assert frame.status.GetStatusText(0) == "Provera statusa: promenjeno 1 od 2 pošiljaka."


def test_settings_language(frame, db, monkeypatch):
    """1.2.0: izbor jezika se čuva u bazi, važi od sledećeg pokretanja; podrazumevana podešavanja ga ne menjaju."""
    from dnevnik import i18n
    from dnevnik.ui import settings as st

    dlg = st.SettingsDialog(frame, db)
    assert dlg.language.GetStrings() == ["Srpski", "English"] and dlg.language.GetSelection() == 0
    dlg.language.SetSelection(1)
    assert dlg.is_dirty()
    dlg.reset_defaults()
    assert dlg.language.GetSelection() == 1
    dlg.on_save()
    assert dlg.needs_restart and dlg.language_changed
    assert i18n.saved_language(db.path) == "en" and i18n.language() == "sr"
    dlg.Destroy()
    dlg = st.SettingsDialog(frame, db)
    assert dlg.language.GetSelection() == 1 and not dlg.is_dirty()
    dlg.language.SetSelection(0)  # nazad na jezik na kom program već radi: nema šta da se pokreće
    dlg.on_save()
    assert not dlg.needs_restart and i18n.saved_language(db.path) == "sr"
    dlg.Destroy()


def test_restart_from_program(app, tmp_path, monkeypatch):
    """1.2.0: posle „Pokreni ponovo“ program se zatvori (baza zatvorena) i pokrene isti program; „Kasnije“ ništa."""
    from dnevnik.db.session import open_database
    from dnevnik.services import updates

    database = open_database(tmp_path / "r.sqlite3")
    f = MainFrame(database)
    calls, closed = [], []
    monkeypatch.setattr(f, "close_with_backup", lambda: True)
    real_close = database.close
    monkeypatch.setattr(database, "close", lambda: (closed.append(1), real_close()))
    f.popen = lambda command, **kw: calls.append((command, bool(closed)))
    monkeypatch.setattr(f, "ask_restart", lambda language: False)
    assert not f.offer_self_restart() and not f.restart_after_close and calls == []
    monkeypatch.setattr(f, "ask_restart", lambda language: True)
    monkeypatch.setattr(f, "close_with_backup", lambda: False)  # kopija nije uspela, korisnik odustao od zatvaranja
    f.offer_self_restart()
    assert calls == [] and not f.restart_after_close
    monkeypatch.setattr(f, "close_with_backup", lambda: True)
    assert f.offer_self_restart()
    assert len(calls) == 1 and calls[0][1]
    assert updates.AFTER_UPDATE_ARG in calls[0][0] and calls[0][0][-2:] == ["--baza", str(database.path)]
    wx.SafeYield()


def test_restart_command_packaged(monkeypatch, tmp_path):
    import sys

    from dnevnik import paths
    from dnevnik.services import updates

    monkeypatch.delenv("DNEVNIK_DATA_DIR", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "Dnevnik.app" / "Contents" / "MacOS" / "Dnevnik"))
    command, _kw = updates.restart_command(paths.database_path())
    assert command == ["open", "-n", str(tmp_path / "Dnevnik.app"), "--args", updates.AFTER_UPDATE_ARG]
    monkeypatch.setattr(sys, "platform", "linux")
    command, kw = updates.restart_command(paths.database_path())
    assert command == [sys.executable, updates.AFTER_UPDATE_ARG] and kw["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"


def test_status_check_city_express_api(frame, db, no_dialogs, opened_pages, monkeypatch):
    """1.2.5: „Proveri kod City Express-a“ samo za City Express; bez ključa poruka, sa ključem predlog statusa."""
    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services.settings import set_setting
    from dnevnik.ui import status_check as status_check_ui

    _add_company(frame, db, "Firma API")
    from dnevnik.services.couriers import list_couriers
    from dnevnik.services.shipments import ShipmentInput, create_shipment

    first = _add_shipment(frame, db, "Ana", tracking="12345678")
    with db.session() as s:
        bex = next(c.id for c in list_couriers(s) if c.name == "BEX")
        second = create_shipment(s, ShipmentInput(
            company_id=frame.current_company_id(), courier_id=bex, sent_date=date(2026, 12, 5),
            recipient_name="Bojan", recipient_phone="064 111 222", postage="350", tracking_number="206897445")).id
    calls, messages = [], []
    monkeypatch.setattr(wx, "MessageBox", lambda msg, *a, **k: messages.append(msg) or wx.OK)

    def fake_check(key, number):
        calls.append((key, number))
        return ce.Result((ce.Event(None, 44, "Pošiljka preuzeta"), ce.Event(None, 40, "Isporučeno")), False)

    monkeypatch.setattr(status_check_ui, "api_check", fake_check)
    dlg = status_check_ui.StatusCheckDialog(frame, db, [first, second])
    assert dlg.api_button.IsShown() and dlg.api_button.IsEnabled()
    assert dlg.check_api() is None and calls == [] and "Podešavanja" in messages[-1]  # nema ključa
    with db.session() as s:
        set_setting(s, ce.KEY_SETTING, "kljuc-123")
    result = dlg.check_api()
    assert calls == [("kljuc-123", "688 001/12345678")] and result.delivery == DeliveryStatus.DELIVERED
    assert dlg.picked_up.GetValue() and list(DeliveryStatus)[dlg.delivery.GetSelection()] == DeliveryStatus.DELIVERED
    assert "City Express: Isporučeno" in dlg.hint.GetLabel() and "Upiši i sledeća" in dlg.hint.GetLabel()
    with db.session() as s:  # ništa nije upisano dok korisnik ne klikne „Upiši“
        assert s.get(Shipment, first).delivery_status == DeliveryStatus.IN_TRANSIT.value

    def failing(key, number):
        raise ce.CityExpressError("City Express nije prihvatio API ključ.")

    monkeypatch.setattr(status_check_ui, "api_check", failing)
    dlg.select(0)
    assert dlg.check_api() is None and "nije prihvatio" in dlg.hint.GetLabel()
    assert list(DeliveryStatus)[dlg.delivery.GetSelection()] == DeliveryStatus.IN_TRANSIT  # predlog nije menjan
    dlg.select(1)  # BEX: dugme se ne prikazuje i ništa se ne šalje
    assert not dlg.api_button.IsShown() and dlg.check_api() is None
    dlg.Destroy()


def test_settings_city_express_key(frame, db):
    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services.settings import get_setting
    from dnevnik.ui import settings as st

    dlg = st.SettingsDialog(frame, db)
    assert [dlg.book.GetPageText(i) for i in range(dlg.book.GetPageCount())] == [
        "Opšte", "Donja traka", "Rezervne kopije", "API", "Ažuriranja"]
    assert dlg.api_courier.GetGrandParent() is dlg.book.GetPage(3)  # pristup kuririma je na kartici API
    assert dlg.city_express_key.GetValue() == "" and not dlg.is_dirty()
    dlg.city_express_key.SetValue("  kljuc-456 ")
    assert dlg.is_dirty()
    dlg.reset_defaults()  # ključ nije podešavanje izgleda: ostaje
    assert dlg.city_express_key.GetValue() == "kljuc-456"
    dlg.on_save()
    with db.session() as s:
        assert get_setting(s, ce.KEY_SETTING) == "kljuc-456"
    dlg.Destroy()
    dlg = st.SettingsDialog(frame, db)
    assert dlg.city_express_key.GetValue() == "kljuc-456"
    dlg.city_express_key.SetValue("")
    dlg.on_save()
    with db.session() as s:
        assert get_setting(s, ce.KEY_SETTING) is None
    dlg.Destroy()


def test_settings_api_access_per_courier(frame, db, monkeypatch):
    """1.2.7: na kartici API se bira kurir; prikazuju se njegova polja, a pristup se čuva posebno za svakog."""
    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services import postexpress_api as pe
    from dnevnik.services.settings import get_setting
    from dnevnik.ui import settings as st

    errors = []
    monkeypatch.setattr(st.dialogs, "show_errors", lambda parent, texts: errors.append(texts[0]))

    def shown(dlg):
        fields = {"City Express": [dlg.city_express_key], "Post Express": [dlg.post_express_user,
                                                                          dlg.post_express_password]}
        return [name for name, ctrls in fields.items() if all(c.IsShown() for c in ctrls)]

    def choose(dlg, name):
        dlg.api_courier.SetStringSelection(name)
        dlg.api_courier.ProcessEvent(wx.CommandEvent(wx.wxEVT_CHOICE, dlg.api_courier.GetId()))

    dlg = st.SettingsDialog(frame, db)
    assert dlg.api_courier.GetStrings() == ["City Express", "Post Express"]
    assert shown(dlg) == ["City Express"] and "nije upisan" in dlg.api_state.GetLabel()
    dlg.city_express_key.SetValue("kljuc-1")
    assert dlg.api_state.GetLabel() == "Pristup je upisan."
    choose(dlg, "Post Express")
    assert shown(dlg) == ["Post Express"] and "nije upisan" in dlg.api_state.GetLabel()
    assert dlg.post_express_password.GetWindowStyle() & wx.TE_PASSWORD
    dlg.post_express_user.SetValue(" firma@primer.rs ")
    choose(dlg, "City Express")
    assert not dlg.save() and "Post Express" in errors[-1]  # bez lozinke se ne čuva
    assert dlg.book.GetSelection() == 3 and shown(dlg) == ["Post Express"]  # otvorena su polja sa greškom
    dlg.post_express_password.SetValue("taj na ")
    dlg.reset_defaults()
    assert dlg.is_dirty() and dlg.save() and not dlg.is_dirty()
    dlg.Destroy()
    with db.session() as s:
        assert ce.access(s) == "kljuc-1" and pe.access(s) == ("firma@primer.rs", "taj na ")
    dlg = st.SettingsDialog(frame, db)
    choose(dlg, "Post Express")
    assert dlg.post_express_user.GetValue() == "firma@primer.rs" and dlg.api_state.GetLabel() == "Pristup je upisan."
    dlg.post_express_user.SetValue("")
    dlg.post_express_password.SetValue("")
    assert dlg.save()
    dlg.Destroy()
    with db.session() as s:  # brisanje jednog ne dira drugog
        assert ce.access(s) == "kljuc-1" and pe.access(s) is None and get_setting(s, pe.PASSWORD_SETTING) is None


def test_post_express_in_status_windows(frame, db, no_dialogs, opened_pages, monkeypatch):
    """1.2.7: Post Express u oba prozora, sa svojim pristupom; City Express ključ se za njega ne koristi."""
    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services import postexpress_api as pe
    from dnevnik.services.couriers import list_couriers
    from dnevnik.services.settings import set_setting
    from dnevnik.services.shipments import ShipmentInput, create_shipment
    from dnevnik.ui import status_check as scu

    _add_company(frame, db, "Firma PE")
    with db.session() as s:
        courier = next(c.id for c in list_couriers(s) if c.name == "Post Express")
        sid = create_shipment(s, ShipmentInput(
            company_id=frame.current_company_id(), courier_id=courier, sent_date=date(2026, 12, 5),
            recipient_name="Bojan", recipient_phone="064 111 222", postage="350",
            tracking_number="PE123456789RS")).id
        set_setting(s, ce.KEY_SETTING, "kljuc")
    frame.refresh()
    calls, messages = [], []
    monkeypatch.setattr(wx, "MessageBox", lambda msg, *a, **k: messages.append(msg) or wx.OK)
    monkeypatch.setattr(scu, "api_check", lambda *a: pytest.fail("pitan je City Express"))
    monkeypatch.setattr(scu, "post_express_check", lambda access, number: calls.append((access, number)) or pe.Result(
        (pe.Event(None, "PR", "", "Prijem"), pe.Event(None, "UR", "", "Uručena (primaocu)"))))
    frame.select_rows([0])
    assert not frame.show_courier_statuses() and "korisničko ime i lozinku" in messages[-1]
    dlg = scu.StatusCheckDialog(frame, db, [sid])
    assert dlg.api_button.IsShown() and dlg.api_button.GetLabel() == "Proveri kod Post Express-a"
    assert dlg.check_api() is None and "korisničko ime i lozinku" in messages[-1] and calls == []
    with db.session() as s:
        set_setting(s, pe.USER_SETTING, "firma")
        set_setting(s, pe.PASSWORD_SETTING, "tajna")
    assert dlg.check_api().delivery == DeliveryStatus.DELIVERED and calls == [(("firma", "tajna"), "PE123456789RS")]
    assert "Post Express: Uručena" in dlg.hint.GetLabel()
    dlg.Destroy()
    dlg = scu.CourierStatusDialog(frame, db, sid)
    assert dlg.list.GetItemCount() == 2 and dlg.save() == 2
    dlg.Destroy()
    with db.session() as s:
        assert s.get(Shipment, sid).delivery_status == DeliveryStatus.DELIVERED.value

    def failing(access, number):
        raise pe.PostExpressError("Nema veze sa Post Express-om.")

    monkeypatch.setattr(scu, "post_express_check", failing)
    dlg = scu.CourierStatusDialog(frame, db, sid)
    assert "Nema veze" in dlg.info.GetLabel()
    dlg.Destroy()


def test_settings_api_access_per_company(frame, db, monkeypatch):
    """1.2.8: uz više firmi svaka može da ima svoj pristup; bez njega važi zajednički."""
    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services import postexpress_api as pe
    from dnevnik.services.settings import set_setting
    from dnevnik.ui import settings as st

    errors = []
    monkeypatch.setattr(st.dialogs, "show_errors", lambda parent, texts: errors.append(texts[0]))

    def choose(dlg, control, index):
        control.SetSelection(index)
        control.ProcessEvent(wx.CommandEvent(wx.wxEVT_CHOICE, control.GetId()))

    first = _add_company(frame, db, "Firma A")
    with db.session() as s:
        set_setting(s, ce.KEY_SETTING, "zajednicki")  # upisano u 1.2.7
    dlg = st.SettingsDialog(frame, db)
    assert not dlg.api_company.IsShown() and dlg.city_express_key.GetValue() == "zajednicki"  # jedna firma: nema izbora
    dlg.Destroy()
    second = _add_company(frame, db, "Firma B")
    dlg = st.SettingsDialog(frame, db)
    assert dlg.api_company.IsShown() and dlg.api_company.GetStrings()[1:] == ["Firma A", "Firma B"]
    choose(dlg, dlg.api_company, 2)
    assert dlg.city_express_key.GetValue() == "" and "zajednički" in dlg.api_state.GetLabel() and not dlg.is_dirty()
    dlg.city_express_key.SetValue(" samo-b ")
    assert dlg.api_state.GetLabel() == "Pristup je upisan." and dlg.is_dirty()
    choose(dlg, dlg.api_company, 1)
    assert dlg.city_express_key.GetValue() == ""
    dlg.post_express_password.SetValue("bez imena")
    choose(dlg, dlg.api_company, 0)
    assert dlg.city_express_key.GetValue() == "zajednicki"
    assert not dlg.save() and errors and dlg.api_company.GetSelection() == 1  # firma kojoj podaci nisu potpuni
    dlg.post_express_password.SetValue("")
    assert dlg.save() and not dlg.is_dirty()
    dlg.Destroy()
    with db.session() as s:
        assert [ce.access(s, i) for i in (None, first, second)] == ["zajednicki", "zajednicki", "samo-b"]
        assert pe.access(s, first) is None
        set_setting(s, pe.USER_SETTING, "zajednicko-ime")
        set_setting(s, f"{pe.PASSWORD_SETTING}:{first}", "lozinka-a")
        assert pe.access(s, first) is None  # ime jedne i lozinka druge prijave se ne mešaju


def _bulk_shipments(frame, db):
    from dnevnik.services.couriers import list_couriers
    from dnevnik.services.shipments import ShipmentInput, create_shipment

    company = _add_company(frame, db, "Firma ZB")
    with db.session() as s:
        couriers = {c.name: c.id for c in list_couriers(s)}
        rows = [("City Express", "68800112345601"), ("City Express", "68800112345602"),
                ("City Express", "68800112345603"), ("BEX", "206897445"), ("Post Express", "PE123456789RS"),
                ("City Express", "68800112345606"), ("City Express", None)]
        return company, [create_shipment(s, ShipmentInput(
            company_id=company, courier_id=couriers[name], sent_date=date(2026, 12, 5), recipient_name=f"Primalac {i}",
            recipient_phone="064 111 222", postage="350", tracking_number=number,
            picked_up=i == 5, delivery_status=DeliveryStatus.DELIVERED if i == 5 else DeliveryStatus.IN_TRANSIT)).id
            for i, (name, number) in enumerate(rows)]


def test_bulk_check_window(frame, db, no_dialogs, monkeypatch):
    """1.2.8: jedan klik proverava sve označene; upisuju se samo štiklirani predlozi."""
    import threading
    from datetime import datetime

    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services.settings import set_setting
    from dnevnik.ui import bulk_check
    from dnevnik.ui import status_check as scu

    company, ids = _bulk_shipments(frame, db)
    with db.session() as s:
        set_setting(s, ce.KEY_SETTING, "zajednicki")
        set_setting(s, f"{ce.KEY_SETTING}:{company}", "firmin")
    calls, main = [], threading.get_ident()

    def fake(access, number):
        assert threading.get_ident() != main
        calls.append((access, number[-2:]))
        if number.endswith("03"):
            raise ce.CityExpressError("City Express ne pronalazi pošiljku.")
        return ce.Result((ce.Event(datetime(2026, 12, 21, 9, 0), 44, "Preuzeta"),
                          ce.Event(datetime(2026, 12, 22, 9, 0), 40, "Isporučeno")), False)

    monkeypatch.setattr(scu, "api_check", fake)
    monkeypatch.setattr(scu, "post_express_check", lambda *a: pytest.fail("nema pristupa za Post Express"))
    dlg = bulk_check.BulkCheckDialog(frame, db, ids)
    text = lambda row, col: dlg.list.GetItemText(row, col)  # noqa: E731
    assert "nema provere" in text(3, 5) and "nije upisan" in text(4, 5)
    assert "završena" in text(5, 5) and "nema broj" in text(6, 5) and not dlg.save_button.IsEnabled()
    finished = dlg._finished
    dlg._finished = lambda stop: (finished(stop), dlg.EndModal(wx.ID_CLOSE))  # zatvori kad je sve provereno
    dlg.start()
    assert text(0, 5) == "Čeka se…" and dlg.save() == 0
    dlg.ShowModal()
    assert calls == [("firmin", "01"), ("firmin", "02"), ("firmin", "03")]
    assert dlg.checked_rows() == [0, 1] and "ne pronalazi" in text(2, 5) and dlg.save_button.IsEnabled()
    assert text(0, 5) == "22.12.2026. 09:00 Isporučeno" and text(0, 4) == "Kurir preuzeo, Isporučena (22.12.2026.)"
    dlg.list.Select(2)
    dlg._show_detail()
    assert dlg.detail.GetLabel() == "Primalac 2: City Express ne pronalazi pošiljku."
    dlg.list.CheckItem(1, False)
    dlg.list.CheckItem(2, True)  # nema predloga: ne može da se štiklira
    dlg._on_checked(type("E", (), {"GetIndex": lambda self: 2})())
    assert not dlg.list.IsItemChecked(2)
    assert dlg.save() == 1 and dlg.changed_ids == [ids[0]] and text(0, 4) == "Upisano"
    assert dlg.checked_rows() == [] and not dlg.save_button.IsEnabled()
    dlg.Destroy()
    with db.session() as s:
        assert s.get(Shipment, ids[0]).delivery_status == DeliveryStatus.DELIVERED.value
        assert s.get(Shipment, ids[1]).delivery_status == DeliveryStatus.IN_TRANSIT.value
        assert any(h.source == "Provera statusa kod kurira" for h in status_history(s, ids[0]))


def test_bulk_check_interrupt_and_menu(frame, db, no_dialogs, monkeypatch):
    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services.bulk_check import Job
    from dnevnik.services.settings import set_setting
    from dnevnik.ui import bulk_check

    _company, ids = _bulk_shipments(frame, db)
    with db.session() as s:
        set_setting(s, ce.KEY_SETTING, "kljuc")
    started = []
    monkeypatch.setattr(bulk_check.threading, "Thread",
                        lambda target, daemon: type("T", (), {"start": lambda self: started.append(target)})())
    dlg = bulk_check.BulkCheckDialog(frame, db, ids)
    dlg.start()
    stop, result = dlg.stop, ce.Result((ce.Event(None, 40, "Isporučeno"),), False)
    dlg._answer(stop, dlg.jobs[0], result, None)
    dlg.interrupt()
    dlg._answer(stop, dlg.jobs[1], result, None)  # zakasneli odgovor
    dlg._finished(stop)
    assert dlg.checked_rows() == [0] and dlg.save_button.IsEnabled() and not dlg.stop_button.IsEnabled()
    assert "prekinuto" in dlg.list.GetItemText(1, 5) and isinstance(dlg.jobs[1], Job)
    dlg.Destroy()

    opened = []
    monkeypatch.setattr(bulk_check.BulkCheckDialog, "ShowModal", lambda d: opened.append(len(d.items)) or wx.ID_CLOSE)
    frame.refresh()
    frame.select_rows([0, 1, 2])
    assert frame.on_bulk_check() == [] and opened == [3] and len(started) >= 1
    menu = frame.GetMenuBar().GetMenu(frame.GetMenuBar().FindMenu("Pošiljke"))
    assert "Proveri označene kod kurira…" in [i.GetItemLabelText() for i in menu.GetMenuItems()]


def test_courier_statuses_window_and_double_click(frame, db, no_dialogs, monkeypatch):
    """1.2.5: „Statusi kod kurira“ — svi statusi City Express-a, predlog i upis; dvoklik na broj ga otvara."""
    from datetime import datetime

    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services.settings import set_setting
    from dnevnik.ui import status_check as scu
    from dnevnik.ui.shipment_table import COLUMNS

    _add_company(frame, db, "Firma ST")
    sid = _add_shipment(frame, db, "Ana", tracking="12345678")
    messages, calls, opened = [], [], []
    monkeypatch.setattr(wx, "MessageBox", lambda msg, *a, **k: messages.append(msg) or wx.OK)
    events = (ce.Event(datetime(2026, 12, 21, 9, 0), 44, "Pošiljka preuzeta"),
              ce.Event(datetime(2026, 12, 22, 11, 5), 40, "Isporučeno"))

    def fake_check(key, number):
        calls.append(number)
        return ce.Result(events, False)

    monkeypatch.setattr(scu, "api_check", fake_check)
    tracking_col = next(i for i, c in enumerate(COLUMNS) if c.ident == "tracking_number")
    recipient_col = next(i for i, c in enumerate(COLUMNS) if c.ident == "recipient_name")
    monkeypatch.setattr(frame, "on_edit", lambda e: opened.append("izmena"))

    def dclick(col):
        evt = wx.grid.GridEvent(frame.grid.GetId(), wx.grid.wxEVT_GRID_CELL_LEFT_DCLICK, frame.grid, 0, col)
        frame._on_cell_dclick(evt)

    # Bez ključa: dvoklik na broj otvara izmenu, a meni kaže gde se upisuje ključ
    dclick(tracking_col)
    assert opened == ["izmena"] and calls == []
    frame.select_rows([0])
    assert not frame.show_courier_statuses() and "Podešavanja" in messages[-1]

    with db.session() as s:
        set_setting(s, ce.KEY_SETTING, "kljuc")
    dlg = scu.CourierStatusDialog(frame, db, sid)
    assert dlg.list.GetItemCount() == 2 and dlg.list.GetItemText(0, 1) == "Isporučeno"  # najnoviji prvi
    assert dlg.list.GetItemText(0, 0) == "22.12.2026. 11:05"
    assert "Predlog" in dlg.info.GetLabel() and dlg.save_button.IsEnabled()
    assert dlg.save() == 2  # preuzeto + isporučena, sa izvorom provere
    dlg.Destroy()
    with db.session() as s:
        assert s.get(Shipment, sid).delivery_status == DeliveryStatus.DELIVERED.value
        assert any(h.source == "Provera statusa kod kurira" for h in status_history(s, sid))
    dlg = scu.CourierStatusDialog(frame, db, sid)  # sada se slaže: nema šta da se upiše
    assert "slaže" in dlg.info.GetLabel() and not dlg.save_button.IsEnabled()

    def failing(key, number):
        raise ce.CityExpressError("Nema veze sa City Express-om.")

    monkeypatch.setattr(scu, "api_check", failing)
    assert dlg.load() is None and "Nema veze" in dlg.info.GetLabel() and dlg.list.GetItemCount() == 0
    assert not dlg.save_button.IsEnabled()
    dlg.Destroy()

    # Sa ključem: dvoklik na broj otvara prozor statusa, na drugu kolonu izmenu
    shown = []
    monkeypatch.setattr(scu.CourierStatusDialog, "ShowModal", lambda d: shown.append(d.item.id) or wx.ID_CLOSE)
    dclick(tracking_col)
    assert shown == [sid] and opened == ["izmena"]
    dclick(recipient_col)
    assert opened == ["izmena", "izmena"]


def test_courier_statuses_other_courier(frame, db, no_dialogs, monkeypatch):
    from dnevnik.services.couriers import list_couriers
    from dnevnik.services.shipments import ShipmentInput, create_shipment

    _add_company(frame, db, "Firma ST2")
    with db.session() as s:
        bex = next(c.id for c in list_couriers(s) if c.name == "BEX")
        create_shipment(s, ShipmentInput(company_id=frame.current_company_id(), courier_id=bex,
                                         sent_date=date(2026, 12, 5), recipient_name="Bojan",
                                         recipient_phone="064 111 222", postage="350", tracking_number="206897445"))
    frame.refresh()
    messages = []
    monkeypatch.setattr(wx, "MessageBox", lambda msg, *a, **k: messages.append(msg) or wx.OK)
    frame.select_rows([0])
    assert not frame.show_courier_statuses() and "samo City Express" in messages[-1]
    menu = frame.GetMenuBar().GetMenu(frame.GetMenuBar().FindMenu("Pošiljke"))
    assert "Statusi kod kurira…" in [i.GetItemLabelText() for i in menu.GetMenuItems()]


def test_waiting_for_courier_does_not_freeze(frame, monkeypatch):
    """1.2.6: kurir se pita u pomoćnoj niti; prozor obrađuje događaje i čekanje može da se prekine."""
    import threading

    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services.courier_api import CourierApiError
    from dnevnik.ui import status_check as scu

    release = threading.Event()
    main = threading.get_ident()
    result = ce.Result((), False)

    def slow(key, number):
        assert threading.get_ident() != main
        assert release.wait(10), "glavna nit nije obrađivala događaje"
        return result

    opened = []

    class Dialog(scu.WaitDialog):
        def __init__(self, parent):
            super().__init__(parent)
            opened.append(self)

    monkeypatch.setattr(scu, "WaitDialog", Dialog)

    monkeypatch.setattr(scu, "WAIT_BEFORE_DIALOG_S", 0.01)
    monkeypatch.setattr(scu, "api_check", slow)
    wx.CallLater(100, release.set)  # okida samo ako glavna nit obrađuje događaje
    assert scu.ask_courier(frame, "k", "1") is result
    release.clear()

    def press_stop():
        stop = opened[-1].FindWindow(wx.ID_CANCEL)
        stop.ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, stop.GetId()))  # kao klik na „Prekini“

    wx.CallLater(100, press_stop)
    with pytest.raises(CourierApiError, match="prekinuta"):
        scu.ask_courier(frame, "k", "1")
    assert len(opened) == 2 and not release.is_set()  # prekinuto pre nego što je kurir odgovorio
    release.set()
    assert frame.IsEnabled()

    def failing(key, number):
        raise ce.CityExpressError("greška kurira")

    monkeypatch.setattr(scu, "api_check", failing)
    with pytest.raises(ce.CityExpressError, match="greška kurira"):
        scu.ask_courier(frame, "k", "1")
