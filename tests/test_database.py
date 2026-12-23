import sqlite3
from decimal import Decimal

from sqlalchemy import text

from dnevnik.db.session import open_database
from dnevnik.services.companies import CompanyInput, create_company, list_companies
from dnevnik.services.couriers import list_couriers
from dnevnik.services.shipments import ShipmentInput, create_shipment


def test_database_is_created_on_first_start(tmp_path):
    path = tmp_path / "novi_folder" / "dnevnik.sqlite3"
    assert not path.exists()
    db = open_database(path)
    try:
        assert path.is_file()
        with db.engine.connect() as con:
            tables = {r[0] for r in con.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))}
            version = con.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert {"company", "courier", "shipment", "alembic_version"} <= tables
        assert version == "0013"
    finally:
        db.close()


def test_initial_couriers_from_specification(session):
    names = [c.name for c in list_couriers(session)]
    assert names == ["City Express", "BEX", "Post Express", "D Express", "AKS", "X Express", "GLS", "M-ONE",
                     "DHL Express", "Speedy Express", "Pakster", "Ostalo"]
    x = next(c for c in list_couriers(session) if c.name == "X Express")
    assert x.tracking_url.startswith("https://www.x-express.rs/") and x.example == "26-0001234567"


def test_data_survives_reopen(tmp_path, today):
    path = tmp_path / "dnevnik.sqlite3"
    db = open_database(path)
    with db.session() as s:
        company = create_company(s, CompanyInput(name="Trajna firma"))
        courier = list_couriers(s)[0]
        create_shipment(
            s,
            ShipmentInput(
                company_id=company.id, courier_id=courier.id, sent_date=today,
                recipient_name="Petar", postage="350,00",
            ),
        )
    db.close()

    db2 = open_database(path)  # ponovno pokretanje: migracije se ne ponavljaju, podaci ostaju
    try:
        with db2.session() as s:
            assert [c.name for c in list_companies(s)] == ["Trajna firma"]
            assert len(list_couriers(s)) == 12
    finally:
        db2.close()


def test_money_stored_as_integer_para(db, session, two_companies, city_express, today):
    a, _ = two_companies
    create_shipment(
        session,
        ShipmentInput(
            company_id=a.id, courier_id=city_express.id, sent_date=today,
            recipient_name="Ana", postage="1.250,50", cod_amount="9999,99",
        ),
    )
    con = sqlite3.connect(db.path)
    try:
        row = con.execute("SELECT postage, cod_amount, typeof(postage) FROM shipment").fetchone()
    finally:
        con.close()
    assert row == (125050, 999999, "integer")


def test_foreign_keys_enforced(db):
    import pytest
    from sqlalchemy.exc import IntegrityError

    with db.engine.begin() as con:
        with pytest.raises(IntegrityError):
            con.execute(
                text(
                    "INSERT INTO shipment (company_id, courier_id, created_at, sent_date, recipient_name,"
                    " postage_payer, cod_amount, picked_up, delivery_status, is_deleted)"
                    " VALUES (999, 1, '2026-12-05', '2026-12-05', 'X', 'posiljalac', 0, 0, 'u_transportu', 0)"
                )
            )


def test_decimal_read_back(session, two_companies, city_express, today):
    a, _ = two_companies
    s = create_shipment(
        session,
        ShipmentInput(company_id=a.id, courier_id=city_express.id, sent_date=today,
                      recipient_name="Ana", postage="0,10"),
    )
    session.expire_all()
    assert isinstance(s.postage, Decimal) and s.postage == Decimal("0.10")


def test_upgrade_from_0001_keeps_data_and_adds_prefixes(tmp_path):
    """Baza napravljena verzijom 0.0.1 (šema 0001) prelazi na novu šemu bez gubitka podataka."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    from dnevnik.db.session import migrations_dir

    path = tmp_path / "stara.sqlite3"
    engine = create_engine(f"sqlite:///{path}")
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    with engine.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0001")
        con.execute(text("INSERT INTO company (name, is_archived, created_at) VALUES ('Stara firma', 0, '2026-12-01')"))
        con.execute(text(
            "INSERT INTO shipment (company_id, courier_id, created_at, sent_date, recipient_name, postage_payer,"
            " postage, cod_amount, tracking_number, picked_up, delivery_status, is_deleted)"
            " VALUES (1, 1, '2026-12-01', '2026-12-01', 'Stari primalac', 'posiljalac', 35000, 0,"
            " '688 001/1', 0, 'u_transportu', 0)"
        ))
    engine.dispose()

    db = open_database(path)
    try:
        with db.session() as s:
            city = next(c for c in list_couriers(s) if c.name == "City Express")
            assert city.prefixes == ["688001", "688002", "688005"]
            assert [c.name for c in list_companies(s)] == ["Stara firma"]
            assert s.execute(text("SELECT recipient_name FROM shipment")).scalar() == "Stari primalac"
    finally:
        db.close()


def test_upgrade_0008_keeps_data_and_allows_empty_sent_date(tmp_path):
    """Postojeća baza (0007) sa pošiljkama, istorijom i fakturom: datum slanja postaje neobavezan, podaci ostaju.

    Nadogradnja pravi tabelu pošiljaka iznova, a program radi sa uključenim stranim ključevima — zato se proverava
    baza u kojoj druge tabele (istorija, stavke fakture) pokazuju na pošiljke."""
    from datetime import date

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    from dnevnik.db.models import Shipment
    from dnevnik.db.session import migrations_dir
    from dnevnik.services.finance import DocumentInput, create_invoice
    from dnevnik.services.shipments import set_picked_up, status_history

    path = tmp_path / "dnevnik.sqlite3"
    db = open_database(path)
    with db.session() as s:
        company = create_company(s, CompanyInput(name="Firma"))
        courier = list_couriers(s)[1]
        sh = create_shipment(s, ShipmentInput(company.id, courier.id, date(2026, 11, 2), "Ana", postage="300"))
        set_picked_up(s, [sh.id], True)
        sh.sent_date = date(2026, 11, 2)
        s.commit()
        create_invoice(s, DocumentInput(company.id, courier.id, "F1", date(2026, 11, 30), "", [(sh.id, "300")]))
        sid = sh.id
    db.close()
    engine = create_engine(f"sqlite:///{path}")  # vraćanje na 0007 (datum slanja ponovo obavezan)
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.downgrade(cfg, "0007")
    engine.dispose()
    con = sqlite3.connect(path)
    assert "sent_date DATE NOT NULL" in con.execute("SELECT sql FROM sqlite_master WHERE name='shipment'").fetchone()[0]
    con.close()

    db = open_database(path)  # program otvara staru bazu i nadograđuje je
    try:
        with db.session() as s:
            old = s.get(Shipment, sid)
            assert old.sent_date == date(2026, 11, 2) and old.invoice_status is not None
            assert len(status_history(s, sid)) == 2  # preuzimanje i fakturisanje
            new = create_shipment(s, ShipmentInput(old.company_id, old.courier_id, None, "Bojan", postage="200"))
            assert new.sent_date is None
        with db.engine.connect() as con2:
            assert con2.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0013"
            assert con2.execute(text("PRAGMA foreign_key_check")).fetchall() == []
            indexes = {r[1] for r in con2.execute(text("PRAGMA index_list('shipment')"))}
            assert {"ix_shipment_sent", "ix_shipment_company_sent", "ix_shipment_tracking"} <= indexes
    finally:
        db.close()


def test_foreign_keys_on_after_upgrade(db):
    with db.engine.connect() as con:
        assert con.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1


def test_head_revision_matches_alembic():
    """HEAD_REVISION u kodu mora biti poslednja migracija (inače bi se nova migracija preskočila)."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    from dnevnik.db.session import HEAD_REVISION, migrations_dir

    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    assert ScriptDirectory.from_config(cfg).get_heads() == [HEAD_REVISION]


def test_database_at_head_opens_without_alembic(tmp_path):
    """Baza na poslednjoj verziji se otvara bez učitavanja Alembic-a (brže pokretanje, FAZA 5)."""
    import os  # ceo env: na Windows-u Python bez SYSTEMROOT ne radi
    import subprocess
    import sys
    from pathlib import Path

    path = tmp_path / "dnevnik.sqlite3"
    open_database(path).close()
    src = Path(__file__).resolve().parent.parent / "src"
    code = ("import sys; from pathlib import Path; from dnevnik.db.session import open_database; "
            f"open_database(Path({str(path)!r})).close(); print('alembic' in sys.modules)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(src)})
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "False"


def test_new_couriers_not_duplicated(tmp_path):
    """0010: kurir koga je korisnik već sam dodao (npr. „Xexpress“) ne dobija duplikat; njegova podešavanja ostaju."""
    import sqlite3

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    from dnevnik.db.session import migrations_dir

    path = tmp_path / "stara.sqlite3"
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as connection:  # baza kakva je bila u 1.1.7 (šema 0009)
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0009")
    engine.dispose()
    con = sqlite3.connect(path)
    con.execute("INSERT INTO courier (name, is_active, digits_only, tracking_url) VALUES ('Xexpress', 1, 0, 'moja')")
    con.execute("INSERT INTO courier (name, is_active, digits_only) VALUES ('gls srbija', 1, 0)")
    con.commit()
    con.close()
    db = open_database(path)
    try:
        with db.session() as s:
            names = [c.name for c in list_couriers(s)]
            assert names.count("Xexpress") == 1 and "X Express" not in names
            assert "GLS" not in names and "gls srbija" in names  # „GLS Srbija“ je isti kurir
            assert "M-ONE" in names and "DHL Express" in names and names[-1] == "Ostalo"
            assert next(c for c in list_couriers(s) if c.name == "Xexpress").tracking_url == "moja"
    finally:
        db.close()


def test_speedy_and_pakster_added(tmp_path):
    """0011: baza iz 1.1.8 dobija Pakster; „Speedy“ koji je korisnik sam dodao ostaje jedini i neizmenjen."""
    import sqlite3

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    from dnevnik.db.session import migrations_dir

    path = tmp_path / "stara.sqlite3"
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0010")
    engine.dispose()
    con = sqlite3.connect(path)
    con.execute("INSERT INTO courier (name, is_active, digits_only, tracking_url) VALUES ('Speedy', 1, 0, 'moja')")
    con.commit()
    con.close()
    db = open_database(path)
    try:
        with db.session() as s:
            by_name = {c.name: c for c in list_couriers(s)}
            assert "Speedy Express" not in by_name and by_name["Speedy"].tracking_url == "moja"
            assert by_name["Pakster"].tracking_url == "https://app.pakster.rs/pracenje"
            assert list(by_name)[-1] == "Ostalo"
    finally:
        db.close()
