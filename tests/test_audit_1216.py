"""1.2.16: ispravke iz pregleda celog programa (januar 2027)."""

import sqlite3
from datetime import date, datetime, timedelta

import pytest
from openpyxl import Workbook

from dnevnik.db.models import DeliveryStatus, PostagePayer, Recipient, RecipientKind, Shipment
from dnevnik.db.session import NewerDatabaseError, open_database
from dnevnik.services import ValidationError, article_stats, backup, claim, finance, handover, importer, places, pricing
from dnevnik.services import articles as art
from dnevnik.services import recipients as rec
from dnevnik.services import shipments as sh
from dnevnik.services.couriers import list_couriers

TODAY = date.today()


def _courier(session, name="BEX"):
    return next(c.id for c in list_couriers(session) if c.name == name)


def _add(session, company, **kw):
    data = dict(company_id=company.id, courier_id=_courier(session), sent_date=TODAY - timedelta(days=9),
                recipient_name="Petar", postage="500", cod_amount="1000")
    return sh.create_shipment(session, sh.ShipmentInput(**{**data, **kw}))


def _xlsx(path, *rows):
    wb = Workbook()
    for row in rows:
        wb.active.append(row)
    wb.save(path)
    return path


# --- rezervne kopije -----------------------------------------------------------------------
@pytest.mark.parametrize("name", ["kopije #1", "50% a%20b"])
def test_backup_folder_with_special_characters(tmp_path, name):
    folder = tmp_path / name
    folder.mkdir()
    db = open_database(folder / "baza.sqlite3")
    try:
        copy = backup.create_backup(db.path, folder)
        assert backup.integrity_ok(copy) and backup.check_backup_file(copy)
        damaged = folder / "ostecena.sqlite3"
        raw = bytearray(copy.read_bytes())
        raw[8192:40960] = b"x" * (40960 - 8192)
        damaged.write_bytes(raw)
        assert not backup.integrity_ok(damaged)
        with db.session() as s:
            s.add(Recipient(name="Posle kopije", kind=RecipientKind.PERSON.value))
            s.commit()
        db = backup.restore_backup(db, copy, folder).db
        with db.session() as s:
            assert s.query(Recipient).count() == 0 and len(list_couriers(s)) > 5
    finally:
        db.close()
    assert sorted(p.name for p in tmp_path.iterdir()) == [name]  # ranije: prazan fajl „kopije “ pored foldera


def test_files_are_opened_by_plain_path(tmp_path, monkeypatch):
    """Mrežni folder (\\\\NAS\\kopije) SQLite odbija kao `file://NAS/...`; obična putanja radi."""
    open_database(tmp_path / "baza.sqlite3").close()
    opened, connect = [], sqlite3.connect
    monkeypatch.setattr(backup.sqlite3, "connect", lambda p, **kw: opened.append((p, kw)) or connect(p, **kw))
    backup.integrity_ok(tmp_path / "baza.sqlite3")
    assert opened == [(str(tmp_path / "baza.sqlite3"), {})]
    with pytest.raises(backup.BackupError):
        backup.integrity_ok(tmp_path / "nema.sqlite3")
    assert not (tmp_path / "nema.sqlite3").exists()
    con = backup._open_readonly(tmp_path / "baza.sqlite3")
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM courier")
    con.close()


def test_database_from_newer_version(tmp_path):
    path = tmp_path / "baza.sqlite3"
    open_database(path).close()
    con = sqlite3.connect(path)
    con.execute("UPDATE alembic_version SET version_num = '9999'")
    con.commit()
    con.close()
    before = path.read_bytes()
    with pytest.raises(NewerDatabaseError, match="novija verzija"):
        open_database(path)
    assert path.read_bytes() == before and [p.name for p in tmp_path.iterdir()] == ["baza.sqlite3"]


# --- firma i kurir pošiljke na dokumentu -----------------------------------------------------
@pytest.mark.parametrize("kind", ["faktura", "isplata", "reklamacija"])
def test_shipment_on_document_keeps_company_and_courier(session, two_companies, kind):
    a, b = two_companies
    s = _add(session, a, postage_payer=PostagePayer.COURIER if kind == "reklamacija" else PostagePayer.SENDER)
    if kind == "reklamacija":
        doc = claim.create_claim(session, [s.id], claim.claim_detail(session, [s.id]))
    else:
        create, amount = ((finance.create_invoice, "500") if kind == "faktura" else (finance.create_payout, "1000"))
        doc = create(session, finance.DocumentInput(a.id, s.courier_id, "1", TODAY, "", [(s.id, amount)]))
    for change in ({"company_id": b.id}, {"courier_id": _courier(session, "AKS")}):
        data = sh.shipment_to_input(session, s.id)
        for key, value in change.items():
            setattr(data, key, value)
        with pytest.raises(ValidationError, match="ne mogu promeniti"):
            sh.update_shipment(session, s.id, data)
        session.rollback()
    data = sh.shipment_to_input(session, s.id)
    data.note = "druga izmena"
    assert sh.update_shipment(session, s.id, data).note == "druga izmena"
    # Pošiljka prebačena starijom verzijom može da se vrati u firmu dokumenta.
    s.company_id = b.id
    session.commit()
    data = sh.shipment_to_input(session, s.id)
    data.company_id = a.id
    assert sh.update_shipment(session, s.id, data).company_id == doc.company_id


def test_company_can_change_without_documents(session, two_companies):
    a, b = two_companies
    s = _add(session, a)
    data = sh.shipment_to_input(session, s.id)
    data.company_id = b.id
    assert sh.update_shipment(session, s.id, data).company_id == b.id


# --- uvoz --------------------------------------------------------------------------------------
def test_price_list_number_with_three_decimals(tmp_path, session, city_express):
    path = _xlsx(tmp_path / "c.xlsx", ["Kurir", "Vrsta", "Naziv", "Težina do (kg)", "Cena (RSD)"],
                 ["City Express", "Paket", None, 1.125, 412.125], ["City Express", "Paket", None, 2, 412.5],
                 ["City Express", "Paket", None, 5, "1.250"])
    preview = pricing.preview_price_list(session, path)
    assert not preview.errors
    assert [(i.max_weight_g, str(i.price)) for i in preview.items[city_express.id]] == [
        (1125, "412.13"), (2000, "412.50"), (5000, "1250.00")]


def test_import_new_recipient_does_not_get_old_pib(tmp_path, session, two_companies):
    a, _ = two_companies
    s = _add(session, a, recipient_name="Firma Y", recipient_kind=RecipientKind.COMPANY, recipient_pib="100000024",
             tracking_number="12345678", courier_id=_courier(session, "Ostalo"))
    for name, pib in (("firma y", "100000024"), ("Firma Z", None)):
        path = _xlsx(tmp_path / "p.xlsx", ["Kurir", "Primalac", "Broj pošiljke"], ["Ostalo", name, "12345678"])
        importer.run_import(session, importer.preview_import(session, path, a.id, update_existing=True))
        session.refresh(s)
        assert (s.recipient_name, s.recipient.pib) == (name, pib)


def test_repeated_import_of_picked_up_without_date(tmp_path, session, two_companies):
    a, _ = two_companies
    path = _xlsx(tmp_path / "u.xlsx", ["Kurir", "Primalac", "Poštarina", "Preuzeto"], ["BEX", "Gile", 300, "Da"])
    importer.run_import(session, importer.preview_import(session, path, a.id))
    s = session.query(Shipment).one()
    assert s.sent_date == TODAY
    row = importer.preview_import(session, path, a.id).rows[0]
    assert row.action == importer.ACTION_DUPLICATE and "upišite joj datum" in row.messages[0]
    # I ako se isti fajl uveze nekog drugog dana.
    s.created_at, s.sent_date = datetime.now() - timedelta(days=5), TODAY - timedelta(days=5)
    session.commit()
    assert importer.preview_import(session, path, a.id).rows[0].action == importer.ACTION_DUPLICATE
    # Sa datumom slanja je nova pošiljka.
    path = _xlsx(tmp_path / "n.xlsx", ["Datum slanja", "Kurir", "Primalac", "Poštarina", "Preuzeto"],
                 [TODAY, "BEX", "Gile", 300, "Da"])
    assert importer.preview_import(session, path, a.id).rows[0].action == importer.ACTION_NEW


# --- datumi i artikli ---------------------------------------------------------------------------
@pytest.mark.parametrize("how", ["klik", "predaja"])
def test_pickup_after_delivery_uses_delivery_day(session, two_companies, how):
    a, _ = two_companies
    delivered = TODAY - timedelta(days=5)
    s, other = _add(session, a, sent_date=None), _add(session, a, sent_date=None)
    sh.set_delivery_status(session, [s.id], DeliveryStatus.DELIVERED, day=delivered)
    if how == "klik":
        sh.set_picked_up(session, [s.id, other.id], True)
    else:
        handover.hand_over(session, [s.id, other.id])
    assert (s.sent_date, other.sent_date) == (delivered, TODAY)
    sh.set_picked_up(session, [s.id], False)
    assert s.sent_date is None


def _report(session):
    return sorted((r.name, r.quantity) for r in article_stats.article_report(session).rows)


def test_changed_article_reaches_report(session, two_companies):
    a, _ = two_companies
    s = _add(session, a, package_type=pricing.PACKAGE, weights=["2"], package_prices=["500"],
             package_articles=[["Lopta"]], article="Lopta")
    assert _report(session) == [("Lopta", 1)]

    def change(**kw):
        data = sh.shipment_to_input(session, s.id)
        for key, value in kw.items():
            setattr(data, key, value)
        sh.update_shipment(session, s.id, data)

    change(article="Kasika")
    assert _report(session) == [("Kasika", 1)]
    assert sh.shipment_to_input(session, s.id).package_articles == [["Kasika"]]
    assert pricing.split_packages(s.package_weights, s.weight_g, s.package_details)[0].price == 500  # cena ostaje
    for name in ("Lopta", "Kasika"):
        art.create_article(session, art.ArticleInput(name[:2], name))
    change(article="Lopta × 2, Kasika")
    assert _report(session) == [("Kasika", 1), ("Lopta", 2)]
    change(article="Opis po želji", package_articles=[["Lopta"]])  # menjan je i sam paket: on važi
    assert _report(session) == [("Lopta", 1)]
    change(note="bez izmene artikla")
    assert _report(session) == [("Lopta", 1)]
    change(package_articles=[[]], article="Lopta")
    change(article="Kasika")  # paket bez svog artikla ostaje takav
    assert _report(session) == [("Kasika", 1)] and sh.shipment_to_input(session, s.id).package_articles == [[]]


@pytest.mark.parametrize(("old", "text", "expected"), [
    (["Lopta", "Reket"], "Lopta, Mreža", [("Lopta", 1), ("Mreža", 1)]),
    (["Lopta"], "Lopta × 2", [("Lopta", 2)]),
    (["Lopta", "Lopta"], "Lopta", [("Lopta", 1)]),
    (["Guma R16, zimska", "Reket"], "Guma R16, zimska × 4, Mreža", [("Guma R16, zimska", 4), ("Mreža", 1)]),
    (["Lopta"], "Guma R16, zimska", [("Guma R16, zimska", 1)]),  # zarez u nazivu: nije spisak
    (["Lopta"], "", []),
])
def test_changed_list_of_unlisted_articles(session, two_companies, old, text, expected):
    a, _ = two_companies
    s = _add(session, a, package_type=pricing.PACKAGE, weights=["2"], package_articles=[old],
             article=pricing.article_summary([pricing.Package(1, None, tuple(old))]))
    data = sh.shipment_to_input(session, s.id)
    data.article = text
    sh.update_shipment(session, s.id, data)
    assert _report(session) == expected


def test_import_of_earlier_delivery_without_sent_date(tmp_path, session, two_companies):
    a, _ = two_companies
    delivered = TODAY - timedelta(days=5)
    path = _xlsx(tmp_path / "i.xlsx", ["Kurir", "Primalac", "Poštarina", "Preuzeto", "Isporuka", "Datum isporuke"],
                 ["BEX", "Una", 300, "Da", "Isporučena", delivered])
    importer.run_import(session, importer.preview_import(session, path, a.id))
    s = session.query(Shipment).one()
    assert (s.sent_date, s.delivered_date) == (delivered, delivered)
    assert importer.preview_import(session, path, a.id).rows[0].action == importer.ACTION_DUPLICATE


@pytest.mark.parametrize("pickup_first", [True, False])
def test_dialog_pickup_of_earlier_delivery(wx_app, db, session, two_companies, pickup_first):
    from dnevnik.ui.dialogs import ShipmentDialog

    a, _ = two_companies
    delivered = TODAY - timedelta(days=5)
    s = _add(session, a, sent_date=None)
    dlg = ShipmentDialog(None, db, a.id, shipment_id=s.id, initial=sh.shipment_to_input(session, s.id))

    def pickup():
        dlg.picked_up.SetValue(True)
        dlg._on_picked_up()

    try:
        if pickup_first:
            pickup()
            assert dlg.sent.get_date() == TODAY
        dlg.delivery.SetSelection(list(DeliveryStatus).index(DeliveryStatus.DELIVERED))
        dlg._on_delivery()
        dlg.delivered.set_date(delivered)
        if not pickup_first:
            pickup()
            assert dlg.sent.get_date() == delivered
        assert dlg.save()
    finally:
        dlg.Destroy()
    session.refresh(s)
    assert (s.sent_date, s.delivered_date, s.picked_up) == (delivered, delivered, True)


def test_import_warns_about_data_of_previous_recipient(tmp_path, session, two_companies):
    a, _ = two_companies
    _add(session, a, recipient_name="Firma Y", recipient_phone="060 111 222", tracking_number="12345678",
         courier_id=_courier(session, "Ostalo"))

    def messages(header, *row):
        path = _xlsx(tmp_path / "v.xlsx", ["Kurir", "Broj pošiljke", *header], ["Ostalo", "12345678", *row])
        row = importer.preview_import(session, path, a.id, update_existing=True).rows[0]
        assert row.action == importer.ACTION_UPDATE
        return row.messages

    assert "ne uvozi: Telefon." in messages(["Primalac"], "Firma Z")[0]
    assert messages(["Primalac"], "firma y") == messages(["Primalac", "Telefon"], "Firma Z", "061 1") == []


def test_percent_in_program_folder(tmp_path, monkeypatch):
    import shutil

    from dnevnik.db import session as db_session

    folder = tmp_path / "50% x" / "migrations"
    shutil.copytree(db_session.migrations_dir(), folder)
    monkeypatch.setattr(db_session, "migrations_dir", lambda: folder)
    open_database(tmp_path / "baza.sqlite3").close()
    assert backup.check_backup_file(tmp_path / "baza.sqlite3") == db_session.HEAD_REVISION


# --- pretraga -------------------------------------------------------------------------------------
def test_search_treats_wildcards_as_text(session, two_companies):
    a, _ = two_companies
    _add(session, a, recipient_name="Petar", city="Šabac")
    _add(session, a, recipient_name="Sa_crtom", note="popust 50%", city="Mesto_1")
    find = lambda text: [r.recipient_name for r in sh.list_rows(session, sh.ShipmentFilter(search=text))]  # noqa: E731
    assert find("%") == find("50%") == find("a_c") == ["Sa_crtom"] and find("P_tar") == []
    assert find("petar") == ["Petar"] and find("sabac") == ["Petar"] and find("/") == []
    assert [r.name for r in rec.search_recipients(session, "_")] == ["Sa_crtom"]
    assert places.used_places(session, "mesto_", 5) == ["Mesto_1"] and places.used_places(session, "%", 5) == [] and places.used_places(session, "saba", 5) == ["Šabac"]
    for code, name in (("A_1", "Filter 100%"), ("AB1", "Ulje")):
        art.create_article(session, art.ArticleInput(code, name))
    assert [x.code for x in art.search_articles(session, "a_")] == ["A_1"]
    assert [x.code for x in art.search_articles(session, "%")] == ["A_1"]
