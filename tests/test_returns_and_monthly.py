"""1.2.3: trošak povrata, mesečni izveštaj, druga rezervna kopija."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from dnevnik.db.models import DeliveryStatus, PostagePayer
from dnevnik.services import ValidationError
from dnevnik.services import shipments as sh
from dnevnik.services.backup import (KIND_AUTO, KIND_SECOND, AutoSettings, BackupError, SecondBackupError, auto_backup,
                                     auto_settings, integrity_ok, list_records, save_auto_settings)
from dnevnik.services.couriers import list_couriers
from dnevnik.services.finance import finance_history
from dnevnik.services.monthly import monthly_report
from dnevnik.services.stats import breakdown, summary, tiles

RETURNED, DELIVERED, TRANSIT = DeliveryStatus.RETURNED, DeliveryStatus.DELIVERED, DeliveryStatus.IN_TRANSIT


def _make(session, company, courier, day, status=TRANSIT, cost="", cod="", postage="300,00", **extra):
    cid = next(c.id for c in list_couriers(session) if c.name == courier)
    return sh.create_shipment(session, sh.ShipmentInput(
        company_id=company.id, courier_id=cid, sent_date=day, recipient_name="Đorđe", postage=postage, cod_amount=cod,
        picked_up=True, delivery_status=status, return_cost=cost, **extra))


# --- trošak povrata ---------------------------------------------------------------------
def test_return_cost_counts_only_returned(session, two_companies):
    a, b = two_companies
    day = date(2026, 11, 3)
    first = _make(session, a, "BEX", day, RETURNED, "250,50")
    unknown = _make(session, a, "BEX", day, RETURNED)
    _make(session, a, "AKS", day, DELIVERED)
    _make(session, b, "BEX", day, RETURNED, "100")
    flt = sh.ShipmentFilter(company_id=a.id)
    for figures in (summary(session, flt), sh.totals(session, flt)):
        assert (figures.returned, figures.return_cost, figures.return_cost_count) == (2, Decimal("250.50"), 1)
    by_courier = {r.label: r.figures for r in breakdown(session, sh.ShipmentFilter(), "courier")}
    assert by_courier["BEX"].return_cost == Decimal("350.50") and by_courier["AKS"].returned == 0
    tile = {t.key: t for t in tiles(summary(session, flt))}
    assert tile["returned"].value == "2" and tile["return_cost"].value == "250,50 RSD"
    assert len(sh.list_rows(session, sh.ShipmentFilter(company_id=a.id, **tile["returned"].filter))) == 2

    # Promena statusa: trošak se ne gubi, ali se ne računa dok pošiljka nije „Vraćena“.
    sh.set_delivery_status(session, [first.id], DELIVERED)
    assert summary(session, flt).return_cost == 0 and sh.totals(session, flt).return_cost == 0
    assert next(r for r in sh.list_rows(session, flt) if r.id == first.id).return_cost is None
    assert sh.set_return_cost(session, [first.id, unknown.id], "80") == 1  # isporučena se preskače
    sh.set_delivery_status(session, [first.id], RETURNED)
    assert summary(session, flt).return_cost == Decimal("330.50")
    assert sh.set_return_cost(session, [first.id], "") == 0  # prazno ne menja


def test_return_cost_edit_history_copy_and_validation(session, two_companies):
    a, _b = two_companies
    s = _make(session, a, "BEX", date(2026, 11, 3), RETURNED, "200")
    data = sh.shipment_to_input(session, s.id)
    assert data.return_cost == "200,00"
    data.return_cost = "350"
    sh.update_shipment(session, s.id, data)
    assert s.return_cost == Decimal("350.00")
    entry = finance_history(session, s.id)[0]
    assert (entry.field, entry.old_value, entry.new_value) == ("Trošak povrata", "200,00 RSD", "350,00 RSD")
    copy = sh.copy_input(session, s.id)
    assert copy.return_cost == "" and copy.delivery_status == TRANSIT
    for bad in ("abc", "-5"):
        data.return_cost = bad
        with pytest.raises(ValidationError):
            sh.update_shipment(session, s.id, data)
        with pytest.raises(ValidationError):
            sh.set_return_cost(session, [s.id], bad)
    data.return_cost = ""
    sh.update_shipment(session, s.id, data)
    assert s.return_cost is None


def test_return_cost_in_excel(session, two_companies, tmp_path):
    from openpyxl import load_workbook

    from dnevnik.services.exports import ReportInfo, export_xlsx, finance_summary

    a, _b = two_companies
    _make(session, a, "BEX", date(2026, 11, 3), DELIVERED)
    flt = sh.ShipmentFilter()
    assert all(line[0] != "Trošak povrata" for line in finance_summary(sh.totals(session, flt)))
    _make(session, a, "BEX", date(2026, 11, 3), RETURNED, "250,50")
    path = export_xlsx(sh.list_rows(session, flt), sh.totals(session, flt), ReportInfo("P", "A", "2026"),
                       tmp_path / "p.xlsx")
    rows = list(load_workbook(path).active.iter_rows(values_only=True))
    col = rows[4].index("Trošak povrata")
    assert [r[col] for r in rows[5:7]] == [250.5, None]
    last = [v for v in rows[-1] if v is not None]
    assert last == ["Trošak povrata", 250.5, "vraćeno: 1, trošak upisan za 1"]


def test_old_database_gets_return_cost(tmp_path, two_companies):
    """Baza iz 1.2.2 (migracija 0011) se nadograđuje, a podaci ostaju."""
    import sqlite3

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    from dnevnik.db.session import migrations_dir, open_database

    path = tmp_path / "stara.sqlite3"
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0011")
    engine.dispose()
    con = sqlite3.connect(path)
    con.execute("INSERT INTO company (name, is_archived) VALUES ('Stara', 0)")
    con.execute("INSERT INTO shipment (company_id, courier_id, created_at, sent_date, recipient_name, postage_payer, "
                "cod_amount, picked_up, delivery_status, is_deleted) VALUES (1, 1, '2026-11-01 10:00:00', "
                "'2026-11-02', 'Žika', 'posiljalac', 0, 1, 'vracena', 0)")
    con.commit()
    con.close()
    database = open_database(path)
    try:
        with database.session() as s:
            row = sh.list_rows(s, sh.ShipmentFilter())[0]
            assert row.recipient_name == "Žika" and row.return_cost is None
            assert sh.set_return_cost(s, [row.id], "300") == 1
            assert summary(s, sh.ShipmentFilter()).return_cost == Decimal("300.00")
    finally:
        database.close()


# --- mesečni izveštaj -------------------------------------------------------------------
def test_monthly_report(session, two_companies, tmp_path, monkeypatch):
    import reportlab.platypus as platypus

    from dnevnik.services.exports import export_monthly_pdf

    a, b = two_companies
    _make(session, a, "BEX", date(2026, 11, 1), DELIVERED, cod="1.000,00")
    _make(session, a, "BEX", date(2026, 11, 30), RETURNED, "250")
    _make(session, a, "AKS", date(2026, 11, 15), postage="100", postage_payer=PostagePayer.RECIPIENT)
    _make(session, a, "BEX", date(2026, 10, 31))
    _make(session, a, "BEX", date(2026, 12, 1))
    _make(session, b, "BEX", date(2026, 11, 15))
    report = monthly_report(session, a.id, 2026, 11)
    assert report.period == "novembar 2026." and report.company_name == "Firma A"
    assert [(name, f.count) for name, f in report.couriers] == [("AKS", 1), ("BEX", 2)]
    t = report.total
    assert (t.count, t.delivered, t.returned, t.postage_sender, t.cod_unpaid, t.return_cost) == (
        3, 1, 1, Decimal("600.00"), Decimal("1000.00"), Decimal("250.00"))
    assert monthly_report(session, None, 2026, 11).total.count == 4
    assert monthly_report(session, None, 2026, 12).total.count == 1
    with pytest.raises(ValidationError):
        monthly_report(session, 999, 2026, 11)

    tables, real = [], platypus.Table
    monkeypatch.setattr(platypus, "Table", lambda data, **kw: tables.append(data) or real(data, **kw))
    assert export_monthly_pdf(report, tmp_path / "m.pdf").read_bytes().startswith(b"%PDF")
    assert tables[0][-1][1:] == ["3", "1", "1", "1", "600,00", "0,00", "600,00", "1.000,00", "0,00", "1.000,00",
                                 "250,00"]


# --- druga rezervna kopija ----------------------------------------------------------------
def _save(db, *args):
    with db.session() as s:
        save_auto_settings(s, AutoSettings(*args))


def test_second_backup_is_optional(db, tmp_path):
    with db.session() as s:
        cfg = auto_settings(s, db.path)
    assert cfg.second_enabled is False and cfg.second_folder is None
    first, second = tmp_path / "prva", tmp_path / "usb"
    second.mkdir()
    _save(db, True, first, 2, False, second)  # isključena: folder ostaje zapamćen, kopija se ne pravi
    auto_backup(db)
    assert list(second.iterdir()) == []
    for i in range(3):
        (second / f"dnevnik_auto_2020010{i}_000000.sqlite3").write_bytes(b"x")
    (second / "slika.jpg").write_bytes(b"x")
    _save(db, True, first, 2, True, second)
    path = auto_backup(db)
    copies = sorted(second.glob("dnevnik_auto_*"))
    assert path.parent == first and len(copies) == 2 and integrity_ok(copies[-1])  # čuvaju se poslednje 2
    assert (second / "slika.jpg").exists()
    with db.session() as s:
        assert {r.kind for r in list_records(s)[:2]} == {KIND_AUTO, KIND_SECOND}
    _save(db, False, first, 2, True, second)  # bez automatske kopije nema ni druge
    assert auto_backup(db) is None


def test_second_backup_errors(db, tmp_path):
    first, second = tmp_path / "prva", tmp_path / "nema-usb"
    for folder in (None, first, Path(f"{first}/../prva")):
        with pytest.raises(BackupError):
            _save(db, True, first, 2, True, folder)
    _save(db, True, first, 2, True, second)  # USB trenutno nije priključen: podešavanje je ispravno
    with pytest.raises(SecondBackupError, match="USB"):
        auto_backup(db)
    assert len(list(first.glob("dnevnik_auto_*"))) == 1 and not second.exists()  # prva je napravljena
    # Prva ne uspe: druga se ipak pravi, a greška nije „samo druga“.
    (tmp_path / "fajl").write_text("x")
    second.mkdir()
    _save(db, True, tmp_path / "fajl" / "x", 2, True, second)
    with pytest.raises(BackupError) as err:
        auto_backup(db)
    assert not isinstance(err.value, SecondBackupError) and "Druga kopija je napravljena" in str(err.value)
    assert len(list(second.glob("dnevnik_auto_*"))) == 1


# --- prozori ----------------------------------------------------------------------------
@pytest.fixture
def frame(db, session, two_companies):
    import wx

    from dnevnik.ui.main_window import MainFrame

    app = wx.App(False)  # noqa: F841 - mora da postoji dok test traje
    window = MainFrame(db)
    window.Show()
    yield window
    window.Destroy()


def test_dialogs(frame, db, session, two_companies, tmp_path, monkeypatch):
    from dnevnik.ui import dialogs, settings
    from dnevnik.ui import main_window as mw
    from dnevnik.ui.backup import BackupDialog
    from dnevnik.ui.monthly import MonthlyReportDialog

    a, _b = two_companies
    s1 = _make(session, a, "BEX", date(2026, 11, 3), RETURNED, "200")
    order = list(DeliveryStatus)
    errors = []
    monkeypatch.setattr(dialogs, "show_errors", lambda _p, e: errors.append(e))

    # Izmena pošiljke: polje se vidi samo za „Vraćena“; skriveno polje ne briše ranije upisan trošak.
    dlg = dialogs.ShipmentDialog(frame, db, a.id, s1.id, sh.shipment_to_input(session, s1.id))
    assert dlg.return_cost.IsShown() and dlg.return_cost.GetValue() == "200,00" and not dlg.is_dirty()
    dlg.return_cost.SetValue("neispravno")
    dlg.delivery.SetSelection(order.index(DELIVERED))
    dlg._update_return_cost()
    assert not dlg.return_cost.IsShown() and dlg.save()
    session.expire_all()
    assert s1.return_cost == Decimal("200.00") and s1.delivery_status == DELIVERED.value
    dlg.Destroy()

    # Promena statusa: trošak uz „Vraćena“.
    dlg = dialogs.StatusDialog(frame, 1)
    assert not dlg.return_cost.IsEnabled()
    dlg.delivery.SetSelection(order.index(RETURNED) + 1)
    dlg._update_return_cost()
    dlg.return_cost.SetValue("x")
    dlg._on_ok(None)
    assert dlg.return_cost.IsEnabled() and len(errors) == 1
    dlg.return_cost.SetValue("310")
    frame.change_status([s1.id], None, dlg.chosen_delivery(), dlg.chosen_return_cost())
    session.expire_all()
    assert s1.return_cost == Decimal("310.00") and s1.delivery_status == RETURNED.value
    dlg.Destroy()

    # Mesečni izveštaj: ponuđen je prethodni mesec.
    dlg = MonthlyReportDialog(frame, db, a.id, today=date(2026, 12, 19))
    assert dlg.chosen() == (a.id, 2026, 11) and dlg.pdf_btn.IsEnabled()
    assert dlg.default_pdf_name() == "mesecni_izvestaj_2026_11_Firma_A.pdf"
    monkeypatch.setattr(dlg, "ask_path", lambda name: tmp_path / name)
    monkeypatch.setattr(dialogs, "offer_open", lambda *args: None)
    assert dlg.on_pdf() and (tmp_path / "mesecni_izvestaj_2026_11_Firma_A.pdf").is_file()
    dlg.month.SetSelection(0)
    dlg._update()
    assert not dlg.pdf_btn.IsEnabled()
    dlg.Destroy()
    dlg = MonthlyReportDialog(frame, db, None, today=date(2027, 1, 5))
    assert dlg.chosen() == (None, 2026, 12)
    dlg.Destroy()

    # Podešavanja: druga kopija je isključena, uključuje se samo sa postojećim folderom.
    errors.clear()
    usb = tmp_path / "usb"
    dlg = settings.SettingsDialog(frame, db)
    assert not dlg.second_enabled.GetValue() and not dlg.second_folder.text.IsEnabled()
    dlg.second_enabled.SetValue(True)
    dlg._update_second()
    assert dlg.second_folder.text.IsEnabled() and dlg.is_dirty()
    assert not dlg.save()  # folder nije izabran
    dlg.second_folder.SetPath(str(usb))
    assert not dlg.save() and len(errors) == 2  # folder ne postoji
    usb.mkdir()
    assert dlg.save() and not dlg.is_dirty()
    usb.rmdir()  # USB izvađen: ostala podešavanja i dalje mogu da se čuvaju
    dlg.late_days.SetValue(8)
    assert dlg.save()
    dlg.reset_defaults()
    assert not dlg.second_enabled.GetValue() and dlg.second_folder.GetPath() == ""
    dlg.Destroy()

    # Prozor „Rezervne kopije“ ne menja drugu kopiju.
    import wx

    monkeypatch.setattr(wx, "MessageBox", lambda *args, **kw: wx.OK)
    dlg = BackupDialog(frame, db, lambda _db: None)
    dlg.keep.SetValue(3)
    assert dlg.save_settings()
    dlg.Destroy()
    with db.session() as s:
        cfg = auto_settings(s, db.path)
    assert (cfg.keep, cfg.second_enabled, cfg.second_folder) == (3, True, usb)

    # Zatvaranje bez USB-a: pita, a glavna kopija je napravljena.
    asked = []
    monkeypatch.setattr(mw, "confirm", lambda _p, text, *args: asked.append(text) or False)
    assert frame.close_with_backup() is False and "Glavna rezervna kopija je napravljena" in asked[0]
    usb.mkdir()
    assert frame.close_with_backup() is True and len(list(usb.iterdir())) == 1


# --- 1.2.4: raniji povrati primaoca, vraćene bez troška -------------------------------------
def test_returned_without_cost_view(session, two_companies, frame):
    a, _b = two_companies
    day = date(2026, 11, 3)
    missing = _make(session, a, "BEX", day, RETURNED)
    _make(session, a, "BEX", day, RETURNED, "0")  # povrat je bio besplatan: upisano
    _make(session, a, "BEX", day, RETURNED, "100")
    _make(session, a, "BEX", day, DELIVERED)
    flt = sh.ShipmentFilter(**dict(sh.PRESET_VIEWS)["Vraćene bez troška"])
    assert [r.id for r in sh.list_rows(session, flt)] == [missing.id] and sh.totals(session, flt).count == 1
    frame.apply_view([n for n, _f in sh.PRESET_VIEWS].index("Vraćene bez troška"))
    assert [r.id for r in frame.all_rows] == [missing.id]
    assert frame.view_choice.GetStringSelection() == "Vraćene bez troška"
    sh.set_return_cost(session, [missing.id], "50")
    assert sh.list_rows(session, flt) == []


def test_returned_before_note(session, db, two_companies, frame):
    from dnevnik.services.recipients import find_recipient, returned_counts
    from dnevnik.ui.dialogs import ShipmentDialog

    a, b = two_companies
    day = date(2026, 11, 3)
    first = _make(session, a, "BEX", day, RETURNED, recipient_phone="064/123-456")
    rid = first.recipient_id
    _make(session, b, "BEX", day, RETURNED, recipient_id=rid)  # druga firma, isti primalac
    _make(session, a, "BEX", day, DELIVERED, recipient_id=rid)
    deleted = _make(session, a, "BEX", day, RETURNED, recipient_id=rid)
    sh.delete_shipments(session, [deleted.id])
    good = _make(session, a, "BEX", day, DELIVERED, recipient_phone="011 222")
    assert returned_counts(session, rid) == (2, 3) and returned_counts(session, rid, first.id) == (1, 2)
    assert good.recipient_id != rid and returned_counts(session, good.recipient_id) == (0, 1)
    assert find_recipient(session, None, "đorđe", "064 123456").id == rid
    assert find_recipient(session, None, "Đorđe", "") is None and find_recipient(session, rid, "Ana", "") is None

    dlg = ShipmentDialog(frame, db, a.id)
    assert not dlg.returns_info.IsShown()
    dlg.pick_recipient(rid)
    assert dlg.returns_info.IsShown() and dlg.returns_info.GetLabel() == "Ranije vraćeno: 2 od 3 pošiljaka"
    dlg.pick_recipient(good.recipient_id)
    assert not dlg.returns_info.IsShown()
    dlg.Destroy()
    dlg = ShipmentDialog(frame, db, a.id)  # otkucano bez izbora iz predloga
    dlg.recipient.ChangeValue("Đorđe")
    dlg.phone.ChangeValue("064123456")
    dlg._update_returns_info()
    assert dlg.returns_info.IsShown()
    dlg.Destroy()
    dlg = ShipmentDialog(frame, db, a.id, first.id, sh.shipment_to_input(session, first.id))
    assert dlg.returns_info.GetLabel() == "Ranije vraćeno: 1 od 2 pošiljaka"  # bez pošiljke koja se menja
    assert not dlg.is_dirty() and dlg.save()
    dlg.Destroy()
