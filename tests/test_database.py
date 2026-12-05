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
        assert version == "0006"
    finally:
        db.close()


def test_initial_couriers_from_specification(session):
    names = [c.name for c in list_couriers(session)]
    assert names == ["City Express", "BEX", "Post Express", "D Express", "AKS", "Ostalo"]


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
            assert len(list_couriers(s)) == 6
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
