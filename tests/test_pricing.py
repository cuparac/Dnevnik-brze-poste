"""Cenovnik kurira: težina, šablon, uvoz, poštarina iz cenovnika (zahtev vlasnika 2026-12-10)."""

from decimal import Decimal

import pytest
from openpyxl import Workbook, load_workbook

from dnevnik.db.models import Shipment
from dnevnik.services import ValidationError, pricing
from dnevnik.services.shipments import ShipmentInput, create_shipment, shipment_to_input


def _write(path, rows, header=pricing.COLUMNS):
    wb = Workbook()
    ws = wb.active
    ws.title = pricing.SHEET
    ws.append(header)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


def _import(session, path):
    preview = pricing.preview_price_list(session, path)
    assert preview.errors == []
    return pricing.apply_price_list(session, preview)


def test_parse_and_format_weight():
    assert pricing.parse_weight("2,5") == 2500
    assert pricing.parse_weight("0.35 kg") == 350
    assert pricing.parse_weight(3) == 3000
    for bad in ("", "abc", "0", "-1", "5000"):
        with pytest.raises(ValueError):
            pricing.parse_weight(bad)
    assert pricing.format_weight(2500) == "2,5"
    assert pricing.format_weight(1000) == "1"
    assert pricing.format_weight(350) == "0,35"
    assert pricing.format_weight(None) == ""


def test_import_and_price_lookup(session, city_express, tmp_path):
    path = _write(tmp_path / "c.xlsx", [
        ["City Express", "Paket", None, 0.5, 300],
        ["City Express", "Paket", None, 2, "450,00"],
        ["city express", "paket", None, 5, 600],  # mala/velika slova nisu važna
        ["City Express", "Posebno", "Putnička guma", None, 900],
        [None, None, None, None, None],  # prazan red se preskače
    ])
    assert _import(session, path) == 4
    # Stavka iz cenovnika i osnovne vrste, bez ponavljanja „Putnička guma“
    assert pricing.package_options(session, city_express.id) == [
        pricing.PACKAGE, "Putnička guma", "Dokument / koverta", "Glomazna pošiljka", "Paleta", "Ostalo"]
    p = lambda kind, g: pricing.price_for(session, city_express.id, kind, g).price  # noqa: E731
    assert p(pricing.PACKAGE, 500) == Decimal("300.00")
    assert p(pricing.PACKAGE, 501) == Decimal("450.00")
    assert p(pricing.PACKAGE, 1300) == Decimal("450.00")
    assert p(pricing.PACKAGE, 5000) == Decimal("600.00")
    over = pricing.price_for(session, city_express.id, pricing.PACKAGE, 5001)
    assert over.price is None and "preko 5 kg" in over.message
    assert p("Putnička guma", None) == Decimal("900.00")
    assert pricing.price_for(session, city_express.id, pricing.PACKAGE, None).price is None
    assert [i.kind for i in pricing.list_items(session, city_express.id)] == [pricing.KIND_WEIGHT] * 3 + [pricing.KIND_SPECIAL]

    # Ponovni uvoz menja ceo cenovnik tog kurira
    _import(session, _write(tmp_path / "d.xlsx", [["City Express", "Paket", None, 10, 700]]))
    assert pricing.package_options(session, city_express.id) == [pricing.PACKAGE] + pricing.BASIC_KINDS
    assert p(pricing.PACKAGE, 1300) == Decimal("700.00")
    assert pricing.delete_price_list(session, city_express.id) == 1
    # Bez cenovnika (i bez kurira) vrste se i dalje nude; poštarina se unosi ručno
    assert pricing.package_options(session, city_express.id) == [pricing.PACKAGE] + pricing.BASIC_KINDS
    assert pricing.package_options(session, None) == [pricing.PACKAGE] + pricing.BASIC_KINDS
    for kind in (pricing.PACKAGE, "Paleta"):
        assert pricing.price_for(session, city_express.id, kind, 1000) == pricing.PriceResult(None, pricing.NO_PRICE)


def test_import_errors_change_nothing(session, city_express, tmp_path):
    _import(session, _write(tmp_path / "ok.xlsx", [["City Express", "Paket", None, 1, 300]]))
    preview = pricing.preview_price_list(session, _write(tmp_path / "bad.xlsx", [
        ["Nepostojeći kurir", "Paket", None, 1, 300],
        ["City Express", "Kutija", None, 1, 300],
        ["City Express", "Posebno", None, None, 300],
        ["City Express", "Paket", None, "abc", 300],
        ["City Express", "Paket", None, 2, "x"],
        ["City Express", "Paket", None, 3, 300],
        ["City Express", "Paket", None, 3, 350],
    ]))
    assert [e.split(":")[0] for e in preview.errors] == [f"Red {n}" for n in (2, 3, 4, 5, 6, 8)]
    assert "dva puta" in preview.errors[-1]
    with pytest.raises(ValidationError):
        pricing.apply_price_list(session, preview)
    assert pricing.price_for(session, city_express.id, pricing.PACKAGE, 800).price == Decimal("300.00")
    with pytest.raises(pricing.PriceListError):
        pricing.preview_price_list(session, _write(tmp_path / "h.xlsx", [], header=["Kurir", "Cena"]))


def test_template_roundtrip(session, city_express, tmp_path):
    empty = pricing.export_template(session, tmp_path / "prazan.xlsx")
    wb = load_workbook(empty)
    assert wb.sheetnames == [pricing.SHEET, "Uputstvo"]
    assert [c.value for c in wb[pricing.SHEET][1]] == pricing.COLUMNS
    assert wb[pricing.SHEET].max_row == 1  # bez izmišljenih primera
    _import(session, _write(tmp_path / "c.xlsx", [["City Express", "Paket", None, 2.5, 450.5],
                                                  ["City Express", "Posebno", "Putnička guma", None, 900]]))
    filled = pricing.export_template(session, tmp_path / "pun.xlsx")
    pricing.delete_price_list(session, city_express.id)
    _import(session, filled)  # izvezen cenovnik se uvozi nazad isti
    assert pricing.price_for(session, city_express.id, pricing.PACKAGE, 2500).price == Decimal("450.50")
    assert pricing.price_for(session, city_express.id, "Putnička guma", None).price == Decimal("900.00")


def test_shipment_keeps_package_and_weight(session, two_companies, city_express):
    a, _b = two_companies
    s = create_shipment(session, ShipmentInput(a.id, city_express.id, None, "Pera", postage="450",
                                               package_type=pricing.PACKAGE, weights=["1,3", "", "0,7"]))
    assert (s.package_type, s.weight_g, s.package_weights) == (pricing.PACKAGE, 2000, "1300;700")
    data = shipment_to_input(session, s.id)
    assert (data.package_type, data.weights) == (pricing.PACKAGE, ["1,3", "0,7"])
    with pytest.raises(ValidationError) as err:
        create_shipment(session, ShipmentInput(a.id, city_express.id, None, "Pera", postage="450",
                                               package_type=pricing.PACKAGE, weights=["1", "x"]))
    assert "2. paket" in err.value.errors[0]
    with pytest.raises(ValidationError) as err:
        create_shipment(session, ShipmentInput(a.id, city_express.id, None, "Pera", postage="450",
                                               package_type=pricing.PACKAGE, weights=[""]))
    assert "Težina paketa" in err.value.errors[0]
    g = create_shipment(session, ShipmentInput(a.id, city_express.id, None, "Mika", postage="900",
                                               package_type="Putnička guma", weights=["3"]))
    assert (session.get(Shipment, g.id).package_type, g.weight_g) == ("Putnička guma", None)


def test_total_weight_in_totals_and_summary(session, two_companies, city_express, tmp_path):
    """Na kraju izveštaja: ukupna težina (zbir težina pošiljaka) i napomena kada neke nemaju težinu."""
    from openpyxl import load_workbook

    from dnevnik.services.exports import ReportInfo, export_xlsx, finance_summary
    from dnevnik.services.shipments import ShipmentFilter, list_rows, totals

    a, _b = two_companies
    for weight in ("2,5", "0,75", ""):
        create_shipment(session, ShipmentInput(a.id, city_express.id, None, "Pera", postage="300",
                                               package_type=pricing.PACKAGE if weight else "", weights=[weight]))
    flt = ShipmentFilter()
    t = totals(session, flt)
    assert (t.weight_g, t.weight_count, t.count) == (3250, 2, 3)
    line = next(x for x in finance_summary(t) if x[0] == "Ukupna težina")
    assert line == ("Ukupna težina", "3,25 kg", "težina je upisana za 2 od 3 pošiljaka")
    path = export_xlsx(list_rows(session, flt), t, ReportInfo("T", "Sve", "2026"), tmp_path / "t.xlsx")
    ws = load_workbook(path).active
    row = next(r for r in ws.iter_rows() if r[0].value == "Ukupna težina")
    values = [c.value for c in row if c.value is not None]
    assert values[1] == 3.25 and values[2].startswith("težina je upisana")
    labels = [ws.cell(row=r, column=1).value for r in range(1, ws.max_row + 1)]
    assert "Zbirni pregled" in labels


def test_pdf_layout_never_breaks_words():
    """PDF: kolone su bar široke kao najduža reč (i u zaglavlju), brojevi staju u jedan red."""
    from reportlab.lib.units import mm
    from reportlab.pdfbase.pdfmetrics import stringWidth

    from dnevnik.services.exports import (
        COLUMN_BY_KEY, PAGE_WIDTH_MM, REPORT_COLUMNS, pdf_layout, register_fonts,
    )

    regular, bold = register_fonts()
    available = PAGE_WIDTH_MM * mm
    cols = REPORT_COLUMNS  # sve kolone
    texts = [["12", "10.12.2026.", "10.12.2026.", "Auto delovi Petrović d.o.o.", "City Express", "Đorđe Čavić",
              "Fizičko lice", "064/123-45-67", "Bulevar oslobođenja 123/4", "21000 Novi Sad", "Kočione pločice",
              "Pošiljalac", "1.250,00", "17.400,00", "Pojedinačni paket", "2,5", "688 001/12345678",
              "Čeka kurira", "U transportu", "Nije fakturisano", "Nije isplaćen", "Pozvati pre isporuke"]] * 50
    size, widths, tight = pdf_layout(cols, texts, regular, bold, available)
    assert not tight and size >= 5 and sum(widths) <= available + 0.01
    for c, w, text in zip(cols, widths, texts[0]):
        body = text.split() if c.kind not in ("index", "date", "money", "weight") else [text]
        assert all(stringWidth(word, bold, size) + 6 <= w for word in c.label.split()), c.label
        assert all(stringWidth(word, regular, size) + 6 <= w for word in body), c.label
    # Malo kolona: veća slova, tabela ne mora preko cele strane
    few = [COLUMN_BY_KEY[k] for k in ("rb", "recipient_name", "postage")]
    size2, widths2, tight2 = pdf_layout(few, [["1", "Pera Perić", "350,00"]], regular, bold, available)
    assert size2 == 9 and not tight2 and sum(widths2) < available


def test_price_for_several_packages(session, city_express, tmp_path):
    _import(session, _write(tmp_path / "c.xlsx", [["City Express", "Paket", None, 1, 350],
                                                  ["City Express", "Paket", None, 5, 500]]))
    r = pricing.price_for_packages(session, city_express.id, [800, 2500, 1000])
    assert r.price == Decimal("1200.00") and "3 paketa" in r.message
    assert pricing.price_for_packages(session, city_express.id, [800]).message == "po cenovniku: do 1 kg"
    over = pricing.price_for_packages(session, city_express.id, [800, 9000])
    assert over.price is None and over.message.startswith("2. paket:")
    assert pricing.split_weights(None, 1500) == [1500] and pricing.split_weights("800;700") == [800, 700]
    assert pricing.join_weights([]) is None


def test_manual_price_items(session, city_express):
    """Ručni unos stavki cenovnika u programu (verzija 1.1.4)."""
    cid = city_express.id
    item = pricing.create_item(session, cid, pricing.PriceItemInput(pricing.KIND_WEIGHT, weight="2", price="450"))
    pricing.create_item(session, cid, pricing.PriceItemInput(pricing.KIND_WEIGHT, weight="0,5", price="300,00"))
    guma = pricing.create_item(session, cid, pricing.PriceItemInput(pricing.KIND_SPECIAL, name="  Putnička   guma ",
                                                                     price="900"))
    assert guma.name == "Putnička guma"
    assert pricing.price_for(session, cid, pricing.PACKAGE, 1500).price == Decimal("450.00")
    assert pricing.price_for(session, cid, "putnička guma", None).price == Decimal("900.00")  # slova nisu važna
    for bad in (pricing.PriceItemInput(pricing.KIND_WEIGHT, weight="2", price="500"),  # isti razred
                pricing.PriceItemInput(pricing.KIND_SPECIAL, name="PUTNIČKA GUMA", price="1"),  # ista stavka
                pricing.PriceItemInput(pricing.KIND_SPECIAL, name="", price="1"),
                pricing.PriceItemInput(pricing.KIND_SPECIAL, name=pricing.PACKAGE, price="1"),
                pricing.PriceItemInput(pricing.KIND_WEIGHT, weight="", price="1"),
                pricing.PriceItemInput(pricing.KIND_WEIGHT, weight="3", price=""),
                pricing.PriceItemInput(pricing.KIND_WEIGHT, weight="3", price="-5"),
                pricing.PriceItemInput(pricing.KIND_WEIGHT, weight="3", price="abc")):
        with pytest.raises(ValidationError):
            pricing.create_item(session, cid, bad)
    pricing.update_item(session, item.id, pricing.PriceItemInput(pricing.KIND_WEIGHT, weight="2", price="480"))
    assert pricing.item_to_input(item) == pricing.PriceItemInput(pricing.KIND_WEIGHT, "", "2", "480,00")
    pricing.delete_item(session, guma.id)
    assert [pricing.item_label(i) for i in pricing.list_items(session, cid)] == [
        ("Paket", "do 0,5 kg", "300,00"), ("Paket", "do 2 kg", "480,00")]
