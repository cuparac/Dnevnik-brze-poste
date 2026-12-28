"""1.2.12: primedbe vlasnika iz stvarnog rada (miš u predlozima, paketi, brži uvoz, redosled, donja traka, statusi)."""

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from dnevnik.db.models import Article, Shipment
from dnevnik.services import ValidationError, articles, monthly, pricing
from dnevnik.services import shipments as sh
from dnevnik.services.tables import Table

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
    rows = [Article(code="100", name="Guma 205/55", weight_g=9500), Article(code="101", name="Montaža gume"),
            Article(code="200", name="Ulje 4L", weight_g=4000)]
    session.add_all(rows)
    session.commit()
    return [a.id for a in rows]


@pytest.fixture
def prices(session, city_express):
    for kind, name, weight, price in ((pricing.KIND_WEIGHT, "", "5", "400"), (pricing.KIND_SPECIAL, "Putnička guma", "", "900")):
        pricing.create_item(session, city_express.id, pricing.PriceItemInput(kind, name, weight, price))


def _data(company, courier, **kw):
    return sh.ShipmentInput(**{"company_id": company.id, "courier_id": courier.id, "sent_date": None, "recipient_name": "Kupac",
                               "postage": "400", **kw})


# --- servis -------------------------------------------------------------------------------
def test_package_prices_and_articles_are_saved_and_copied(session, two_companies, city_express, prices):
    own = [None, Decimal("750.00")]
    result = pricing.price_for_packages(session, city_express.id, [2500, 12000], own)
    assert (result.price, result.message) == (Decimal("1150.00"), "zbir cena paketa (2)")
    assert pricing.price_for_packages(session, city_express.id, [2500, 12000]).price is None  # 12 kg nema u cenovniku
    s = sh.create_shipment(session, _data(
        two_companies[0], city_express, package_type=pricing.PACKAGE, weights=["2,5", "12", ""],
        package_prices=["", "750"], package_articles=[["Ulje"], ["Guma", "Filter"]]))
    assert (s.package_count, s.weight_g, s.package_weights) == (2, 14500, "2500;12000")
    copy = sh.copy_input(session, s.id)
    assert copy.package_prices == ["", "750,00"] and copy.package_articles == [["Ulje"], ["Guma", "Filter"]]
    assert copy.created_date is None
    packages = pricing.split_packages(s.package_weights, s.weight_g, s.package_details)
    assert packages[1] == pricing.Package(12000, Decimal("750"), ("Guma", "Filter"))
    assert pricing.article_summary(packages + packages[:1]) == "Ulje × 2, Guma, Filter"


@pytest.mark.parametrize("weights, prices_, text", [
    (["1", ""], ["", "300"], "2. paket"), (["1"], ["abc"], "neispravna cena"), (["1"], ["-5"], "neispravna cena")])
def test_bad_package_is_refused(session, two_companies, city_express, weights, prices_, text):
    with pytest.raises(ValidationError) as err:
        sh.create_shipment(session, _data(two_companies[0], city_express, package_type=pricing.PACKAGE, weights=weights,
                                          package_prices=prices_))
    assert text in str(err.value.errors)


def test_number_of_tyres_and_monthly_report(session, two_companies, city_express, prices):
    a, _b = two_companies
    assert pricing.price_for_count(session, city_express.id, "Putnička guma", 4).price == Decimal("3600.00")
    sh.create_shipment(session, _data(a, city_express, package_type="Putnička guma", package_count=4))
    sh.create_shipment(session, _data(a, city_express))  # bez vrste: računa se kao jedan paket
    with pytest.raises(ValidationError):
        sh.create_shipment(session, _data(a, city_express, package_type="Putnička guma", package_count=0))
    report = monthly.monthly_report(session, a.id, TODAY.year, TODAY.month)
    assert (report.total.count, report.total.packages, report.couriers[0][1].packages) == (2, 5, 5)


def test_entry_date_can_be_changed(session, two_companies, city_express):
    from dnevnik.services.finance import finance_history

    s = sh.create_shipment(session, _data(two_companies[0], city_express))
    before = s.created_at
    data = sh.shipment_to_input(session, s.id)
    data.created_date = TODAY - timedelta(days=3)
    sh.update_shipment(session, s.id, data)
    assert s.created_at == datetime.combine(TODAY - timedelta(days=3), before.time())
    assert finance_history(session, s.id)[0].field == "Datum unosa"
    data.created_date = TODAY + timedelta(days=1)
    with pytest.raises(ValidationError):
        sh.update_shipment(session, s.id, data)


def test_article_import_reads_the_base_once_and_reports_progress(session, db):
    from sqlalchemy import event

    rows = [[f"S{i}", f"Naziv {i}", "1,5"] for i in range(1200)]
    table = Table(["Šifra", "Naziv", "Težina"], rows, 1, "", list(range(2, 1202)))
    mapping = {"code": 0, "name": 1, "weight": 2}
    seen, queries = [], []
    preview = articles.preview_articles(session, table, mapping, lambda done, total: seen.append((done, total)))
    assert seen[-1] == (1199, 1200)
    seen.clear()
    event.listen(db.engine, "before_cursor_execute", lambda c, cur, sql, *a: queries.append(sql))
    assert articles.apply_articles(session, preview, lambda done, total: seen.append((done, total))) == (1200, 0)
    assert seen == [(250, 1200), (500, 1200), (750, 1200), (1000, 1200)]
    assert sum(q.startswith("SELECT") for q in queries) == 1
    rows[5][1] = "Novi naziv"
    assert articles.apply_articles(session, articles.preview_articles(session, table, mapping)) == (0, 1)


# --- prozori ------------------------------------------------------------------------------
def _click(popup, row):
    """Klik mišem na red liste, bez ranijeg izbora (kao na Windows-u, gde lista ne dobija fokus)."""
    import wx

    lb = popup.listbox
    lb.SetSelection(wx.NOT_FOUND)
    y = next(y for y in range(0, 400) if lb.HitTest(wx.Point(5, y)) == row)
    for kind in (wx.wxEVT_LEFT_DOWN, wx.wxEVT_LEFT_UP):
        event = wx.MouseEvent(kind)
        event.SetPosition(wx.Point(5, y + 2))
        event.SetEventObject(lb)
        lb.GetEventHandler().ProcessEvent(event)
    for _ in range(3):
        wx.Yield()


def test_suggestions_are_picked_with_the_mouse(frame, db, session, two_companies, items):
    from dnevnik.db.models import Recipient
    from dnevnik.ui.dialogs import ShipmentDialog

    session.add_all([Recipient(name="Ana Anić", phone="061111"), Recipient(name="Ana Banić", phone="062222")])
    session.commit()
    dlg = ShipmentDialog(frame, db, two_companies[0].id)
    dlg.recipient.SetValue("Ana")
    assert dlg.suggestions.is_shown()
    _click(dlg.suggestions, 1)
    assert dlg.recipient.GetValue() == "Ana Banić" and dlg.phone.GetValue() == "062222"
    assert not dlg.suggestions.is_shown()
    dlg.article.SetValue("ulje")
    _click(dlg.article_suggestions, 0)
    assert dlg.article.GetValue() == "Ulje 4L" and dlg.packages_g == [4000]  # jedan klik = jedan paket
    dlg.Destroy()


def test_edit_does_not_open_article_list(frame, db, session, two_companies, city_express, items):
    import wx

    from dnevnik.ui.dialogs import ShipmentDialog

    s = sh.create_shipment(session, _data(two_companies[0], city_express, article="guma", city="Beograd",
                                          package_type=pricing.PACKAGE, weights=["9"]))
    dlg = ShipmentDialog(frame, db, None, shipment_id=s.id, initial=sh.shipment_to_input(session, s.id))
    popup = dlg.article_suggestions
    assert not dlg.delivered.IsShown() and not dlg.delivered.calendar_button.IsShown()
    assert not popup.is_shown() and not dlg.place_suggestions.is_shown() and not dlg.is_dirty()
    popup.update()
    assert not popup.is_shown()
    assert not dlg._pick_exact_code()
    dlg.article.SetValue("gum")  # korisnik menja artikal: sada se nudi
    assert popup.is_shown() and popup.handle_key(wx.WXK_ESCAPE)
    dlg.pick_article(items[2])  # ispravka artikla jedinog paketa, a ne još jedan paket
    assert dlg.packages == [pricing.Package(4000, None, ("Ulje 4L",))] and dlg.article.GetValue() == "Ulje 4L"
    dlg.created.set_date(TODAY - timedelta(days=2))
    assert dlg.save()
    dlg.Destroy()
    session.expire_all()
    assert session.get(Shipment, s.id).created_at.date() == TODAY - timedelta(days=2)


def test_packages_in_the_form(frame, db, session, two_companies, city_express, items, prices, monkeypatch):
    import wx

    from dnevnik.ui import dialogs

    dlg = dialogs.ShipmentDialog(frame, db, two_companies[0].id)
    dlg.courier.SetStringSelection("City Express")
    dlg._on_courier()
    dlg.package.SetStringSelection("Pojedinačni paket")
    dlg._on_package()
    dlg.weight.SetValue("2")
    assert dlg.add_package() and dlg.postage.GetValue() == "400,00"
    dlg.weight.SetValue("20")
    assert dlg.price_suggested is None
    dlg.package_price.SetValue("1.500")  # nema u cenovniku: cena baš za taj paket
    assert dlg.add_package() and dlg.postage.GetValue() == "1.900,00" and dlg.package_price.GetValue() == ""

    def fill(package):
        assert package.weight.GetValue() == "2" and "400,00" in package.price_info.GetLabel()
        package.weight.SetValue("")
        package.pick_article(items[2])
        package.pick_article(items[0])
        assert package.weight.GetValue() == "13,5"  # zbir težina artikala
        package.article.ChangeValue("Poklon")
        package.price.SetValue("600")
        assert package.save()
        return wx.ID_OK

    monkeypatch.setattr(dialogs.PackageDialog, "ShowModal", fill)
    dlg.package_list.SetSelection(0)
    assert dlg.edit_package() and dlg.postage.GetValue() == "2.100,00"
    assert dlg.package_list.GetString(0) == "1. paket — 13,5 kg  ·  600,00 RSD  ·  Ulje 4L, Guma 205/55, Poklon"
    assert dlg.article.GetValue() == "Ulje 4L, Guma 205/55, Poklon"
    dlg.article.ChangeValue("Moj opis")
    dlg.remove_package()
    assert dlg.article.GetValue() == "Moj opis"  # korisnikov tekst se ne prepisuje
    dlg.package.SetStringSelection("Putnička guma")
    dlg._on_package()
    assert dlg.count.IsShown() and not dlg.packages_box.IsShown() and dlg.postage.GetValue() == "900,00"
    dlg.count.SetValue("4")
    assert dlg.postage.GetValue() == "3.600,00"
    dlg.postage.SetValue("3000")  # ukupna poštarina ručno
    dlg.recipient.ChangeValue("Kupac")
    assert dlg.save()
    s = session.get(Shipment, dlg.saved_id)
    assert (s.package_count, s.postage, s.package_details) == (4, Decimal("3000.00"), None)
    dlg.Destroy()


def test_sort_is_visible_and_status_bar_can_be_switched_off(frame, db, session, two_companies, city_express):
    from dnevnik.services.settings import get_setting
    from dnevnik.ui.main_window import STATUS_ALL
    from dnevnik.ui.shipment_table import COLUMNS

    sh.create_shipment(session, _data(two_companies[0], city_express))
    frame.refresh()
    col = [c.key for c in COLUMNS].index("postage")
    field = lambda i: frame.status.GetStatusText(i)  # noqa: E731
    frame.sort_by_column(col)
    assert frame.table.GetColLabelValue(col) == "▲ Poštarina" and frame.table.GetColLabelValue(0) == "Rb."
    frame.sort_by_column(col)
    assert frame.table.GetColLabelValue(col) == "▼ Poštarina"
    frame.reset_sort()
    assert frame.table.GetColLabelValue(col) == "Poštarina" and frame.table.GetColLabelValue(0) == "▼ Rb."
    assert not any("Baza" in field(i) or "Redosled" in field(i) for i in range(frame.status.GetFieldsCount()))
    frame.show_status_part("iznosi", False)
    assert field(1) == "" and field(0) == "Pošiljaka: 1"
    frame.show_status_part(STATUS_ALL, False)
    assert not frame.status.IsShown() and not frame.status_items["iznosi"].IsEnabled()
    with db.session() as s:
        assert get_setting(s, "donja_traka_skriveno") == "iznosi|sve"
    frame._restore_settings()
    assert not frame.status.IsShown()
    frame.show_status_part(STATUS_ALL, True)
    frame.show_status_part("iznosi", True)
    assert frame.status.IsShown() and "Poštarina" in field(1)


def test_read_all_statuses_shows_only_changes(frame, db, session, two_companies, city_express, monkeypatch):
    import wx

    from dnevnik.db.models import DeliveryStatus
    from dnevnik.services import cityexpress_api as ce
    from dnevnik.services.bulk_check import unfinished_ids
    from dnevnik.services.settings import set_setting
    from dnevnik.ui import bulk_check

    a, b = two_companies
    ids = [sh.create_shipment(session, _data(a, city_express, recipient_name=f"K{i}",
                                             tracking_number=f"6880011234567{i}")).id for i in range(4)]
    without = sh.create_shipment(session, _data(a, city_express, recipient_name="Bez broja")).id
    sh.create_shipment(session, _data(b, city_express))
    done = sh.create_shipment(session, _data(a, city_express, delivery_status=DeliveryStatus.DELIVERED)).id
    assert unfinished_ids(session, a.id) == [without, *reversed(ids)] and done not in unfinished_ids(session, None)
    set_setting(session, ce.KEY_SETTING, "kljuc")
    session.commit()

    class Now:  # nit se izvršava odmah
        def __init__(self, target, daemon):
            self.start = target

    monkeypatch.setattr(bulk_check.threading, "Thread", Now)
    monkeypatch.setattr(bulk_check.wx, "CallAfter", lambda call, *args: call(*args))

    def answer(access, number):
        if number.endswith("0"):
            return ce.Result((ce.Event(None, 40, "Isporučeno"),), False)
        if number.endswith("1"):
            return ce.Result((), False)  # bez promene
        raise ce.CityExpressError("Ne pronalazi pošiljku.")

    monkeypatch.setattr(bulk_check.scu, "courier_check", lambda name: answer)
    seen = []

    def modal(dlg):
        seen.append([dlg.list.GetItemText(r, 0) for r in range(dlg.list.GetItemCount())])
        seen.append((dlg.info.GetLabel(), dlg.skipped_info.GetLabel(), dlg.checked_rows()))
        assert dlg.save() == 1
        return wx.ID_CLOSE

    monkeypatch.setattr(bulk_check.BulkCheckDialog, "ShowModal", modal)
    frame.reload_choices(select_company_id=a.id)
    assert frame.on_read_statuses() == [ids[0]]
    assert seen[0] == ["K3", "K0"]  # jedna greška (ista se ne ponavlja) i jedna promena
    assert seen[1][0] == "Provereno: 4 od 4 | promenjeno: 1 | bez promene: 1 | grešaka: 2 | upisano: 0"
    assert seen[1][1] == "Bez provere: 1 — Pošiljka nema broj pošiljke." and seen[1][2] == [1]
    session.expire_all()
    assert session.get(Shipment, ids[0]).delivery_status == "isporucena"


def test_import_progress(frame):
    import wx

    from dnevnik.ui.import_preview import ImportProgress

    assert ImportProgress.text("Upisivanje", 3000, 12000) == "Upisivanje: 3000 od 12000 (25%)"
    loop = wx.GUIEventLoop()
    with wx.EventLoopActivator(loop):  # u programu petlja uvek radi
        with ImportProgress(frame, "Uvoz", "Upisivanje") as progress:
            progress(1, 10)
            assert progress.dialog is None  # kratak uvoz: bez prozora
            progress.started = progress.last = 0
            progress(5, 10)
            assert progress.dialog is not None and progress.dialog.GetValue() == 50
        assert progress.dialog is None
        loop.ProcessIdle()


def test_timer_stops_with_its_window(frame):
    import wx

    from dnevnik.ui.widgets import window_timer

    window = wx.Frame(frame)
    timer = window_timer(window, lambda: pytest.fail("prozor je zatvoren"))
    timer.StartOnce(10_000)
    window.Destroy()
    loop = wx.GUIEventLoop()
    with wx.EventLoopActivator(loop):
        loop.ProcessIdle()
    assert not timer.IsRunning()


def test_status_bar_order_and_choice_in_settings(frame, db, session, two_companies, city_express):
    import wx

    from dnevnik.ui.settings import SettingsDialog
    from dnevnik.ui.status_bar import STATUS_ALL, STATUS_KEYS, parse_order

    assert parse_order("") == STATUS_KEYS
    assert parse_order("kasni|nepoznato|kasni|broj") == ("kasni", "broj", "iznosi", "tezina")
    sh.create_shipment(session, _data(two_companies[0], city_express))
    frame.refresh()
    texts = lambda: [frame.status.GetStatusText(i) for i in range(len(STATUS_KEYS))]  # noqa: E731
    dlg = SettingsDialog(frame, db)
    dlg.select_page("status")
    parts = dlg.status_parts
    assert not dlg.is_dirty() and not parts.up.IsEnabled() and parts.down.IsEnabled()
    parts.list.SetSelection(3)
    parts.move(1)  # poslednji ne može niže
    assert parts.order == STATUS_KEYS
    for _ in range(3):
        parts.move(-1)
    parts.move(-1)
    assert parts.order == ("kasni", "broj", "iznosi", "tezina") and parts.list.GetSelection() == 0
    parts.list.Check(1, False)
    parts.list.Check(2, False)
    parts.move(1)  # kvačice putuju sa podatkom
    parts.move(-1)
    assert parts.hidden() == {"broj", "iznosi"} and dlg.is_dirty()
    assert texts()[0].startswith("Pošiljaka")  # do „Sačuvaj“ se ništa ne menja
    assert dlg.save() and not dlg.is_dirty()
    dlg.Destroy()
    frame._set_status("Kasni — isporuka: 1", 3)
    assert texts()[0].startswith("Kasni") and texts()[1:3] == ["", ""]
    frame._set_status("Broj pošiljke je kopiran.", 0)  # kratka poruka se vidi i kada je broj pošiljaka isključen
    assert texts()[1] == "Broj pošiljke je kopiran."
    frame.refresh()
    assert texts()[1] == ""
    frame.status_order = STATUS_KEYS
    frame._restore_settings()  # zapamćeno za sledeće pokretanje
    assert frame.status_order[0] == "kasni" and not frame.status_items["broj"].IsChecked()

    menu = frame.status_menu()  # desni klik na traku
    items = {i.GetItemLabelText(): i for i in menu.GetMenuItems()}
    assert items["Ukupna težina"].IsChecked() and not items["Broj pošiljaka"].IsChecked()
    event = wx.CommandEvent(wx.wxEVT_MENU, items["Broj pošiljaka"].GetId())
    event.SetInt(1)
    menu.ProcessEvent(event)
    assert texts()[1] == "Pošiljaka: 1"
    menu.Destroy()

    dlg = SettingsDialog(frame, db)
    dlg.status_parts.enabled.SetValue(False)
    dlg.status_parts._update()
    assert not dlg.status_parts.list.IsEnabled() and dlg.save() and not frame.status.IsShown()
    dlg.reset_defaults()
    assert dlg.save() and frame.status.IsShown() and frame.status_order == STATUS_KEYS and not frame.hidden_status
    assert STATUS_ALL not in frame.hidden_status
    dlg.Destroy()


def test_status_bar_drag_and_lock(frame, db, session, two_companies, city_express):
    import wx

    from dnevnik.services.settings import get_setting
    from dnevnik.ui.settings import SettingsDialog
    from dnevnik.ui.status_bar import STATUS_KEYS, STATUS_LOCK, STATUS_ORDER_SETTING

    sh.create_shipment(session, _data(two_companies[0], city_express))
    frame.SetSize(1250, 640)
    frame.refresh()
    frame._set_status("Ukupna težina: 2 kg", 2)
    drag, bar = frame.status_drag, frame.status

    def middle(key):
        rect = bar.GetFieldRect(frame.status_order.index(key))
        return rect.x + rect.width // 2

    def mouse(kind, x):
        event = wx.MouseEvent(kind)
        event.SetX(x)
        event.SetEventObject(bar)
        bar.ProcessEvent(event)

    shown = [k for i, k in enumerate(STATUS_KEYS) if bar.GetStatusText(i)]
    assert shown[0] == "broj" and shown[-1] == "tezina" and "kasni" not in shown  # prazno polje se preskače
    mouse(wx.wxEVT_LEFT_DOWN, middle("broj"))
    mouse(wx.wxEVT_MOTION, middle("broj") + 3)  # običan klik ništa ne pomera
    mouse(wx.wxEVT_LEFT_UP, middle("broj") + 3)
    assert frame.status_order == STATUS_KEYS and not bar.HasCapture()
    mouse(wx.wxEVT_LEFT_DOWN, middle("broj"))
    x = middle("iznosi") + 2
    mouse(wx.wxEVT_MOTION, x)
    moved = frame.status_order
    assert moved[:2] == ("iznosi", "broj")
    mouse(wx.wxEVT_MOTION, x)  # isti položaj miša: ne skače napred-nazad
    assert frame.status_order == moved
    with db.session() as s:
        assert not get_setting(s, STATUS_ORDER_SETTING, "")  # pamti se tek kad se pusti
    mouse(wx.wxEVT_LEFT_UP, x)
    with db.session() as s:
        assert get_setting(s, STATUS_ORDER_SETTING) == "|".join(moved)
    assert drag.begin(middle("tezina"))  # skroz levo, preko svih odjednom
    drag.drag(0)
    assert frame.status_order[0] == "tezina" and bar.GetStatusText(0).startswith("Ukupna")
    drag.cancel()  # prekinuto povlačenje vraća kako je bilo
    assert frame.status_order == moved and bar.GetStatusText(0).startswith("Poštarina")

    event = wx.CommandEvent(wx.wxEVT_MENU, frame.status_items[STATUS_LOCK].GetId())
    event.SetInt(1)
    frame.ProcessEvent(event)
    assert frame.status_locked and frame.status_items[STATUS_LOCK].IsChecked() and not drag.begin(middle("broj"))
    frame.status_locked = False
    frame._restore_settings()
    assert frame.status_locked  # zapamćeno
    dlg = SettingsDialog(frame, db)
    parts = dlg.status_parts
    assert parts.locked.GetValue() and not parts.down.IsEnabled() and not dlg.is_dirty()
    parts.locked.SetValue(False)
    parts._update()
    assert parts.down.IsEnabled() and dlg.is_dirty() and dlg.save() and not frame.status_locked
    dlg.Destroy()


def test_entry_order_arrow_on_row_number(frame, db, session, two_companies, city_express):
    """1.2.14: redosled po unosu je strelica na „Rb.“ (klik menja smer), a u donjoj traci ga nema."""
    from dnevnik.services.settings import set_setting
    from dnevnik.ui.settings import SettingsDialog
    from dnevnik.ui.shipment_table import COLUMNS

    for name in ("Prvi", "Drugi", "Treći"):
        data = _data(two_companies[0], city_express)
        data.recipient_name = name
        sh.create_shipment(session, data)
    frame.refresh()
    names = lambda: [r.recipient_name for r in frame.table.rows]  # noqa: E731
    label = frame.table.GetColLabelValue
    assert label(0) == "▼ Rb." and names() == ["Treći", "Drugi", "Prvi"]  # najnovije prvo
    frame._pressed_col, frame._col_moved = 0, False
    frame._finish_label_click()  # klik na naslov
    assert label(0) == "▲ Rb." and names() == ["Prvi", "Drugi", "Treći"]
    frame.sort_by_column([c.key for c in COLUMNS].index("recipient_name"))
    assert label(0) == "Rb." and names() == ["Drugi", "Prvi", "Treći"]
    frame.sort_by_column(0)  # povratak na redosled po unosu: opet od najnovije
    assert label(0) == "▼ Rb." and names()[0] == "Treći"
    # Podešavanje iz 1.2.12 / 1.2.13, dok je redosled bio u traci, ne smeta.
    with db.session() as s:
        set_setting(s, "donja_traka_skriveno", "redosled|tezina")
        set_setting(s, "donja_traka_redosled", "redosled|kasni|broj|iznosi|tezina")
    frame._restore_settings()
    assert frame.hidden_status == {"tezina"} and frame.status_order == ("kasni", "broj", "iznosi", "tezina")
    dlg = SettingsDialog(frame, db)
    assert not dlg.is_dirty()
    dlg.Destroy()
