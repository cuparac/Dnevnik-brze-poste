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


@pytest.fixture
def frame(app, db):
    f = MainFrame(db)
    f.Show()
    yield f
    f.Destroy()


def _run_modal(dlg, fill):
    """Pokreće pravi modalni dijalog, popunjava ga i pritiska „Sačuvaj“."""
    def act():
        fill(dlg)
        dlg._on_ok(None)
        if dlg.IsModal():  # validacija nije prošla, dijalog je ostao otvoren
            dlg.EndModal(wx.ID_CANCEL)
    wx.CallAfter(act)
    return dlg.ShowModal()


def _add_company(frame, db, name):
    dlg = CompanyDialog(frame, db)
    result = _run_modal(dlg, lambda d: d.name.SetValue(name))
    created = dlg.created_id
    dlg.Destroy()
    assert result == wx.ID_OK
    frame.reload_choices(select_company_id=created)
    frame.refresh()
    return created


def _add_shipment(frame, db, recipient, postage="350,00"):
    dlg = ShipmentDialog(frame, db, frame.current_company_id())

    def fill(d):
        d.recipient.SetValue(recipient)
        d.postage.SetValue(postage)
        d.cod.SetValue("1.000,00")
        d.tracking.SetValue("688 001/12345678")

    result = _run_modal(dlg, fill)
    dlg.Destroy()
    if result == wx.ID_OK:
        frame.reload_choices()
        frame.refresh()
    return result


def test_main_window_starts_empty(frame):
    assert frame.grid.GetNumberRows() == 0
    assert frame.company_choice.GetStringSelection() == "Sve firme"
    assert "Pošiljaka: 0" in frame.status.GetStatusText(0)


def test_add_company_and_shipment_through_forms(frame, db):
    _add_company(frame, db, "Firma Šabac")
    assert frame.company_choice.GetStringSelection() == "Firma Šabac"
    assert _add_shipment(frame, db, "Đura Jakšić") == wx.ID_OK
    assert frame.grid.GetNumberRows() == 1
    assert frame.grid.GetCellValue(0, 5) == "Đura Jakšić"
    assert frame.grid.GetCellValue(0, 9) == "350,00"
    assert "Pošiljaka: 1" in frame.status.GetStatusText(0)


def test_validation_keeps_dialog_open_and_saves_nothing(frame, db, monkeypatch):
    shown = []
    monkeypatch.setattr(dialogs, "show_errors", lambda parent, errors: shown.append(errors))
    _add_company(frame, db, "Firma X")
    assert _add_shipment(frame, db, "", postage="") == wx.ID_CANCEL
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
