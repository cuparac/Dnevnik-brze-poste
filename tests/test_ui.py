"""Provera glavnog prozora i formi (zahteva grafičko okruženje)."""

import pytest

wx = pytest.importorskip("wx")

from dnevnik.ui import dialogs  # noqa: E402
from dnevnik.ui.dialogs import CompanyDialog, ShipmentDialog  # noqa: E402
from dnevnik.ui.main_window import MainFrame  # noqa: E402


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


def _add_shipment(frame, db, recipient, postage="350,00"):
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.recipient.SetValue(recipient)
    dlg.postage.SetValue(postage)
    dlg.cod.SetValue("1.000,00")
    dlg.tracking.SetValue("688 001/12345678")
    saved = dlg.save()
    dlg.Destroy()
    if saved:
        frame.reload_choices()
        frame.refresh()
    return saved


def test_main_window_starts_empty(frame):
    assert frame.grid.GetNumberRows() == 0
    assert frame.company_choice.GetStringSelection() == "Sve firme"
    assert "Pošiljaka: 0" in frame.status.GetStatusText(0)


def test_add_company_and_shipment_through_forms(frame, db):
    _add_company(frame, db, "Firma Šabac")
    assert frame.company_choice.GetStringSelection() == "Firma Šabac"
    assert _add_shipment(frame, db, "Đura Jakšić")
    assert frame.grid.GetNumberRows() == 1
    assert frame.grid.GetCellValue(0, 5) == "Đura Jakšić"
    assert frame.grid.GetCellValue(0, 9) == "350,00"
    assert "Pošiljaka: 1" in frame.status.GetStatusText(0)


def test_validation_shows_errors_and_saves_nothing(frame, db, monkeypatch):
    shown = []
    monkeypatch.setattr(dialogs, "show_errors", lambda parent, errors: shown.append(errors))
    _add_company(frame, db, "Firma X")
    assert not _add_shipment(frame, db, "", postage="")
    assert shown and "Primalac je obavezan." in shown[0]
    assert frame.grid.GetNumberRows() == 0


def test_switching_company_refreshes_table(frame, db):
    a = _add_company(frame, db, "Firma A")
    _add_shipment(frame, db, "Primalac A")
    _add_company(frame, db, "Firma B")
    _add_shipment(frame, db, "Primalac B1")
    _add_shipment(frame, db, "Primalac B2")

    frame.company_choice.SetSelection(frame.company_ids.index(a))
    frame.refresh()
    assert frame.grid.GetNumberRows() == 1
    frame.company_choice.SetSelection(0)  # Sve firme
    frame.refresh()
    assert frame.grid.GetNumberRows() == 3


def test_sort_by_column_click(frame, db):
    _add_company(frame, db, "Firma S")
    for name in ["Bojan", "Ana", "Ceca"]:
        _add_shipment(frame, db, name)

    class FakeEvent:
        def GetCol(self):
            return 5  # Primalac

    frame._on_label_click(FakeEvent())
    assert [frame.grid.GetCellValue(r, 5) for r in range(3)] == ["Ana", "Bojan", "Ceca"]
    frame._on_label_click(FakeEvent())
    assert [frame.grid.GetCellValue(r, 5) for r in range(3)] == ["Ceca", "Bojan", "Ana"]


def test_app_configuration_used_at_startup(app):
    from dnevnik.__main__ import configure_app

    configure_app(app)
    assert app.GetAppName() == "Dnevnik brze pošte"
    assert app.locale.IsOk()


def test_date_field_is_day_month_year(frame, db):
    from datetime import date

    _add_company(frame, db, "Firma D")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    assert dlg.sent.GetValue() == date.today().strftime("%d.%m.%Y.")
    dlg.sent.SetValue("3.4.2026")
    dlg.recipient.SetValue("Primalac D")
    dlg.postage.SetValue("100")
    assert dlg.save()
    dlg.Destroy()
    frame.reload_choices()
    frame.refresh()
    from dnevnik.ui.shipment_table import COLUMNS

    col = [c.key for c in COLUMNS].index("sent_date")
    assert frame.grid.GetCellValue(0, col) == "03.04.2026."


def test_invalid_date_is_rejected(frame, db, monkeypatch):
    _add_company(frame, db, "Firma E")
    shown = []
    monkeypatch.setattr(dialogs, "show_errors", lambda parent, errors: shown.extend(errors))
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    dlg.sent.SetValue("31.02.2026")
    dlg.recipient.SetValue("X")
    dlg.postage.SetValue("100")
    assert not dlg.save()
    dlg.Destroy()
    assert any("ne postoji" in e for e in shown)


def test_city_express_prefix_choice(frame, db):
    _add_company(frame, db, "Firma F")
    dlg = ShipmentDialog(frame, db, frame.current_company_id())
    names = [c[1] for c in dlg.couriers]
    dlg.courier.SetSelection(names.index("City Express"))
    dlg._update_prefixes()
    assert dlg.prefix.IsShown()
    assert [dlg.prefix.GetString(i) for i in range(dlg.prefix.GetCount())] == ["688001", "688002", "688005"]
    dlg.prefix.SetSelection(2)
    dlg.tracking.SetValue("123 456")
    assert dlg.tracking_number() == "688005123456"
    dlg.tracking.SetValue("688002999")  # ceo broj ukucan: početak se ne dodaje dvaput
    assert dlg.tracking_number() == "688002999"
    dlg.courier.SetSelection(names.index("BEX"))
    dlg._update_prefixes()
    assert not dlg.prefix.IsShown()
    dlg.tracking.SetValue("BX 1")
    assert dlg.tracking_number() == "BX1"
    dlg.Destroy()


def test_calendar_dialog_starts_on_current_date(frame):
    from datetime import date

    from dnevnik.ui.dialogs import CalendarDialog

    dlg = CalendarDialog(frame, date(2026, 3, 7))
    assert dlg.pick() == date(2026, 3, 7)
    dlg.Destroy()
