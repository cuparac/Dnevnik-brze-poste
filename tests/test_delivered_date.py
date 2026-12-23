"""1.2.10: datum isporuke — izbor uz „Isporučena“, datum od kurira, ispravka i prenos iz starijih verzija."""

from datetime import date, datetime, timedelta

import pytest

from dnevnik.db.models import DeliveryStatus, Shipment
from dnevnik.services import ValidationError, finance
from dnevnik.services import cityexpress_api as ce
from dnevnik.services import postexpress_api as pe
from dnevnik.services import shipments as sh
from dnevnik.services.couriers import list_couriers
from dnevnik.services.status_check import apply_check, check_items

TODAY = date.today()
DELIVERED, TRANSIT = DeliveryStatus.DELIVERED, DeliveryStatus.IN_TRANSIT


def ago(days):
    return TODAY - timedelta(days=days)


def _add(session, company, name="Primalac", sent=10, courier="City Express", **extra):
    cid = next(c.id for c in list_couriers(session) if c.name == courier)
    return sh.create_shipment(session, sh.ShipmentInput(
        company_id=company.id, courier_id=cid, sent_date=None if sent is None else ago(sent), recipient_name=name,
        postage="300,00", picked_up=sent is not None, **extra))


@pytest.fixture
def frame(db, session, two_companies):
    import wx

    from dnevnik.ui.main_window import MainFrame

    app = wx.App(False)  # noqa: F841 - mora da postoji dok test traje
    window = MainFrame(db)
    window.Show()
    yield window
    window.Destroy()


@pytest.fixture
def errors(monkeypatch):
    from dnevnik.ui import bulk_check, dialogs, main_window

    shown = []
    for module in (dialogs, main_window, bulk_check):
        monkeypatch.setattr(module, "show_errors", lambda parent, errs: shown.append(errs))
    return shown


# --- servis -------------------------------------------------------------------------------
def test_status_sets_today_or_chosen_day(session, two_companies):
    a, _b = two_companies
    first, second = _add(session, a, "Prva"), _add(session, a, "Druga")
    sh.set_delivery_status(session, [first.id], DELIVERED)
    assert first.delivered_date == TODAY and finance.finance_history(session, first.id) == []
    # bez datuma se već isporučenoj ne menja, a sa datumom se ispravlja i beleži
    assert sh.set_delivery_status(session, [first.id, second.id], DELIVERED, day=ago(3)) == 2
    assert first.delivered_date == second.delivered_date == ago(3)
    assert sh.set_delivery_status(session, [first.id], DELIVERED) == 0 and first.delivered_date == ago(3)
    entry = finance.finance_history(session, first.id)[0]
    assert entry.field == "Datum isporuke" and entry.new_value == ago(3).strftime("%d.%m.%Y.")
    sh.set_delivery_status(session, [first.id], TRANSIT)
    assert first.delivered_date is None


def test_wrong_day_is_refused_for_all(session, two_companies):
    a, _b = two_companies
    old, fresh = _add(session, a, "Stara", 10), _add(session, a, "Nova", 2)
    for day, text in ((ago(5), "Nova: Datum isporuke"), (ago(-1), "budućnosti")):
        with pytest.raises(ValidationError) as err:
            sh.set_delivery_status(session, [old.id, fresh.id], DELIVERED, day=day)
        assert text in err.value.errors[0] and len(err.value.errors) == 1
    assert old.delivery_status == fresh.delivery_status == TRANSIT.value and old.delivered_date is None


def test_edit_keeps_unknown_date_and_copy_has_none(session, two_companies):
    a, _b = two_companies
    unknown = _add(session, a, delivery_status=DELIVERED)
    assert unknown.delivered_date is None
    data = sh.shipment_to_input(session, unknown.id)
    data.note = "izmena"
    sh.update_shipment(session, unknown.id, data)
    assert unknown.delivered_date is None  # datum koji se ne zna se ne izmišlja
    data.delivered_date = ago(4)
    sh.update_shipment(session, unknown.id, data)
    assert unknown.delivered_date == ago(4) and sh.copy_input(session, unknown.id).delivered_date is None
    data.delivered_date = ago(20)
    with pytest.raises(ValidationError):
        sh.update_shipment(session, unknown.id, data)
    data.delivered_date, data.delivery_status = ago(4), DeliveryStatus.RETURNED
    sh.update_shipment(session, unknown.id, data)
    assert unknown.delivered_date is None


def test_date_from_courier(session, two_companies):
    a, _b = two_companies
    s = _add(session, a, sent=None)
    events = (ce.Event(datetime.combine(ago(6), datetime.min.time()), 10, "uneta"),
              ce.Event(datetime.combine(ago(5), datetime.min.time()), 20, "preuzeta"),
              ce.Event(datetime.combine(ago(2), datetime.min.time()), 40, "isporučena"))
    result = ce.Result(events, False)
    assert (result.picked_up_day, result.delivered_day) == (ago(5), ago(2))
    assert ce.Result(events[:2], False).delivered_day is None
    assert ce.Result((ce.Event(None, 40, "bez vremena"),), False).delivered_day is None
    assert apply_check(session, s.id, True, result.delivery, result.delivered_day, result.picked_up_day) == 2
    assert (s.sent_date, s.delivered_date) == (ago(5), ago(2))
    assert check_items(session, [s.id])[0].delivered_date == ago(2)
    manual = _add(session, a, sent=None)  # bez podatka od kurira datum slanja ne može biti posle isporuke
    apply_check(session, manual.id, True, DELIVERED, ago(2))
    assert (manual.sent_date, manual.delivered_date) == (ago(2), ago(2))


def test_post_express_day():
    def event(days, code, detail="", **kw):
        return pe.Event(datetime.combine(ago(days), datetime.min.time()), code, detail, "", **kw)

    assert pe.Result((event(5, "PR"), event(2, "UR"))).delivered_day == ago(2)
    assert pe.Result((event(5, "PR"), event(2, "UR"))).picked_up_day == ago(5)
    recalled = pe.Result((event(5, "PR"), event(3, "UR", pe.RECALLED), event(2, "UR"), event(1, "UR", temporary=True)))
    assert recalled.delivered_day == ago(2)
    assert pe.Result((event(5, "PR"), event(2, "UR", returning=True))).delivered_day is None


def test_import_export_roundtrip(session, two_companies, tmp_path):
    from openpyxl import Workbook, load_workbook

    from dnevnik.services.exports import ReportInfo, export_xlsx
    from dnevnik.services.importer import preview_import, run_import

    a, _b = two_companies
    book = Workbook()
    ws = book.active
    ws.append(["Datum slanja", "Kurir", "Primalac", "Poštarina", "Preuzeto", "Isporuka", "Datum isporuke"])
    ws.append([ago(9), "BEX", "Poznat", "300", "Da", "Isporučena", ago(7)])
    ws.append([ago(9), "BEX", "Nepoznat", "300", "Da", "Isporučena", None])
    ws.append([ago(9), "BEX", "Na putu", "300", "Da", "", ago(7)])
    ws.append([ago(9), "BEX", "Greška", "300", "Da", "Isporučena", ago(12)])
    book.save(tmp_path / "u.xlsx")
    preview = preview_import(session, tmp_path / "u.xlsx", a.id)
    assert "pre datuma slanja" in preview.rows[3].messages[0]
    preview.rows.pop()
    run_import(session, preview)
    rows = {r.recipient_name: r for r in sh.list_rows(session, sh.ShipmentFilter())}
    assert {n: r.delivered_date for n, r in rows.items()} == {"Poznat": ago(7), "Nepoznat": None, "Na putu": None}
    path = export_xlsx(list(rows.values()), sh.totals(session, sh.ShipmentFilter()), ReportInfo("P", "A", "2026"),
                       tmp_path / "i.xlsx")
    values = [c for row in load_workbook(path).active.iter_rows(values_only=True) for c in row]
    assert "Datum isporuke" in values and any(isinstance(v, datetime) and v.date() == ago(7) for v in values)


def test_upgrade_takes_day_from_history(tmp_path):
    """Baza iz 1.2.9: dan upisa statusa postaje datum isporuke, osim kada je pre slanja ili ga nema u istoriji."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    from dnevnik.db.models import StatusChange
    from dnevnik.db.session import migrations_dir, open_database
    from dnevnik.services.companies import CompanyInput, create_company

    path = tmp_path / "stara.sqlite3"
    db = open_database(path)
    with db.session() as s:
        a = create_company(s, CompanyInput(name="A"))
        known, before, returned = (_add(s, a, n) for n in ("Poznat", "Pre slanja", "Vraćena"))
        _add(s, a, "Bez istorije", delivery_status=DELIVERED)
        sh.set_delivery_status(s, [known.id, before.id, returned.id], DELIVERED)
        for shipment, days in ((known, 4), (before, 30), (returned, 4)):
            change = s.query(StatusChange).filter_by(shipment_id=shipment.id).one()
            change.changed_at = datetime.combine(ago(days), datetime.max.time())
        sh.set_delivery_status(s, [returned.id], DeliveryStatus.RETURNED)
    db.close()
    engine, cfg = create_engine(f"sqlite:///{path}"), Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.downgrade(cfg, "0012")
    engine.dispose()
    db = open_database(path)
    try:
        with db.session() as s:
            assert {x.recipient_name: x.delivered_date for x in s.query(Shipment)} == {
                "Poznat": ago(4), "Pre slanja": None, "Vraćena": None, "Bez istorije": None}
    finally:
        db.close()


# --- prozori ------------------------------------------------------------------------------
def _choose(box, status, event):
    import wx

    box.SetSelection(status)
    box.ProcessEvent(wx.CommandEvent(event, box.GetId()))


def test_status_dialog(frame, session, two_companies, errors, monkeypatch):
    import wx

    from dnevnik.ui.dialogs import StatusDialog

    s = _add(session, two_companies[0], sent=None)
    dlg = StatusDialog(frame, 1)
    ended = []
    monkeypatch.setattr(dlg, "EndModal", ended.append)
    assert not dlg.delivered.IsEnabled() and dlg.chosen_delivered_day() is None
    dlg.pickup.SetSelection(2)
    _choose(dlg.delivery, 1 + list(DeliveryStatus).index(DELIVERED), wx.wxEVT_RADIOBOX)
    assert dlg.delivered.IsEnabled() and dlg.chosen_delivered_day() is None  # prazno = danas
    for wrong in ("99.99.2026.", ago(-2).strftime("%d.%m.%Y.")):
        dlg.delivered.ChangeValue(wrong)
        dlg._on_ok(None)
    assert len(errors) == 2 and ended == []
    dlg.delivered.set_date(ago(3))
    dlg._on_ok(None)
    assert ended == [wx.ID_OK]
    frame.change_status([s.id], dlg.chosen_pickup(), dlg.chosen_delivery(), "", dlg.chosen_delivered_day())
    dlg.Destroy()
    session.refresh(s)
    assert (s.picked_up, s.sent_date, s.delivered_date) == (True, ago(3), ago(3))
    late = _add(session, two_companies[0], sent=1)
    frame.change_status([late.id], False, DELIVERED, "", ago(3))  # greška: ništa se ne menja, ni preuzimanje
    session.refresh(late)
    assert len(errors) == 3 and late.picked_up and late.delivery_status == TRANSIT.value


def test_shipment_dialog(frame, db, session, two_companies, errors):
    import wx

    from dnevnik.ui.dialogs import ShipmentDialog

    a, _b = two_companies
    s, delivered = _add(session, a), list(DeliveryStatus).index(DELIVERED)

    def open_dialog(sid):
        session.expire_all()
        return ShipmentDialog(frame, db, a.id, shipment_id=sid, initial=sh.shipment_to_input(session, sid))

    dlg = open_dialog(s.id)
    assert not dlg.delivered.IsShown() and not dlg.is_dirty()
    _choose(dlg.delivery, delivered, wx.wxEVT_CHOICE)
    assert dlg.delivered.IsShown() and dlg.delivered.get_date() == TODAY  # ponuđen je današnji
    dlg.delivered.ChangeValue("31.02.2026.")
    assert not dlg.save() and errors[-1][0].startswith("Datum isporuke")
    dlg.delivered.set_date(ago(2))
    assert dlg.save()
    dlg.Destroy()
    dlg = open_dialog(s.id)  # naknadna ispravka
    assert dlg.delivered.get_date() == ago(2)
    dlg.delivered.set_date(ago(4))
    assert dlg.save()
    dlg.Destroy()
    session.expire_all()
    assert s.delivered_date == ago(4)
    unknown = _add(session, a, delivery_status=DELIVERED)
    dlg = open_dialog(unknown.id)
    assert dlg.delivered.IsShown() and dlg.delivered.GetValue() == "" and dlg.save()
    dlg.Destroy()
    session.expire_all()
    assert unknown.delivered_date is None


def _courier_result(days_picked, days_delivered):
    return ce.Result((ce.Event(datetime.combine(ago(days_picked), datetime.min.time()), 20, "preuzeta"),
                      ce.Event(datetime.combine(ago(days_delivered), datetime.min.time()), 40, "isporučena")), False)


@pytest.fixture
def courier(session, monkeypatch):
    from dnevnik.services.settings import set_setting
    from dnevnik.ui import status_check

    set_setting(session, ce.KEY_SETTING, "probni")
    monkeypatch.setattr(status_check, "copy_to_clipboard", lambda text: True)
    monkeypatch.setattr(status_check, "ask_courier", lambda *a: _courier_result(6, 3))
    return status_check


def test_check_dialog_uses_courier_date_or_choice(frame, db, session, two_companies, courier, errors):
    a, _b = two_companies
    asked = _add(session, a, sent=None, tracking_number="68800112345678")
    manual = _add(session, a, "Ručno", tracking_number="68800112345679")
    dlg = courier.StatusCheckDialog(frame, db, [asked.id, manual.id])
    assert not dlg.delivered.IsEnabled()
    dlg.check_api()
    assert dlg.delivered.IsEnabled() and dlg.delivered.get_date() == ago(3)
    assert dlg.save_current() == 2 and ago(3).strftime("%d.%m.%Y.") in dlg.list.GetItemText(0, 5)
    dlg.delivery.SetSelection(list(DeliveryStatus).index(DELIVERED))
    dlg._update_delivered()
    dlg.delivered.set_date(ago(20))  # pre slanja
    assert dlg.save_current() == 0 and len(errors) == 1
    dlg.delivered.set_date(ago(1))
    assert dlg.save_current() == 1
    dlg.Destroy()
    session.expire_all()
    assert (asked.sent_date, asked.delivered_date, manual.delivered_date) == (ago(6), ago(3), ago(1))


def test_courier_statuses_correct_the_date(frame, db, session, two_companies, courier):
    s = _add(session, two_companies[0], tracking_number="68800112345678")
    sh.set_delivery_status(session, [s.id], DELIVERED)  # upisano danas, a isporučeno pre tri dana
    dlg = courier.CourierStatusDialog(frame, db, s.id)
    assert dlg.save_button.IsEnabled() and ago(3).strftime("%d.%m.%Y.") in dlg.info.GetLabel()
    assert dlg.save() == 1
    dlg.Destroy()
    session.expire_all()
    assert s.delivered_date == ago(3) and s.sent_date == ago(10)
    dlg = courier.CourierStatusDialog(frame, db, s.id)
    assert not dlg.save_button.IsEnabled()
    dlg.Destroy()


def test_bulk_check_saves_dates(frame, db, session, two_companies, courier, errors):
    from dnevnik.ui.bulk_check import COL_PROGRAM, COL_PROPOSAL, BulkCheckDialog

    a, _b = two_companies
    good = _add(session, a, tracking_number="68800112345678")
    wrong = _add(session, a, "Kasnije poslata", sent=1, tracking_number="68800112345679")
    dlg = BulkCheckDialog(frame, db, [good.id, wrong.id])
    import threading

    stop = dlg.stop = threading.Event()
    for job in dlg.jobs:
        dlg._answer(stop, job, _courier_result(6, 3), None)
    dlg._finished(stop)
    day = ago(3).strftime("%d.%m.%Y.")
    assert day in dlg.list.GetItemText(0, COL_PROPOSAL)
    assert dlg.save() == 1 and "Kasnije poslata" in errors[0][0]
    assert day in dlg.list.GetItemText(0, COL_PROGRAM) and dlg.checked_rows() == [1]
    dlg.Destroy()
    session.expire_all()
    assert good.delivered_date == ago(3) and wrong.delivery_status == TRANSIT.value
