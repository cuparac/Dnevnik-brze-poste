"""1.2.9: pregled PDF-a pre čuvanja i poštarina koju snosi kurir."""

from datetime import date
from decimal import Decimal

import pytest

from dnevnik.db.models import DeliveryStatus, PostagePayer
from dnevnik.services import ValidationError, finance
from dnevnik.services import shipments as sh
from dnevnik.services.couriers import list_couriers
from dnevnik.services.exports import ReportInfo, export_pdf, export_xlsx
from dnevnik.services.stats import summary

COURIER = PostagePayer.COURIER


def _add(session, company, name="Primalac", postage="350,00", **extra):
    bex = next(c for c in list_couriers(session) if c.name == "BEX")
    return sh.create_shipment(session, sh.ShipmentInput(
        company_id=company.id, courier_id=bex.id, sent_date=date(2026, 12, 1), recipient_name=name, postage=postage,
        picked_up=True, delivery_status=DeliveryStatus.DELIVERED, **extra))


def _invoice(session, company, shipment, amount="350,00"):
    return finance.create_invoice(session, finance.DocumentInput(
        company.id, shipment.courier_id, "F-1", date(2026, 12, 5), items=[(shipment.id, amount)]))


@pytest.fixture
def frame(db, session, two_companies):
    import wx

    from dnevnik.ui.main_window import MainFrame

    app = wx.App(False)  # noqa: F841 - mora da postoji dok test traje
    window = MainFrame(db)
    window.Show()
    yield window
    window.Destroy()


# --- poštarinu snosi kurir ----------------------------------------------------------------
def test_courier_pays_is_not_invoiced_or_counted(session, two_companies, tmp_path):
    a, _b = two_companies
    late, normal = _add(session, a, "Kasni"), _add(session, a, "Redovna", "200,00")
    assert sh.set_courier_pays(session, [late.id]) == 1 and sh.set_courier_pays(session, [late.id]) == 0
    assert late.postage == Decimal("350.00") and late.postage_payer == "kurir" and late.invoice_status is None
    flt = sh.ShipmentFilter(company_id=a.id)
    t = sh.totals(session, flt)
    assert (t.postage_sender, t.postage_not_invoiced, t.postage_courier, t.postage_recipient) == (200, 200, 350, 0)
    assert summary(session, flt).postage_sender == 200
    not_invoiced = sh.ShipmentFilter(company_id=a.id, invoice=sh.NOT_INVOICED_ANY)
    assert [r.id for r in sh.list_rows(session, not_invoiced)] == [normal.id]
    assert [r.id for r in sh.list_rows(session, sh.ShipmentFilter(postage_payer="kurir"))] == [late.id]
    entry = finance.finance_history(session, late.id)[0]
    assert (entry.old_value, entry.new_value) == ("Pošiljalac", "Kurir")
    with pytest.raises(ValidationError):  # ne može na fakturu
        _invoice(session, a, late)
    # zbirni pregled: poseban red, a vrednosti u Excel-u ostaju uz svoje nazive
    from openpyxl import load_workbook

    rows, info = sh.list_rows(session, flt), ReportInfo("Pregled", "Firma A", "2026")
    ws = load_workbook(export_xlsx(rows, t, info, tmp_path / "a.xlsx")).active
    lines = {r[0]: next(v for v in r[1:] if v is not None) for r in ws.iter_rows(min_row=8, values_only=True)
             if isinstance(r[0], str) and any(v is not None for v in r[1:])}
    assert lines["Poštarina koju snosi kurir"] == 350 and lines["Poštarina koju plaća pošiljalac"] == 200
    assert lines["Ukupan otkup"] == 0
    # povratak kroz izmenu; kopija pošiljke ne nasleđuje oznaku
    assert sh.copy_input(session, late.id).postage_payer == PostagePayer.SENDER
    data = sh.shipment_to_input(session, late.id)
    assert data.postage_payer == COURIER and data.postage == "350,00"
    data.postage_payer = PostagePayer.SENDER
    sh.update_shipment(session, late.id, data)
    assert sh.totals(session, flt).postage_sender == 550 and late.invoice_status == "nije_fakturisano"


def test_courier_pays_refused_when_invoiced(session, two_companies):
    a, _b = two_companies
    invoiced, other = _add(session, a, "Na fakturi"), _add(session, a, "Druga")
    _invoice(session, a, invoiced)
    with pytest.raises(ValidationError) as err:
        sh.set_courier_pays(session, [other.id, invoiced.id])
    assert "Na fakturi" in err.value.errors[0] and "Druga" not in err.value.errors[0]
    assert other.postage_payer == invoiced.postage_payer == "posiljalac"  # sve ili ništa


def test_courier_payer_import_value():
    from dnevnik.services.importer import _payer

    errors = []
    assert _payer("Kurir", errors) == COURIER and _payer("Primalac", errors) == PostagePayer.RECIPIENT and errors == []
    _payer("neko", errors)
    assert "Kurir" in errors[0]


def test_courier_pays_in_window(frame, db, two_companies, session, monkeypatch):
    import wx

    from dnevnik.ui import main_window
    from dnevnik.ui.dialogs import ShipmentDialog

    a, _b = two_companies
    s = _add(session, a)
    frame.reload_choices()
    frame.after_change([s.id])
    questions, answer = [], [False]
    monkeypatch.setattr(main_window, "confirm", lambda p, text, *r: questions.append(text) or answer[0])
    monkeypatch.setattr(frame, "_need_selection", lambda: [s.id])
    assert frame.on_courier_pays() == 0
    answer[0] = True
    assert frame.on_courier_pays() == 1 and "ne fakturiše" in questions[-1]
    session.refresh(s)
    assert s.postage_payer == "kurir"
    dlg = ShipmentDialog(frame, db, a.id, shipment_id=s.id, initial=sh.shipment_to_input(session, s.id))
    assert dlg.payer.GetSelection() == 2 and dlg.postage.GetValue() == "350,00"
    assert dlg.postage.label_ctrl.GetLabel() == "Poštarina (ne fakturiše se)" and not dlg.is_dirty()
    dlg.payer.SetSelection(1)
    dlg.payer.ProcessEvent(wx.CommandEvent(wx.wxEVT_RADIOBOX, dlg.payer.GetId()))
    assert dlg._payer() == PostagePayer.RECIPIENT
    dlg.Destroy()


# --- pregled ------------------------------------------------------------------------------
def _rows(session, company, count):
    for i in range(count):
        _add(session, company, f"Đorđe Šćepanović {i:03d}", address="Vrlo dugačka ulica i broj 123, sprat 4, stan 17",
             city="Kragujevac", note="Napomena koja je dovoljno duga da se prelomi u više redova u tabeli izveštaja")
    flt = sh.ShipmentFilter()
    return sh.list_rows(session, flt), sh.totals(session, flt)


def test_recorded_pages_match_pdf(session, two_companies, tmp_path):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    from dnevnik.services.pdf_preview import render

    rows, totals = _rows(session, two_companies[0], 60)
    pages = []
    columns = ["recipient_name", "address", "city", "postage", "cod_amount", "note"]
    path = export_pdf(rows, totals, ReportInfo("Pregled pošiljaka", "Firma A", "2026"), tmp_path / "a.pdf", columns, pages)
    assert len(pages) > 1 and path.read_bytes().count(b"/Type /Page\n") == len(pages)
    text = "\n".join(p.text() for p in pages)
    assert all(f"{i:03d}" in text for i in range(60)) and "Zbirni pregled" in text
    assert f"Strana {len(pages)}" in pages[-1].text()
    for page in pages:
        items = page.items()
        for item in items:
            if item[0] == "t":
                _t, x, y, font, size, _rgb, value, width = item
                assert 0 < x and x + width <= page.width and 0 < y < page.height
                assert width == pytest.approx(stringWidth(value, font, size))
        # prelomljen tekst: redovi istog pasusa su jedan ispod drugog, ne jedan preko drugog
        spots = [(round(i[1], 1), round(i[2], 1)) for i in items if i[0] == "t"]
        assert len(spots) == len(set(spots))
        amounts = {round(i[1] + i[7], 1) for i in items if i[0] == "t" and i[6] == "350,00"}
        assert len(amounts) == 1  # iznosi su poravnati desno
    image = render(pages[0], 1.0)
    assert image.size == (round(pages[0].width), round(pages[0].height))
    assert image.getpixel((3, 3)) == (255, 255, 255) and len(image.getcolors(1_000_000)) > 10
    # bez pregleda nastaje isti broj strana
    plain = export_pdf(rows, totals, ReportInfo("Pregled pošiljaka", "Firma A", "2026"), tmp_path / "b.pdf", columns)
    assert plain.read_bytes().count(b"/Type /Page\n") == len(pages)


def test_preview_dialog_pages_zoom_and_save(frame, session, two_companies, tmp_path, monkeypatch):
    import wx

    from dnevnik.ui import preview

    rows, totals = _rows(session, two_companies[0], 60)
    info = ReportInfo("Pregled pošiljaka", "Firma A", "2026")
    drafts, asked, seen = [], [], []

    def make(path, pages):
        drafts.append(path)
        export_pdf(rows, totals, info, path, None, pages)
        return True

    target = tmp_path / "sačuvano.pdf"
    answers = [None, tmp_path / "nema-foldera" / "x.pdf", target]
    messages = []
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text) or wx.OK)

    def user(dlg):
        total = len(dlg.pages)
        assert total > 1 and not target.exists()
        assert not dlg.prev_btn.IsEnabled() and dlg.next_btn.IsEnabled()
        assert dlg.page_label.GetLabel() == f"Strana 1 od {total}"
        for index in range(1, total):
            dlg.show_page(index)
        assert dlg.prev_btn.IsEnabled() and not dlg.next_btn.IsEnabled()
        sizes = []
        for i in range(len(preview.ZOOMS)):
            dlg.zoom.SetSelection(i)
            dlg._on_zoom()
            sizes.append(dlg.view.bitmap.GetWidth())
        assert sizes[2] < sizes[3] < sizes[4]
        assert not dlg.save(dlg) and not target.exists()  # odustao od izbora mesta: pregled ostaje
        assert not dlg.save(dlg) and "PDF nije sačuvan" in messages[-1]
        assert dlg.save(dlg)
        seen.append(drafts[0].read_bytes())

    monkeypatch.setattr(preview, "show_modal", user)
    path = preview.preview_and_save(frame, "Test", make, "ime.pdf", lambda name: asked.append(name) or answers.pop(0))
    assert path == target and asked == ["ime.pdf"] * 3
    assert target.read_bytes() == seen[0]  # sačuvan je baš prikazani dokument
    assert not drafts[0].parent.exists()  # privremeni fajl je obrisan
    monkeypatch.setattr(preview, "show_modal", lambda dlg: None)  # „Zatvori“
    assert preview.preview_and_save(frame, "Test", make, "ime.pdf", lambda name: pytest.fail("ne pita")) is None
    assert preview.preview_and_save(frame, "Test", lambda p, pages: False, "ime.pdf", None) is None  # PDF nije napravljen


# --- štampa iz pregleda ---------------------------------------------------------------------
def test_printed_page_matches_preview(frame, session, two_companies, tmp_path):
    """Strana nacrtana kao za štampač (wx) mora da se poklopi sa pregledom (Pillow): isti položaji i veličina slova."""
    import wx
    from PIL import Image, ImageChops, ImageFilter, ImageStat

    from dnevnik.services.pdf_preview import render
    from dnevnik.ui.printing import PagePainter

    rows, totals = _rows(session, two_companies[0], 12)
    pages = []
    export_pdf(rows, totals, ReportInfo("Pregled pošiljaka", "Firma A", "2026"), tmp_path / "a.pdf", None, pages)
    scale = 2.0
    expected = render(pages[0], scale)
    bitmap = wx.Bitmap(expected.width + 30, expected.height + 20)
    dc = wx.MemoryDC(bitmap)
    dc.SetBackground(wx.WHITE_BRUSH)
    dc.Clear()
    PagePainter(dc).paint(pages[0], 30, 20, scale)
    dc.SelectObject(wx.NullBitmap)
    image = bitmap.ConvertToImage()
    printed = Image.frombytes("RGB", (image.GetWidth(), image.GetHeight()), bytes(image.GetData())).crop(
        (30, 20, 30 + expected.width, 20 + expected.height))
    blur = ImageFilter.GaussianBlur(3)  # glačanje slova se razlikuje po sistemu; poredi se raspored
    a, b = (x.convert("L").filter(blur) for x in (expected, printed))
    assert ImageStat.Stat(a).stddev[0] > 10
    assert ImageStat.Stat(ImageChops.difference(a, b)).mean[0] < 3
    shifted = ImageChops.offset(b, 0, 12)  # provera same provere: pomeren raspored (6 pt) se primeti
    assert ImageStat.Stat(ImageChops.difference(a, shifted)).mean[0] > 3


def test_print_button(frame, session, two_companies, tmp_path, monkeypatch):
    import wx

    from dnevnik.ui import preview, printing

    rows, totals = _rows(session, two_companies[0], 60)
    pages = []
    export_pdf(rows, totals, ReportInfo("Pregled", "Firma A", "2026"), tmp_path / "a.pdf", None, pages)
    settings = printing.print_settings(pages)
    assert settings.GetPrintData().GetOrientation() == wx.LANDSCAPE and settings.GetMaxPage() == len(pages) > 1
    result, calls, messages = [True, wx.PRINTER_NO_ERROR], [], []

    class Printer:
        def __init__(self, data):
            pass

        def Print(self, parent, printout, prompt):
            calls.append((printout.GetPageInfo(), printout.HasPage(len(pages)), printout.HasPage(len(pages) + 1), prompt))
            return result[0]

        def GetLastError(self):
            return result[1]

    monkeypatch.setattr(wx, "Printer", Printer)
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text) or wx.OK)
    printed = []
    dlg = preview.PreviewDialog(frame, "Pregled", pages, lambda d: True, lambda: printed.append(1))
    result[:] = [False, wx.PRINTER_CANCELLED]
    assert not dlg.print_document() and messages == [] and printed == []  # korisnik odustao: bez poruke
    result[:] = [False, wx.PRINTER_ERROR]
    assert not dlg.print_document() and "štampač" in messages[-1] and printed == []
    result[:] = [True, wx.PRINTER_NO_ERROR]
    assert dlg.print_document() and printed == [1] and dlg.info.GetLabel() == "Poslato na štampač."
    assert calls[-1] == ((1, len(pages), 1, len(pages)), True, False, True)
    dlg.Destroy()


@pytest.mark.parametrize("size", [(1024, 560), (900, 450)])
def test_windows_fit_small_screens(frame, db, session, two_companies, tmp_path, monkeypatch, size):
    """Zahtev vlasnika: prozor staje na svaki monitor (900x450 je laptop 1366x768 sa uvećanjem 150%)."""
    import wx

    from dnevnik.services import updates as u
    from dnevnik.ui import about, preview, updates, widgets

    from dnevnik.ui.backup import BackupDialog
    from dnevnik.ui.stats import StatisticsDialog

    for module in (widgets, updates):
        monkeypatch.setattr(module, "screen_area", lambda win: wx.Rect(0, 0, *size))
    rows, totals = _rows(session, two_companies[0], 5)
    pages = []
    export_pdf(rows, totals, ReportInfo("Pregled", "Firma A", "2026"), tmp_path / "a.pdf", None, pages)
    asset = u.Asset("DnevnikBrzePoste-9.0.0-windows-x86.exe", "x", 5, "0" * 64)
    releases = [u.Release((v, 0, 0), f"v{v}.0.0", u.RELEASES_PAGE, "- izmena", "2026-12-01", [asset]) for v in (9, 8)]
    info = u.UpdateInfo((1, 0, 0), releases[0], "windows-x86", True, releases)
    for dlg in (preview.PreviewDialog(frame, "Pregled", pages, lambda d: True), about.ChangelogDialog(frame),
                updates.UpdateDialog(frame, info, True, at_startup=True), StatisticsDialog(frame, db, None, None),
                BackupDialog(frame, db, None)):
        dlg.Layout()
        if hasattr(dlg, "list"):
            assert dlg.list.GetSize().height >= 60  # i za tabelu ostaje mesta
        assert dlg.GetSize().width <= size[0] and dlg.GetSize().height <= size[1], type(dlg).__name__
        client = dlg.GetClientSize()
        for child in dlg.GetChildren():
            rect = child.GetRect()
            assert rect.right <= client.width and rect.bottom <= client.height, (type(dlg).__name__, child.GetLabel())
        dlg.Destroy()


# --- isporučene sa zakašnjenjem, reklamacija, grafikoni -----------------------------------
def _delivered(session, company, name, days, sent=None, courier="BEX", **extra):
    """Pošiljka poslata `sent`, a status „Isporučena“ upisan `days` dana posle slanja."""
    from datetime import datetime, timedelta

    from dnevnik.db.models import StatusChange

    sent = sent or date.today() - timedelta(days=40)
    cid = next(c.id for c in list_couriers(session) if c.name == courier)
    s = sh.create_shipment(session, sh.ShipmentInput(company_id=company.id, courier_id=cid, sent_date=sent,
                                                     recipient_name=name, postage="300,00", picked_up=True, **extra))
    sh.set_delivery_status(session, [s.id], DeliveryStatus.DELIVERED)
    change = session.query(StatusChange).filter_by(shipment_id=s.id, new_value="isporucena").one()
    change.changed_at = datetime.combine(sent + timedelta(days=days), datetime.max.time())
    session.commit()
    return s


def test_delivered_late_view(session, two_companies):
    a, _b = two_companies
    _delivered(session, a, "Na vreme", 5)
    late = _delivered(session, a, "Kasno", 6)
    _add(session, a, "Bez zapisanog dana")
    returned = _delivered(session, a, "Pa vracena", 20)
    sh.set_delivery_status(session, [returned.id], DeliveryStatus.RETURNED)

    def ids(**kw):
        return [r.id for r in sh.list_rows(session, sh.ShipmentFilter(delivery=sh.DELIVERED_LATE, **kw))]

    assert ids() == [late.id] and ids(late_days=6) == []
    assert dict(sh.PRESET_VIEWS)["Isporučene sa zakašnjenjem"] == {"delivery": sh.DELIVERED_LATE}


def test_claim_detail_and_pdf(session, two_companies, tmp_path):
    from datetime import timedelta

    from dnevnik.services.claim import claim_detail
    from dnevnik.services.exports import export_claim_pdf

    a, b = two_companies
    first = _delivered(session, a, "Kasna Đorđević", 9, tracking_number="111")
    second = _delivered(session, a, "Druga", 2)
    with pytest.raises(ValidationError) as err:
        claim_detail(session, [first.id, second.id])
    assert "Kasna Đorđević" in err.value.errors[0]
    waiting = sh.create_shipment(session, sh.ShipmentInput(
        company_id=a.id, courier_id=first.courier_id, sent_date=date.today() - timedelta(days=12), recipient_name="Čeka",
        picked_up=True, postage_payer=PostagePayer.RECIPIENT))
    sh.set_courier_pays(session, [first.id, second.id, waiting.id])
    detail = claim_detail(session, [waiting.id, second.id, first.id])
    by_name = {line.recipient_name: line for line in detail.lines}
    assert [by_name[n].days for n in ("Kasna Đorđević", "Druga", "Čeka")] == [9, 2, 12]
    assert by_name["Čeka"].delivered is None and by_name["Čeka"].postage is None and detail.total == 600
    pages = []
    assert export_claim_pdf(detail, tmp_path / "r.pdf", pages).read_bytes().startswith(b"%PDF")
    text = " ".join(p.text() for p in pages)
    assert "Reklamacija poštarine" in text and "600,00 RSD" in text and "Đorđević" in text and "111" in text
    other = _delivered(session, b, "Tuđa", 9)
    sh.set_courier_pays(session, [other.id])
    for wrong in ([first.id, other.id], []):
        with pytest.raises(ValidationError):
            claim_detail(session, wrong)


def test_claim_from_window(frame, session, two_companies, tmp_path, monkeypatch, previews, opened_files):
    from dnevnik.ui import dialogs, main_window

    s = _delivered(session, two_companies[0], "Kasna", 9)
    shown, target, names = [], tmp_path / "r.pdf", []
    monkeypatch.setattr(main_window, "show_errors", lambda p, errors: shown.append(errors))
    monkeypatch.setattr(dialogs, "offer_open", lambda *a, **k: None)
    monkeypatch.setattr(frame, "_need_selection", lambda: [s.id])
    monkeypatch.setattr(frame, "_ask_save_path", lambda wildcard, name: names.append(name) or target)
    assert frame.on_claim() is None and len(shown) == 1 and previews == []
    sh.set_courier_pays(session, [s.id])
    assert frame.on_claim() == target and target.is_file() and previews == [1]
    assert names[0].startswith("reklamacija_BEX_")


def test_chart_figures(session, two_companies):
    from dnevnik.services.stats import courier_comparison, monthly_series

    a, b = two_companies
    assert monthly_series(session, sh.ShipmentFilter()) == [] and courier_comparison(session, sh.ShipmentFilter(), 5) == []
    _delivered(session, a, "1", 9, date(2025, 1, 10))
    _delivered(session, a, "2", 1, date(2025, 11, 10))
    _delivered(session, a, "3", 1, date(2026, 1, 10), cod_amount="1.000,00")
    _delivered(session, b, "4", 9, date(2026, 1, 10), courier="City Express")
    sh.create_shipment(session, sh.ShipmentInput(  # još u roku: ne računa se u kašnjenje
        company_id=a.id, courier_id=list_couriers(session)[0].id, sent_date=date.today(), recipient_name="5",
        postage="100,00", picked_up=True))
    flt = sh.ShipmentFilter(company_id=a.id, date_to=date(2026, 2, 1))
    months = monthly_series(session, flt)
    assert len(months) == 12 and (months[0].year, months[0].month) == (2025, 2)  # najviše poslednjih 12
    assert [m.figures.count for m in months] == [0] * 9 + [1, 0, 1]
    assert months[-1].figures.postage_sender == 300 and months[-1].figures.cod_total == 1000
    bex = next(c for c in courier_comparison(session, flt, 5) if c.name == "BEX")
    assert (bex.count, bex.priced, bex.measured, bex.late, bex.average_postage) == (3, 3, 3, 1, 300)
    everyone = courier_comparison(session, sh.ShipmentFilter(), 5)
    assert sum(c.measured for c in everyone) == 4 and sum(c.count for c in everyone) == 5


def test_chart_with_only_zeros_and_empty(frame):
    import wx

    from dnevnik.ui.charts import Bar, BarChart

    for bars, horizontal in (([Bar("BEX", 0.0, "0%", "")], True), ([Bar("01/26", 0.0, "0,00 RSD", "")], False), ([], True)):
        chart = BarChart(frame, "Test", bars, horizontal)
        dc = wx.MemoryDC(wx.Bitmap(400, 200))
        chart.draw(wx.GraphicsContext.Create(dc), 400, 200)
        assert len(chart.areas) == len(bars)
        chart.Destroy()


def test_axis_ticks():
    from dnevnik.ui.charts import axis_ticks

    assert axis_ticks(1000) == [0, 500, 1000] and axis_ticks(0) == [0, 1]
    assert axis_ticks(5400)[-1] == 6000 and axis_ticks(0.3)[-1] >= 0.3


def test_charts_window(frame, db, session, two_companies, monkeypatch):
    import wx

    from dnevnik.ui import charts, widgets
    from dnevnik.ui.stats import StatisticsDialog

    a, _b = two_companies
    _delivered(session, a, "1", 9, date(2026, 1, 10))
    _delivered(session, a, "2", 1, date(2026, 3, 10), courier="City Express")
    opened = []
    monkeypatch.setattr(charts.ChartsDialog, "ShowModal", lambda self: opened.append(self.GetTitle()))
    stats = StatisticsDialog(frame, db, a.id, None)
    stats.on_charts()
    assert opened == ["Grafikoni — Firma A, Sve godine"]
    stats.Destroy()
    for area in (wx.Rect(0, 0, 1400, 900), wx.Rect(0, 0, 900, 450)):
        monkeypatch.setattr(widgets, "screen_area", lambda win, area=area: area)
        dlg = charts.ChartsDialog(frame, db, sh.ShipmentFilter(), "Sve")
        dlg.Layout()
        assert dlg.GetSize().width <= area.width and dlg.GetSize().height <= area.height
        inside = dlg.GetClientRect()
        for chart in dlg.charts:
            assert inside.Contains(chart.GetRect())
            size = chart.GetClientSize()
            bitmap = wx.Bitmap(size)
            dc = wx.MemoryDC(bitmap)
            chart.draw(wx.GraphicsContext.Create(dc), *size)
            dc.SelectObject(wx.NullBitmap)
            assert len(chart.areas) == len(chart.bars) > 0
        assert {b.label: b.text for b in dlg.charts[3].bars} == {"BEX": "100%", "City Express": "0%"}
        months = dlg.charts[0]
        first = months.areas[0]
        assert months.bar_at(wx.Point(first.x + 1, first.y + 1)) == 0 and months.bar_at(wx.Point(0, 0)) == -1
        months.hover(0)
        assert months.GetToolTipText().startswith("januar 2026.: 300,00 RSD")
        dlg.Destroy()
