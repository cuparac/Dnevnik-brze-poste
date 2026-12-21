"""1.2.6: čuvanje kopija, kopija pre nadogradnje, nepotpune kopije, formule u Excel-u, ažuriranje bez otiska."""

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from dnevnik.db import session as db_session
from dnevnik.db.session import HEAD_REVISION, open_database
from dnevnik.services import backup as b
from dnevnik.services import updates as u
from dnevnik.services.companies import CompanyInput, create_company, list_companies


def _make(folder, moments):
    for m in moments:
        (folder / f"{b.AUTO_PREFIX}{m:%Y%m%d_%H%M%S}.sqlite3").write_bytes(b"x")


def _days(folder):
    return [b._backup_day(p) for p in sorted(folder.glob(f"{b.AUTO_PREFIX}*.sqlite3"))]


def test_many_closings_in_one_day_keep_older_days_and_weeks(tmp_path):
    """Svaki dan po 10 zatvaranja, 60 dana, uz brisanje posle svakog — kao u stvarnom radu."""
    start = datetime(2026, 10, 1, 9)
    for d in range(60):
        for i in range(10):
            _make(tmp_path, [start + timedelta(days=d, minutes=i)])
            b.prune_auto_backups(tmp_path, 7)
    last = (start + timedelta(days=59)).date()
    days = _days(tmp_path)
    assert days.count(last) == 7
    assert {last - timedelta(days=n) for n in range(7)} <= set(days)
    assert min(days) <= last - timedelta(days=22)  # i kopija od pre više od tri nedelje
    assert len(days) <= 7 + b.KEEP_DAYS + b.KEEP_WEEKS


def test_long_pause_does_not_delete_everything(tmp_path):
    _make(tmp_path, [datetime(2026, 1, 5, 9), datetime(2026, 1, 6, 9)])
    assert b.prune_auto_backups(tmp_path, 1) == []  # dani se računaju od najnovije kopije
    other = tmp_path / "moj.sqlite3"
    other.write_bytes(b"x")
    _make(tmp_path, [datetime(2026, 6, 1, 9)])
    b.prune_auto_backups(tmp_path, 1)
    assert _days(tmp_path) == [date(2026, 6, 1)] and other.exists()


def test_interrupted_backup_leaves_no_file(db, tmp_path, monkeypatch):
    real = sqlite3.connect

    class Broken:
        def __init__(self, con):
            self.con = con

        def backup(self, target):
            target.execute("CREATE TABLE pola (x)")
            target.commit()
            raise sqlite3.OperationalError("database or disk is full")

        def close(self):
            self.con.close()

    monkeypatch.setattr(b.sqlite3, "connect",
                        lambda p, **k: Broken(real(p, **k)) if str(p) == str(db.path) else real(p, **k))
    with pytest.raises(sqlite3.OperationalError):
        b.create_backup(db.path, tmp_path, b.AUTO_PREFIX)
    assert not list(tmp_path.glob("dnevnik_*"))
    # Ostatak posle izvađenog USB-a se ne računa kao kopija i briše se kasnije
    part = tmp_path / f"{b.AUTO_PREFIX}20260101_000000.sqlite3.part"
    part.write_bytes(b"x")
    b.prune_auto_backups(tmp_path, 7)
    assert not part.exists()


@pytest.fixture
def old_db(tmp_path):
    """Baza sa jednom firmom, vraćena na šemu 0011."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    path = tmp_path / "stara" / "dnevnik.sqlite3"
    db = open_database(path)
    with db.session() as s:
        create_company(s, CompanyInput(name="Firma pre nadogradnje"))
    db.close()
    assert not (path.parent / "rezervne-kopije").exists()  # nova baza i obično otvaranje: bez kopije
    engine = create_engine(f"sqlite:///{path}")
    cfg = Config()
    cfg.set_main_option("script_location", str(db_session.migrations_dir()))
    with engine.begin() as con:
        cfg.attributes["connection"] = con
        command.downgrade(cfg, "0011")
    engine.dispose()
    return path


def _revision(path):
    con = sqlite3.connect(path)
    try:
        return con.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    finally:
        con.close()


def test_upgrade_makes_copy_first(old_db):
    db = open_database(old_db)
    with db.session() as s:
        rec = b.list_records(s)[0]
        assert rec.kind == b.KIND_BEFORE_UPGRADE and rec.ok
    db.close()
    assert _revision(old_db) == HEAD_REVISION and _revision(rec.path) == "0011"
    open_database(old_db).close()  # već nadograđena: nema nove kopije
    assert len(list(Path(rec.path).parent.iterdir())) == 1


def test_failed_upgrade_restores_database(old_db, monkeypatch):
    def broken(engine):
        with engine.connect() as con:
            con.exec_driver_sql("CREATE TABLE ostatak (x)")
            con.exec_driver_sql("DELETE FROM company")
            con.commit()
        raise RuntimeError("migracija nije uspela")

    with monkeypatch.context() as m:
        m.setattr(db_session, "upgrade_to_head", broken)
        with pytest.raises(RuntimeError):
            open_database(old_db)
    con = sqlite3.connect(old_db)
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name='ostatak'").fetchone()
    con.close()
    assert _revision(old_db) == "0011"
    db = open_database(old_db)  # sledeći pokušaj radi i podaci su tu
    with db.session() as s:
        assert [c.name for c in list_companies(s)] == ["Firma pre nadogradnje"]
    db.close()


def test_no_upgrade_without_copy(old_db, monkeypatch):
    def full(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(b, "create_backup", full)
    with pytest.raises(b.BackupError, match="nije nadograđena"):
        open_database(old_db)
    assert _revision(old_db) == "0011"


def test_text_with_equals_sign_is_not_a_formula(session, tmp_path):
    from dnevnik.services.exports import export_recipients_xlsx, no_formulas
    from dnevnik.services.recipients import RecipientInput, create_recipient

    evil = '=HYPERLINK("http://primer.rs","klik")'
    create_recipient(session, RecipientInput(name="Ana", note=evil))
    export_recipients_xlsx(session, tmp_path / "p.xlsx")
    cells = [c for row in load_workbook(tmp_path / "p.xlsx").active.iter_rows() for c in row if c.value == evil]
    assert len(cells) == 1 and cells[0].data_type == "s" and cells[0].quotePrefix
    wb = Workbook()
    wb.active.append([evil, "običan", 5])
    no_formulas(wb)
    wb.save(tmp_path / "w.xlsx")
    assert [c.data_type for c in load_workbook(tmp_path / "w.xlsx").active[1]] == ["s", "s", "n"]


def test_shipment_export_has_no_formulas(db, two_companies, city_express, tmp_path):
    from dnevnik.services import exports as x
    from dnevnik.services import shipments as sh

    with db.session() as s:
        sh.create_shipment(s, sh.ShipmentInput(company_id=two_companies[0].id, courier_id=city_express.id,
                                               sent_date=date(2026, 12, 5), recipient_name="=1+1", postage="1"))
        rows = sh.list_rows(s, sh.ShipmentFilter())
        totals = sh.totals(s, sh.ShipmentFilter())
    x.export_xlsx(rows, totals, x.ReportInfo("Naslov", "=2+2", "sve"), tmp_path / "s.xlsx")
    cells = [c for row in load_workbook(tmp_path / "s.xlsx").active.iter_rows() for c in row]
    assert "=1+1" in [c.value for c in cells] and not [c for c in cells if c.data_type == "f"]


def test_update_without_checksum_is_refused(tmp_path):
    asset = u.Asset("DnevnikBrzePoste-9.9.9-windows-x86.exe", u.DOWNLOAD_PREFIX + "v9.9.9/x.exe", 4, None)

    def opener(*a, **k):
        raise AssertionError("ne sme ni da počne preuzimanje")

    with pytest.raises(u.UpdateError, match="SHA-256"):
        u.download_asset(asset, tmp_path, opener=opener)
    assert not list(tmp_path.iterdir())
