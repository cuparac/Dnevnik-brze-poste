"""1.2.13: najčešće slani artikli (po šifri, pa po nazivu) i brisanje više ili svih artikala."""

from datetime import date

import pytest

from dnevnik.db.models import Article, DeliveryStatus, Shipment
from dnevnik.services import article_stats, articles, pricing
from dnevnik.services import shipments as sh

TODAY = date.today()


@pytest.fixture
def frame(wx_app, db, session, two_companies):
    from dnevnik.ui.main_window import MainFrame

    window = MainFrame(db)
    window.Show()
    yield window
    window.Destroy()


@pytest.fixture
def items(session):
    rows = [Article(code="A100", name="Guma 205/55, letnja", weight_g=9500), Article(code="A200", name="Ulje 4L"),
            Article(code="A300", name="Filter"), Article(code="B300", name="Filter")]
    session.add_all(rows)
    session.commit()
    return {a.code: a.id for a in rows}


def _add(session, company, courier, article="", **extra):
    return sh.create_shipment(session, sh.ShipmentInput(
        company_id=company.id, courier_id=courier.id, sent_date=extra.pop("sent_date", TODAY), recipient_name="Pera",
        postage="100", picked_up=True, article=article, **extra))


def _rows(session, *args):
    return [(r.code, r.name, r.quantity, r.shipments, r.returned)
            for r in article_stats.article_report(session, *args).rows]


def test_counting_by_code_then_by_name(session, two_companies, city_express, items):
    a, b = two_companies
    packages = dict(package_type=pricing.PACKAGE, weights=["2", "3"],
                    package_articles=[["Ulje 4L", "Filter"], ["Ulje 4L"]], article_codes={"Filter": "B300", "Nema": "X"})
    first = _add(session, a, city_express, "Ulje 4L × 2, Filter", **packages)
    assert article_stats.split_codes(first.article_codes) == {"Filter": "B300", "Ulje 4L": "A200"}
    _add(session, a, city_express, "Guma 205/55, letnja", package_type="Putnička guma", package_count=4)  # zarez u nazivu
    _add(session, a, city_express, "ulje 4l")  # po nazivu, bez obzira na velika slova
    _add(session, b, city_express, "a200", delivery_status=DeliveryStatus.RETURNED)  # upisana šifra
    _add(session, a, city_express, "Majica, crvena")  # nije na spisku: jedan artikal, po nazivu
    _add(session, a, city_express, "majica, Crvena")
    _add(session, a, city_express)
    assert _rows(session) == [
        ("A200", "Ulje 4L", 4, 3, 1), ("A100", "Guma 205/55, letnja", 4, 1, 0), ("", "majica, Crvena", 2, 2, 0),
        ("B300", "Filter", 1, 1, 0)]
    report = article_stats.article_report(session, a.id)
    assert (report.shipments, report.without_article, report.quantity) == (6, 1, 10)
    assert report.company_name == a.name and _rows(session, b.id) == [("A200", "Ulje 4L", 1, 1, 1)]


def test_code_survives_rename_and_deletion(session, two_companies, city_express, items):
    a = two_companies[0]
    s = _add(session, a, city_express, "Ulje 4L")
    _add(session, a, city_express, "Filter")  # dva artikla sa tim nazivom: ne zna se koji je
    articles.update_article(session, items["A200"], articles.ArticleInput("A200", "Ulje 5W30 4L"))
    _add(session, a, city_express, "Ulje 5W30 4L")
    assert _rows(session)[0] == ("A200", "Ulje 5W30 4L", 2, 2, 0)
    assert ("", "Filter", 1, 1, 0) in _rows(session)
    assert articles.delete_articles(session, [items["A100"], items["A300"]]) == 2
    assert articles.delete_articles(session, None) == 2 and articles.count_articles(session) == 0
    assert _rows(session)[0] == ("A200", "Ulje 5W30 4L", 2, 2, 0)
    # Izmena i kopija zadržavaju šifru; drugi tekst je više nema.
    data = sh.shipment_to_input(session, s.id)
    assert data.article_codes == {"Ulje 4L": "A200"} == sh.copy_input(session, s.id).article_codes
    data.article = "Nešto drugo"
    sh.update_shipment(session, s.id, data)
    assert session.get(Shipment, s.id).article_codes is None


def test_period_deleted_and_exports(session, two_companies, city_express, items, tmp_path):
    from openpyxl import load_workbook

    from dnevnik.services.exports import export_articles_pdf

    a = two_companies[0]
    _add(session, a, city_express, "Ulje 4L", sent_date=date(2025, 3, 10))
    _add(session, a, city_express, "Filter", sent_date=date(2025, 4, 10), article_codes={"Filter": "A300"})
    gone = _add(session, a, city_express, "Obrisana", sent_date=date(2025, 4, 10))
    sh.delete_shipments(session, [gone.id])
    assert _rows(session, None, 2025, 3) == [("A200", "Ulje 4L", 1, 1, 0)] and len(_rows(session, None, 2025)) == 2
    assert _rows(session, None, 2024) == []
    report = article_stats.article_report(session, a.id, 2025, 4)
    assert "april" in report.period
    ws = load_workbook(article_stats.export_xlsx(report, tmp_path / "a.xlsx")).active
    assert [c.value for c in ws[4]] == [1, "A300", "Filter", 1, 1, 0] and ws["B2"].value is None
    assert export_articles_pdf(report, tmp_path / "a.pdf").read_bytes().startswith(b"%PDF")


def test_window_and_code_from_form(frame, db, session, two_companies, city_express, items, tmp_path, monkeypatch):
    from dnevnik.ui import article_stats as ui
    from dnevnik.ui.dialogs import PackageDialog, ShipmentDialog

    form = ShipmentDialog(frame, db, two_companies[0].id)
    form.pick_article(items["B300"])  # dva artikla „Filter“: pamti se onaj koji je izabran
    package = PackageDialog(form, db, city_express.id, 1, None, form.article_codes)
    package.pick_article(items["A200"])
    assert form.build_input().article_codes == {"Filter": "B300", "Ulje 4L": "A200"}
    package.Destroy()
    form.Destroy()

    _add(session, two_companies[0], city_express, "Filter", article_codes={"Filter": "B300"})
    _add(session, two_companies[0], city_express, "Ulje 4L", package_type="Paleta", package_count=3)
    dlg = ui.ArticleStatsDialog(frame, db, two_companies[0].id)
    cells = lambda: [[dlg.grid.GetCellValue(r, c) for c in range(6)] for r in range(dlg.grid.GetNumberRows())]  # noqa: E731
    assert cells() == [["1", "A200", "Ulje 4L", "3", "1", "0"], ["2", "B300", "Filter", "1", "1", "0"]]
    dlg.search.SetValue("b30")
    dlg.show_rows()
    assert cells() == [["2", "B300", "Filter", "1", "1", "0"]]  # mesto na celoj listi ostaje
    dlg.year.SetSelection(0)
    dlg.reload()
    assert not dlg.month.IsEnabled() and dlg.chosen() == (two_companies[0].id, None, None)
    monkeypatch.setattr(dlg, "ask_path", lambda name: tmp_path / name)
    monkeypatch.setattr(ui.dialogs, "offer_open", lambda *a, **k: None)
    assert dlg.on_excel() and list(tmp_path.glob("artikli_*.xlsx")) and dlg.write_pdf(tmp_path / "p.pdf")
    dlg.company.SetSelection(dlg.company_ids.index(two_companies[1].id))
    dlg.reload()
    assert cells() == [] and not dlg.pdf_btn.IsEnabled()
    dlg.Destroy()


def test_delete_selected_and_all(frame, db, session, items, monkeypatch):
    from dnevnik.ui import registers

    asked, answer = [], [False]
    monkeypatch.setattr(registers, "confirm", lambda parent, text: asked.append(text) or answer[0])
    dlg = registers.ArticlesDialog(frame, db)
    assert not dlg.on_delete() and not asked  # ništa nije označeno
    dlg.list.Select(0)
    assert dlg.edit_button.IsEnabled()
    dlg.list.Select(1)
    dlg.update_buttons()
    assert len(dlg.selected_ids()) == 2 and not dlg.edit_button.IsEnabled()
    assert not dlg.on_delete() and "(2)" in asked[-1] and dlg.list.GetItemCount() == 4
    answer[0] = True
    assert dlg.on_delete() and dlg.list.GetItemCount() == 2
    dlg.search.ChangeValue("B300")
    dlg.reload()
    assert dlg.list.GetItemCount() == 1
    assert dlg.on_delete_all() and "(2)" in asked[-1]  # i ono što pretraga ne prikazuje
    assert dlg.list.GetItemCount() == 0 and not dlg.delete_all_button.IsEnabled() and not dlg.on_delete_all()
    dlg.Destroy()


def test_code_and_name_are_both_remembered(session, two_companies, city_express, items):
    """Vlasnik: „ako se šifra obriše naziv ostaje ili obrnuto“ — nijedna izmena spiska ne cepa artikal na dva reda."""
    a = two_companies[0]
    old = _add(session, a, city_express, "ulje 4l")
    old.article_codes = None  # uneta pre 1.2.13
    session.commit()
    new = _add(session, a, city_express, "Ulje 4L")
    articles.update_article(session, items["A200"], articles.ArticleInput("U-1", "Ulje 5W30"))  # i šifra i naziv
    for s in (old, new):
        session.refresh(s)
        assert list(article_stats.split_codes(s.article_codes).values()) == ["U-1"]
    assert old.article == "ulje 4l"  # tekst u pošiljci se ne menja
    assert _rows(session) == [("U-1", "Ulje 5W30", 2, 2, 0)]
    # Obrisan: ostaju i šifra i naziv iz pošiljke. Isti naziv ponovo uvezen pod novom šifrom: opet jedan red.
    third = _add(session, a, city_express, "Ulje 5W30")
    third.article_codes = None
    session.commit()
    articles.delete_articles(session, [items["A200"]])
    session.refresh(third)
    assert article_stats.split_codes(third.article_codes) == {"Ulje 5W30": "U-1"}
    assert _rows(session) == [("U-1", "Ulje 5W30", 3, 3, 0)]
    articles.create_article(session, articles.ArticleInput("N-9", "Ulje 5W30"))
    _add(session, a, city_express, "Ulje 5W30")
    assert [r[:3] for r in _rows(session) if r[0] == "N-9"] == [("N-9", "Ulje 5W30", 2)]
    # Artikal bez šifre ostaje po nazivu, i posle brisanja celog spiska.
    _add(session, a, city_express, "Majica")
    articles.delete_articles(session, None)
    assert ("", "Majica", 1, 1, 0) in _rows(session) and article_stats.remember_codes(session) == 0


def test_import_that_renames_keeps_link(session, two_companies, city_express, items):
    from dnevnik.services.tables import Table

    s = _add(session, two_companies[0], city_express, "ULJE 4L")
    s.article_codes = None
    session.commit()
    table = Table(["Šifra", "Naziv"], [["A200", "Ulje motorno 4L"]], 1, row_numbers=[2])
    preview = articles.preview_articles(session, table, {"code": 0, "name": 1, "weight": None})
    assert articles.apply_articles(session, preview) == (0, 1)
    assert _rows(session) == [("A200", "Ulje motorno 4L", 1, 1, 0)]
