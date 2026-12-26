"""FAZA 2d: vraćanje baze iz kopije, automatska kopija, evidencija kopija."""

import sqlite3
from datetime import date

import pytest

from dnevnik.db.models import Shipment
from dnevnik.db.session import open_database
from dnevnik.services.backup import (
    AUTO_PREFIX,
    KIND_AUTO,
    KIND_BEFORE_RESTORE,
    KIND_MANUAL,
    KIND_RESTORE,
    AutoSettings,
    BackupError,
    auto_backup,
    auto_settings,
    KIND_BEFORE_COMPACT,
    KIND_COMPACT,
    backup_with_record,
    check_backup_file,
    compact_database,
    list_records,
    prune_auto_backups,
    restore_backup,
    save_auto_settings,
)
from dnevnik.services.couriers import list_couriers
from dnevnik.services.shipments import ShipmentInput, create_shipment


def _ship(db, company_id, name):
    with db.session() as s:
        bex = next(c for c in list_couriers(s) if c.name == "BEX")
        return create_shipment(s, ShipmentInput(company_id, bex.id, date(2026, 12, 1), name, postage="100")).id


def _count(db):
    with db.session() as s:
        return s.query(Shipment).count()


def test_manual_backup_is_recorded(db, two_companies, tmp_path):
    target = tmp_path / "kopije"
    target.mkdir()
    path = backup_with_record(db, target)
    with pytest.raises(BackupError):
        backup_with_record(db, tmp_path / "nema")
    with db.session() as s:
        recs = list_records(s)
    assert [(r.kind, r.ok) for r in recs] == [(KIND_MANUAL, False), (KIND_MANUAL, True)]
    assert recs[1].path == str(path) and recs[1].size_bytes > 0
    assert "ne postoji" in recs[0].message


def test_restore_replaces_data_and_keeps_safety_copy(db, two_companies, tmp_path):
    a, _ = two_companies
    _ship(db, a.id, "Pre kopije")
    target = tmp_path / "kopije"
    target.mkdir()
    copy = backup_with_record(db, target)
    _ship(db, a.id, "Posle kopije")
    assert _count(db) == 2
    result = restore_backup(db, copy, tmp_path / "sigurnosne")
    new_db = result.db
    try:
        assert _count(new_db) == 1  # stanje iz kopije
        assert result.safety_copy.exists()
        con = sqlite3.connect(result.safety_copy)
        assert con.execute("SELECT count(*) FROM shipment").fetchone()[0] == 2  # ništa nije izgubljeno
        con.close()
        with new_db.session() as s:
            kinds = [r.kind for r in list_records(s)]
        assert kinds[:2] == [KIND_RESTORE, KIND_BEFORE_RESTORE]
    finally:
        new_db.close()


def test_restore_rejects_bad_files(db, tmp_path):
    bad = tmp_path / "tekst.sqlite3"
    bad.write_text("nije baza")
    other = tmp_path / "druga.sqlite3"
    con = sqlite3.connect(other)
    con.execute("CREATE TABLE x (a)")
    con.commit()
    con.close()
    for path, text in ((tmp_path / "nema.sqlite3", "ne postoji"), (bad, "SQLite"), (other, "nije baza programa")):
        with pytest.raises(BackupError) as err:
            restore_backup(db, path, tmp_path / "s")
        assert text in str(err.value)
    with pytest.raises(BackupError):
        restore_backup(db, db.path, tmp_path / "s")
    assert not (tmp_path / "s").exists() or not list((tmp_path / "s").glob("*.sqlite3"))


def test_restore_of_newer_version_is_refused(db, tmp_path):
    target = tmp_path / "k"
    target.mkdir()
    copy = backup_with_record(db, target)
    con = sqlite3.connect(copy)
    con.execute("UPDATE alembic_version SET version_num = '9999'")
    con.commit()
    con.close()
    with pytest.raises(BackupError) as err:
        check_backup_file(copy)
    assert "novijom verzijom" in str(err.value)


def test_restore_old_version_is_upgraded(db, tmp_path):
    """Kopija iz starije verzije programa (šema 0005) se posle vraćanja nadograđuje."""
    target = tmp_path / "k"
    target.mkdir()
    copy = backup_with_record(db, target)
    con = sqlite3.connect(copy)
    con.execute("DROP TABLE backup_record")
    con.execute("ALTER TABLE courier DROP COLUMN tracking_url")  # dodato u 0007
    con.execute("DROP TABLE price_item")  # dodato u 0009
    con.execute("DROP TABLE article")
    con.execute("ALTER TABLE shipment DROP COLUMN package_type")
    con.execute("ALTER TABLE shipment DROP COLUMN weight_g")
    con.execute("ALTER TABLE shipment DROP COLUMN package_weights")
    con.execute("ALTER TABLE shipment DROP COLUMN return_cost")  # dodato u 0012
    con.execute("ALTER TABLE shipment DROP COLUMN delivered_date")  # dodato u 0013
    con.execute("ALTER TABLE shipment DROP COLUMN article_codes")  # dodato u 0016
    con.execute("ALTER TABLE shipment DROP COLUMN package_count")  # dodato u 0015
    con.execute("ALTER TABLE shipment DROP COLUMN package_details")
    con.execute("DROP TABLE claim_item")  # dodato u 0014
    con.execute("DROP TABLE claim")
    con.execute("UPDATE alembic_version SET version_num = '0005'")
    con.commit()
    con.close()
    assert check_backup_file(copy) == "0005"
    new_db = restore_backup(db, copy, tmp_path / "s").db
    try:
        with new_db.session() as s:
            assert [r.kind for r in list_records(s)][0] == KIND_RESTORE
    finally:
        new_db.close()


def test_auto_backup_settings_and_pruning(db, tmp_path):
    with db.session() as s:
        cfg = auto_settings(s, db.path)
        assert cfg.enabled and cfg.keep == 7 and cfg.folder == db.path.parent / "rezervne-kopije"
        save_auto_settings(s, AutoSettings(True, tmp_path / "auto", 2))
        with pytest.raises(BackupError):
            save_auto_settings(s, AutoSettings(True, tmp_path / "auto", 0))
    made = []
    for i in range(3):
        (tmp_path / "auto").mkdir(exist_ok=True)
        old = tmp_path / "auto" / f"{AUTO_PREFIX}2020010{i}_000000.sqlite3"
        old.write_bytes(b"x")
        made.append(old)
    other = tmp_path / "auto" / "moj_fajl.sqlite3"
    other.write_bytes(b"x")
    path = auto_backup(db)
    assert path.exists() and path.name.startswith(AUTO_PREFIX)
    left = sorted(p.name for p in (tmp_path / "auto").glob(f"{AUTO_PREFIX}*"))
    assert left == sorted([path.name, made[2].name])  # čuvaju se poslednje 2
    assert other.exists()  # drugi fajlovi se ne diraju
    with db.session() as s:
        assert list_records(s)[0].kind == KIND_AUTO
        save_auto_settings(s, AutoSettings(False, tmp_path / "auto", 2))
    assert auto_backup(db) is None
    assert prune_auto_backups(tmp_path / "auto", 1) == [made[2]]


def test_restore_keeps_backup_history(db, two_companies, tmp_path):
    """Prijava vlasnika (15.2): vraćanje starije kopije ne sme da zameni evidenciju kopija njenom, kraćom."""
    a, _ = two_companies
    _ship(db, a.id, "Pre kopije")
    target = tmp_path / "kopije"
    target.mkdir()
    old_copy = backup_with_record(db, target)  # u samoj kopiji evidencija je još prazna
    backup_with_record(db, target)
    with db.session() as s:
        before = [(r.kind, r.path) for r in list_records(s)]
    assert len(before) == 2
    result = restore_backup(db, old_copy, tmp_path / "sigurnosne")
    try:
        with result.db.session() as s:
            after = [(r.kind, r.path) for r in list_records(s)]
        assert after[0] == (KIND_RESTORE, str(old_copy))
        assert after[1] == (KIND_BEFORE_RESTORE, str(result.safety_copy))
        assert after[2:] == before  # ranija evidencija ostaje, istim redom
    finally:
        result.db.close()


def test_restore_keeps_program_settings(db, two_companies, tmp_path):
    """Zahtev vlasnika: posle vraćanja baze podešavanja programa ostaju kakva su bila (vraćaju se samo podaci)."""
    from dnevnik.services.settings import get_setting, set_setting

    a, _ = two_companies
    with db.session() as s:
        set_setting(s, "izgled", "svetli")
        set_setting(s, "column_widths", "city:200")
    target = tmp_path / "kopije"
    target.mkdir()
    copy = backup_with_record(db, target)
    _ship(db, a.id, "Posle kopije")
    with db.session() as s:
        set_setting(s, "izgled", "tamni")  # promenjeno posle kopije
        set_setting(s, "prozor", "10,20,900,600,1")
        set_setting(s, "column_widths", "")
    result = restore_backup(db, copy, tmp_path / "sigurnosne")
    try:
        assert _count(result.db) == 0  # podaci iz kopije
        with result.db.session() as s:
            assert get_setting(s, "izgled") == "tamni"
            assert get_setting(s, "prozor") == "10,20,900,600,1"
            assert get_setting(s, "column_widths") == ""
    finally:
        result.db.close()


def test_compact_shrinks_file_keeps_data_and_makes_copy(db, two_companies, tmp_path):
    from sqlalchemy import text

    _ship(db, two_companies[0].id, "Ostaje")
    with db.session() as s:  # mnogo podataka, pa brisanje: fajl ostaje velik dok se ne sažme
        s.execute(text("CREATE TABLE privremena (x BLOB)"))
        s.execute(text("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i < 2000) "
                       "INSERT INTO privremena SELECT randomblob(2000) FROM n"))
        s.commit()
        s.execute(text("DROP TABLE privremena"))
        s.commit()
    result = compact_database(db, tmp_path / "kopije")
    assert result.size_after < result.size_before / 2
    assert result.safety_copy.parent == tmp_path / "kopije" and result.safety_copy.name.startswith(
        "dnevnik_pre_sazimanja_")
    assert _count(db) == 1  # baza radi i posle sažimanja (iste veze se ponovo otvaraju)
    with db.session() as s:
        kinds = [(r.kind, r.ok) for r in list_records(s)]
    assert kinds[:2] == [(KIND_COMPACT, True), (KIND_BEFORE_COMPACT, True)]


def test_compact_refuses_damaged_database(db, tmp_path, monkeypatch):
    import dnevnik.services.backup as backup

    monkeypatch.setattr(backup, "integrity_ok", lambda path: False)
    with pytest.raises(BackupError, match="nije menjana"):
        compact_database(db, tmp_path / "kopije")
    assert not (tmp_path / "kopije").exists()  # bez kopije i bez izmena
    with db.session() as s:
        rec = list_records(s)[0]
    assert rec.kind == KIND_COMPACT and not rec.ok


def test_close_runs_optimize(tmp_path):
    """Pri zatvaranju baze izvršava se PRAGMA optimize (statistika za brže pretrage)."""
    from sqlalchemy import event

    database = open_database(tmp_path / "b.sqlite3")
    seen = []
    event.listen(database.engine, "before_cursor_execute",
                 lambda conn, cursor, statement, *a: seen.append(statement))
    database.close()
    assert "PRAGMA optimize" in seen
