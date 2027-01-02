"""1.2.18: ispravke iz drugog pregleda celog programa."""

import sqlite3
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import event, insert, select

from dnevnik.db.models import Shipment
from dnevnik.money import MoneyError, format_amount, parse_amount
from dnevnik.services import ValidationError, backup, claim, status_check
from dnevnik.services import shipments as sh
from dnevnik.services.couriers import list_couriers

TODAY = date.today()


def _input(session, company, **kw):
    data = dict(company_id=company.id, courier_id=list_couriers(session)[0].id, sent_date=TODAY, recipient_name="Petar",
                postage="500")
    return sh.ShipmentInput(**{**data, **kw})


def test_locked_old_copy_does_not_stop_closing(db, tmp_path, monkeypatch):
    """Zaključana stara kopija se preskače, ostale se brišu, a druga kopija se ipak pravi."""
    first, second = tmp_path / "prva", tmp_path / "druga"
    first.mkdir()
    second.mkdir()
    old = [first / f"dnevnik_auto_2020{m:02d}01_120000.sqlite3" for m in (1, 2, 3)]
    for path in old:
        path.write_bytes(b"x")
    with db.session() as s:
        backup.save_auto_settings(s, backup.AutoSettings(True, first, 1, True, second))
    real = Path.unlink

    def unlink(self, missing_ok=False):
        if self == old[1]:
            raise PermissionError(13, "zaključano")
        real(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)
    assert backup.auto_backup(db).is_file()
    assert [p.exists() for p in old] == [False, True, False]
    assert len(list(second.glob("dnevnik_auto_*.sqlite3"))) == 1


def test_ship_date_not_in_future(session, two_companies):
    company = two_companies[0]
    tomorrow = TODAY + timedelta(days=1)
    with pytest.raises(ValidationError, match="Datum slanja"):
        sh.create_shipment(session, _input(session, company, sent_date=tomorrow))
    s = sh.create_shipment(session, _input(session, company))
    s.sent_date = tomorrow  # uneta pre 1.2.18: ostali podaci se i dalje menjaju
    session.commit()
    data = sh.shipment_to_input(session, s.id)
    data.note = "izmena"
    assert sh.update_shipment(session, s.id, data).note == "izmena"
    data.sent_date = tomorrow + timedelta(days=1)
    with pytest.raises(ValidationError, match="Datum slanja"):
        sh.update_shipment(session, s.id, data)


def test_more_shipments_than_sqlite_variables(db, two_companies):
    company = two_companies[0]

    def limit(connection, _record):
        connection.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 50)

    event.listen(db.engine, "connect", limit)
    db.engine.dispose()
    with db.session() as s:
        courier = list_couriers(s)[0].id
        for i in range(60):
            s.execute(insert(Shipment).values(
                company_id=company.id, courier_id=courier, created_at=datetime.now(), recipient_name=f"P{i}",
                postage_payer="kurir", cod_amount=Decimal("0"), picked_up=False, delivery_status="u_transportu",
                is_deleted=False))
        s.commit()
        ids = list(s.scalars(select(Shipment.id).order_by(Shipment.id.desc())))
        assert [i.id for i in status_check.check_items(s, ids)] == ids
        saved = claim.create_claim(s, ids, claim.claim_detail(s, ids))
        assert len(claim.already_claimed(s, ids)) == len(claim.courier_paid(s, ids)) == 60
        claim.delete_claim(s, saved.id)
        assert sh.delete_shipments(s, ids) == 60


def test_amount_limit_is_for_input_only():
    assert parse_amount("999.999.999,99") == Decimal("999999999.99")
    for text in ("1000000000", "9" * 40, "-1000000000"):
        with pytest.raises(MoneyError):
            parse_amount(text)
    assert format_amount(Decimal("1234567890.50")) == "1.234.567.890,50"  # zbir
