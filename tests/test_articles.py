"""Artikli i primaoci: spisak, čitanje .xlsx/.xls/.csv, izbor kolona, uvoz i šabloni (zahtev vlasnika 2026-12-10)."""

from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from dnevnik.db.models import Article, Recipient, RecipientKind
from dnevnik.services import ValidationError
from dnevnik.services import articles as art
from dnevnik.services import recipient_import as ri
from dnevnik.services.recipients import RecipientInput, create_recipient
from dnevnik.services.tables import TableError, guess_mapping, missing_required, read_table

FIXTURES = Path(__file__).parent / "fixtures"


def _xlsx(path, rows):
    wb = Workbook()
    for r in rows:
        wb.active.append(r)
    wb.save(path)
    return path


def test_article_crud_and_search(session):
    a = art.create_article(session, art.ArticleInput("1001", "Guma 205/55 R16", "9,5"))
    assert a.weight_g == 9500
    art.create_article(session, art.ArticleInput("10", "Ventil", ""))
    art.create_article(session, art.ArticleInput("A-17", "Kočione pločice", ""))
    with pytest.raises(ValidationError):
        art.create_article(session, art.ArticleInput("a-17", "Duplikat šifre"))  # šifra bez obzira na slova
    with pytest.raises(ValidationError):
        art.create_article(session, art.ArticleInput("", "", "x"))
    assert [x.code for x in art.search_articles(session, "10")] == ["10", "1001"]  # tačna šifra prva
    assert [x.code for x in art.search_articles(session, "plocice")] == ["A-17"]  # bez kvačica
    assert art.find_by_code(session, "a-17").name == "Kočione pločice"
    assert art.article_label(a) == "1001 — Guma 205/55 R16 (9,5 kg)"
    art.update_article(session, a.id, art.ArticleInput("1001", "Guma 205/55 R16 zimska", ""))
    assert session.get(Article, a.id).weight_g is None
    art.delete_articles(session, [a.id])
    assert art.count_articles(session) == 2


def test_read_xls_from_other_program_and_guess_columns(session):
    table = read_table(FIXTURES / "artikli-knjigovodstvo.xls")
    assert table.header_row == 3  # naslov iznad tabele se preskače
    assert table.headers[:3] == ["Rb", "Šifra artikla", "Naziv proizvoda"]
    mapping = guess_mapping(table.headers, art.FIELDS)
    assert mapping == {"code": 1, "name": 2, "weight": 4}
    assert table.rows[0][1] == "1001" and table.rows[0][4] == "9,5"  # broj iz Excel-a kao tekst
    preview = art.preview_articles(session, table, mapping)
    assert [i.action for i in preview.items] == [art.ACTION_NEW] * 3
    assert art.apply_articles(session, preview) == (3, 0)
    assert art.find_by_code(session, "2002").weight_g is None
    assert art.find_by_code(session, "A-17").weight_g == 1250


def test_article_import_update_same_error_and_template(session, tmp_path):
    art.create_article(session, art.ArticleInput("1", "Stari naziv", "1"))
    art.create_article(session, art.ArticleInput("2", "Isti", "2"))
    template = art.export_template(tmp_path / "sablon.xlsx")
    wb = load_workbook(template)
    assert [c.value for c in wb["Artikli"][1]] == ["Šifra *", "Naziv *", "Težina (kg)"]
    assert wb["Artikli"].max_row == 1 and "Uputstvo" in wb.sheetnames
    ws = wb["Artikli"]
    for r in (["1", "Novi naziv", 1], ["2", "Isti", 2], ["3", "Treći", ""], ["", "Bez šifre", ""],
              ["4", "Loša težina", "abc"], ["3", "Ponovljen", ""]):
        ws.append(r)
    wb.save(template)
    table = read_table(template)
    mapping = guess_mapping(table.headers, art.FIELDS)  # „Šifra *“ se prepoznaje
    preview = art.preview_articles(session, table, mapping)
    assert [i.action for i in preview.items] == [art.ACTION_UPDATE, art.ACTION_SAME, art.ACTION_NEW,
                                                 art.ACTION_ERROR, art.ACTION_ERROR, art.ACTION_ERROR]
    assert art.apply_articles(session, preview) == (1, 1)
    assert art.find_by_code(session, "1").name == "Novi naziv"
    # Bez kolone težine: težina postojećeg artikla ostaje
    preview = art.preview_articles(session, table, {"code": 0, "name": 1, "weight": None})
    assert preview.items[1].action == art.ACTION_SAME


def test_csv_and_missing_columns(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes("Šifra;Naziv;Težina\n7;Lanac;0,5\n".encode("cp1250"))  # Excel na Windows-u
    table = read_table(path)
    assert table.rows == [["7", "Lanac", "0,5"]]
    mapping = guess_mapping(["Nešto", "Drugo"], art.FIELDS)
    assert missing_required(mapping, art.FIELDS) == ["Šifra", "Naziv"]
    with pytest.raises(TableError):
        read_table(tmp_path / "x.pdf")
    bad = tmp_path / "bad.xls"
    bad.write_bytes(b"nije excel")
    with pytest.raises(TableError):
        read_table(bad)


def test_recipient_import_fills_existing_and_detects_kind(session, tmp_path):
    old = create_recipient(session, RecipientInput("Gume Šabac d.o.o.", RecipientKind.COMPANY, pib="101234567"))
    create_recipient(session, RecipientInput("Pera Perić", phone="064 111 222", city="Niš"))
    path = _xlsx(tmp_path / "kupci.xlsx", [
        ["Naziv kupca", "PIB", "Ulica", "Grad", "Tel."],
        ["GUME ŠABAC", "101234567", "Kralja Petra 1", "15000 Šabac", ""],  # isti PIB: dopuna adrese i mesta
        ["Pera Perić", "", "Neka 5", "Beograd", "064/111-222"],  # isto ime i telefon: dopuna adrese
        ["Nova Firma", "109876543", "", "", ""],  # PIB → pravno lice
        ["Mika", "", "", "", ""],
        ["", "", "", "", ""],
        ["Loš PIB", "123", "", "", ""],
    ])
    table = read_table(path)
    mapping = guess_mapping(table.headers, ri.FIELDS)
    assert mapping["name"] == 0 and mapping["pib"] == 1 and mapping["address"] == 2 and mapping["city"] == 3
    assert mapping["phone"] == 4
    preview = ri.preview_recipients(session, table, mapping)
    assert [i.action for i in preview.items] == [ri.ACTION_FILL, ri.ACTION_FILL, ri.ACTION_NEW, ri.ACTION_NEW,
                                                 ri.ACTION_ERROR]
    assert ri.apply_recipients(session, preview) == (2, 2)
    session.refresh(old)
    assert (old.name, old.address, old.city) == ("Gume Šabac d.o.o.", "Kralja Petra 1", "15000 Šabac")
    pera = session.query(Recipient).filter_by(name="Pera Perić").one()
    assert (pera.city, pera.address) == ("Niš", "Neka 5")  # upisano mesto ostaje, prazna adresa se popuni
    assert session.query(Recipient).filter_by(name="Nova Firma").one().kind == "pravno"
    assert session.query(Recipient).filter_by(name="Mika").one().kind == "fizicko"
    again = ri.preview_recipients(session, table, mapping)  # ponovni uvoz: ništa novo
    assert [i.action for i in again.items][:4] == [ri.ACTION_SAME] * 4
    template = ri.export_template(tmp_path / "s.xlsx")
    assert load_workbook(template)["Primaoci"]["A1"].value == "Naziv / ime i prezime *"
