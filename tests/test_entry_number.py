"""1.2.15: redni broj pripada pošiljci (po unosu), a prečice pri ažuriranju ostaju netaknute."""
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

from dnevnik.services import shipments as sh
from dnevnik.services.exports import ReportInfo, export_pdf, export_xlsx
from test_feedback_1212 import _data


@pytest.fixture
def frame(wx_app, db, session, two_companies):
    from dnevnik.ui.main_window import MainFrame

    window = MainFrame(db)
    window.Show()
    yield window
    window.Destroy()


def _numbers(session, **flt):
    return {r.recipient_name: r.number for r in sh.list_rows(session, sh.ShipmentFilter(**flt))}


def _make(session, companies, courier):
    ids = {}
    for i, name in enumerate(("Prva", "Druga", "Treća", "Četvrta")):
        data = _data(companies[i % 2], courier)
        data.recipient_name = name
        data.sent_date = date(2026, 5, 20 - i)  # datum slanja ne utiče na broj
        ids[name] = sh.create_shipment(session, data).id
    session.commit()
    return ids


def test_number_follows_shipment(session, two_companies, city_express):
    ids = _make(session, two_companies, city_express)
    everything = {"Prva": 1, "Druga": 2, "Treća": 3, "Četvrta": 4}  # sve firme: kako je koja uneta
    a, b = (c.id for c in two_companies[:2])
    assert _numbers(session) == everything
    assert _numbers(session, search="treća") == {"Treća": 3}  # filter ne menja broj
    assert _numbers(session, company_id=a) == {"Prva": 1, "Treća": 2}  # svaka firma ima svoje brojeve od 1
    assert _numbers(session, company_id=a, search="treća") == {"Treća": 2}
    assert _numbers(session, company_id=b) == {"Druga": 1, "Četvrta": 2}
    for key in ("recipient_name", "sent_date"):
        for desc in (True, False):
            assert {r.recipient_name: r.number for r in sh.list_rows(session, sh.ShipmentFilter(), key, desc)} == everything
    sh.delete_shipments(session, [ids["Druga"]])
    session.commit()
    assert _numbers(session) == {"Prva": 1, "Treća": 2, "Četvrta": 3}  # samo brojevi iznad obrisane
    assert _numbers(session, company_id=b) == {"Četvrta": 1} and _numbers(session, company_id=a) == {"Prva": 1, "Treća": 2}
    sh.restore_shipments(session, [ids["Druga"]])
    session.commit()
    assert _numbers(session) == everything


def test_number_in_table_and_reports(frame, session, two_companies, city_express, tmp_path):
    _make(session, two_companies, city_express)
    frame.refresh()
    shown = lambda: [(frame.table.GetValue(i, 0), r.recipient_name) for i, r in enumerate(frame.table.rows)]  # noqa: E731
    assert shown() == [("4", "Četvrta"), ("3", "Treća"), ("2", "Druga"), ("1", "Prva")]
    frame.sort_by_column(0)
    assert [n for n, _ in shown()] == ["1", "2", "3", "4"]
    frame.reload_choices(select_company_id=two_companies[1].id)
    frame.refresh()
    assert shown() == [("1", "Druga"), ("2", "Četvrta")]
    flt = sh.ShipmentFilter(company_id=two_companies[1].id)
    rows, totals, info = sh.list_rows(session, flt), sh.totals(session, flt), ReportInfo("P", "B", "2026")
    ws = load_workbook(export_xlsx(rows, totals, info, tmp_path / "a.xlsx", ["rb", "recipient_name"])).active
    assert [(ws.cell(6, 1).value, ws.cell(6, 2).value), (ws.cell(7, 1).value, ws.cell(7, 2).value)] == [
        (2, "Četvrta"), (1, "Druga")]
    assert export_pdf(rows, totals, info, tmp_path / "a.pdf").stat().st_size > 1000


def test_installer_leaves_existing_shortcuts():
    text = (Path(__file__).parents[1] / "packaging" / "DnevnikBrzePoste.iss").read_text(encoding="utf-8-sig")
    icons = [line for line in text.split("[Icons]")[1].split("[Run]")[0].splitlines() if line.startswith("Name:")]
    assert len(icons) == 2 and all("Check: NeedsShortcut(" in line for line in icons)
