"""1.2.2: šta kasni, predaja kuriru, prepoznavanje kurira po broju."""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from dnevnik.db.models import DeliveryStatus, RecipientKind, Shipment, StatusChange
from dnevnik.services import ValidationError, handover
from dnevnik.services import shipments as sh
from dnevnik.services.couriers import list_couriers
from dnevnik.services.finance import DocumentInput, create_payout
from dnevnik.services.tracking import recognize_courier

TODAY = date.today()


def _courier(session, name):
    return next(c for c in list_couriers(session, only_active=False) if c.name == name)


def _make(session, company, name, days_ago=None, status=DeliveryStatus.IN_TRANSIT, cod="", courier="BEX", **extra):
    """`days_ago`: pre koliko dana je kurir preuzeo (None = još čeka)."""
    return sh.create_shipment(session, sh.ShipmentInput(
        company_id=company.id, courier_id=_courier(session, courier).id, recipient_name=name, postage="300,00",
        cod_amount=cod, picked_up=days_ago is not None, delivery_status=status,
        sent_date=None if days_ago is None else TODAY - timedelta(days=days_ago), **extra))


def _names(session, **flt):
    return sorted(r.recipient_name for r in sh.list_rows(session, sh.ShipmentFilter(**flt)))


def test_late_delivery(session, two_companies):
    a, b = two_companies
    _make(session, a, "na dan roka", 5)
    _make(session, a, "kasni", 6)
    _make(session, a, "problem", 30, DeliveryStatus.PROBLEM)
    _make(session, a, "isporučena", 30, DeliveryStatus.DELIVERED)
    _make(session, a, "vraćena", 30, DeliveryStatus.RETURNED)
    _make(session, a, "čeka kurira")
    _make(session, b, "druga firma", 9)
    deleted = _make(session, a, "obrisana", 9)
    sh.delete_shipments(session, [deleted.id])
    assert _names(session, delivery=sh.LATE) == ["druga firma", "kasni", "problem"]
    assert _names(session, delivery=sh.LATE, company_id=a.id, late_days=10) == ["problem"]
    assert sh.late_counts(session, None) == (3, 0) and sh.late_counts(session, a.id) == (2, 0)


def test_late_cod_counts_from_delivery_day(session, two_companies):
    a, _b = two_companies
    _make(session, a, "uvezena isporučena", 15, DeliveryStatus.DELIVERED, "1.000,00")  # nema istorije: datum slanja
    _make(session, a, "bez otkupa", 40, DeliveryStatus.DELIVERED)
    _make(session, a, "na putu", 40, cod="1.000,00")
    fresh = _make(session, a, "juče isporučena", 40, cod="1.000,00")
    old = _make(session, a, "davno isporučena", 40, cod="1.000,00")
    paid = _make(session, a, "isplaćena", 40, DeliveryStatus.DELIVERED, "1.000,00")
    partial = _make(session, a, "delimično", 40, DeliveryStatus.DELIVERED, "1.000,00")
    sh.set_delivery_status(session, [fresh.id, old.id], DeliveryStatus.DELIVERED)
    for shipment, days in ((fresh, 1), (old, 15)):
        change = session.scalar(select(StatusChange).where(StatusChange.shipment_id == shipment.id))
        change.changed_at = datetime.now() - timedelta(days=days)
    session.commit()
    for shipment, amount in ((paid, "1.000,00"), (partial, "400,00")):
        create_payout(session, DocumentInput(company_id=a.id, courier_id=shipment.courier_id, number="",
                                             doc_date=TODAY, items=[(shipment.id, amount)]))
    late = ["davno isporučena", "delimično", "uvezena isporučena"]
    assert _names(session, cod_paid=sh.COD_LATE) == late
    assert _names(session, cod_paid=sh.COD_LATE, cod_late_days=20) == ["delimično"]
    assert sh.totals(session, sh.ShipmentFilter(cod_paid=sh.COD_LATE)).count == 3
    assert sh.late_counts(session, a.id) == (1, 3)


def test_late_limits_setting(session):
    assert sh.late_limits(session) == (5, 14)
    sh.save_late_limits(session, 3, 30)
    assert sh.late_limits(session) == (3, 30)
    sh.set_setting(session, sh.LATE_DAYS_SETTING, "nije broj")
    assert sh.late_limits(session) == (5, 30)


def test_recognize_courier(session):
    couriers = [(c.id, c.name, c.prefixes, c.number_format, c.example) for c in list_couriers(session)]
    names = {c[0]: c[1] for c in couriers}

    def name(text):
        return names.get(recognize_courier(couriers, text))

    assert name("68800112345678") == name("688 002/12345678") == "City Express"
    assert name("PE123456789RS") == name("pe 987654321 rs") == "Post Express"
    for text in ("", None, "6880011234567", "688001", "68899912345678", "PE123", "PETAR", "206897445", "KS-A7F93KD1"):
        assert name(text) is None, text
    assert recognize_courier(couriers + [(99, "Isti", ["PE"], None, "PE000000000RS")], "PE123456789RS") is None


@pytest.fixture
def pdf_texts(monkeypatch):
    """Tekstovi koji ulaze u PDF kroz Paragraph (PDF je komprimovan, pa se iz samog fajla ne čitaju)."""
    import reportlab.platypus as platypus

    texts = []

    class Recorder(platypus.Paragraph):
        def __init__(self, text, *args, **kwargs):
            texts.append(text)
            super().__init__(text, *args, **kwargs)

    monkeypatch.setattr(platypus, "Paragraph", Recorder)
    return texts


def test_handover_marks_and_prints(session, two_companies, tmp_path, pdf_texts):
    from dnevnik.services.exports import export_handover_pdf

    a, b = two_companies
    first = _make(session, a, "Đorđe Šćepanović", cod="1.500,00", address="Žička 5", city="Čačak",
                  tracking_number="206897445", recipient_kind=RecipientKind.PERSON,
                  package_type="Pojedinačni paket", weights=["2,5", "1"])
    second = _make(session, a, "Ana <b>", cod="500,00")
    other = _make(session, a, "Drugi kurir", courier="AKS")
    _make(session, b, "Druga firma")
    _make(session, a, "Već preuzeta", 1)
    bex, aks = _courier(session, "BEX").id, _courier(session, "AKS").id
    assert handover.waiting_counts(session) == {(a.id, bex): 2, (a.id, aks): 1, (b.id, bex): 1}
    lines = handover.waiting_lines(session, a.id, bex)
    assert [line.id for line in lines] == [first.id, second.id]
    assert (lines[0].packages, lines[0].weight_g, lines[1].packages) == (2, 3500, None)
    with pytest.raises(ValidationError):
        handover.handover_detail(session, [first.id, other.id])
    with pytest.raises(ValidationError):
        handover.handover_detail(session, [])

    detail = handover.handover_detail(session, [first.id, second.id])
    assert export_handover_pdf(detail, tmp_path / "p.pdf").read_bytes().startswith(b"%PDF")
    text = "\n".join(pdf_texts)
    for part in ("Đorđe Šćepanović", "Ana &lt;b&gt;", "206897445", "Žička 5, Čačak", "Firma A", "PIB: 123456789", "BEX",
                 "2.000,00 RSD", "3,5 kg", "za 1 od 2"):
        assert part in text, part

    assert handover.hand_over(session, [first.id, second.id]) == 2
    shipment = session.get(Shipment, first.id)
    assert shipment.picked_up and shipment.sent_date == TODAY
    assert sh.status_history(session, first.id)[0].source == "Predaja kuriru"
    assert handover.waiting_lines(session, a.id, bex) == []


def test_handover_pdf_many_pages(session, two_companies, tmp_path):
    import re

    from dnevnik.services.exports import export_handover_pdf

    ids = [_make(session, two_companies[0], f"Primalac {i}").id for i in range(120)]
    path = export_handover_pdf(handover.handover_detail(session, ids), tmp_path / "p.pdf")
    assert len(re.findall(rb"/Type /Page\b", path.read_bytes())) >= 3


# --- prozori ----------------------------------------------------------------------------
wx = pytest.importorskip("wx")


@pytest.fixture(scope="module")
def app():
    app = wx.App(False)
    yield app


@pytest.fixture
def frame(app, db):
    from dnevnik.ui.main_window import MainFrame

    f = MainFrame(db)
    f.Show()
    yield f
    f.Destroy()


def test_late_views_and_status_bar(frame, db):
    from dnevnik.services.companies import CompanyInput, create_company
    from dnevnik.ui.settings import SettingsDialog

    with db.session() as s:
        a = create_company(s, CompanyInput(name="Kasni A"))
        b = create_company(s, CompanyInput(name="Uredna B"))
        _make(s, a, "Kasni", 8)
        _make(s, a, "Otkup", 30, DeliveryStatus.DELIVERED, "900,00")
        _make(s, b, "Nova", 1)
        a_id, b_id = a.id, b.id
    frame.after_change([])
    assert frame.status.GetStatusText(3) == "Kasni — isporuka: 1, otkup: 1"
    assert frame.status.GetStatusText(4).startswith("Baza:")
    names = [n for n, _f in sh.PRESET_VIEWS]
    for view, expected in (("Kasne sa isporukom", "Kasni"), ("Otkup kasni", "Otkup")):
        frame.apply_view(names.index(view))
        assert [r.recipient_name for r in frame.table.rows] == [expected]
        assert frame.view_choice.GetStringSelection() == view
        frame._on_status_filter()
        assert frame.view_choice.GetStringSelection() == view
    frame.reset_filters()
    frame.reload_choices(select_company_id=b_id)
    frame.refresh()
    assert frame.status.GetStatusText(3) == ""
    frame.reload_choices(select_company_id=a_id)

    dlg = SettingsDialog(frame, db)
    assert (dlg.late_days.GetValue(), dlg.cod_late_days.GetValue()) == (5, 14)
    dlg.late_days.SetValue(10)
    assert dlg.is_dirty()
    dlg.on_save()
    dlg.Destroy()
    assert frame.status.GetStatusText(3) == "Kasni — otkup: 1"
    dlg = SettingsDialog(frame, db)
    dlg.reset_defaults()
    assert dlg.late_days.GetValue() == 5
    dlg.Destroy()


def test_handover_dialog(frame, db, monkeypatch, tmp_path, opened_files):
    from dnevnik.services.companies import CompanyInput, create_company
    from dnevnik.ui import dialogs
    from dnevnik.ui.handover import HandoverDialog

    shown = []
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: shown.append(text) or wx.YES)
    assert frame.on_handover() == [] and "Nema pošiljaka" in shown.pop()
    with db.session() as s:
        a = create_company(s, CompanyInput(name="Firma P"))
        ids = [_make(s, a, name, cod="100,00").id for name in ("Ana", "Bojan", "Vera")]
        aks = _make(s, a, "Goran", courier="AKS").id
        aks_courier = _courier(s, "AKS").id
    frame.after_change([])
    dlg = HandoverDialog(frame, db, None, aks_courier)
    assert dlg.courier.GetStringSelection() == "AKS (1)" and dlg.checked_ids() == [aks]
    dlg.courier.SetStringSelection("BEX (3)")
    dlg._load_lines()
    assert dlg.checked_ids() == ids and "Označeno 3 od 3" in dlg.info.GetLabel()
    dlg.check_all(False)
    assert dlg.checked_ids() == [] and not dlg.hand_btn.IsEnabled() and not dlg.pdf_btn.IsEnabled()
    dlg.list.CheckItem(0, True)
    dlg.list.CheckItem(2, True)
    dlg._update()
    assert "Označeno 2 od 3" in dlg.info.GetLabel() and "200,00" in dlg.info.GetLabel()

    # Odustajanje: ništa se ne menja
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: False)
    assert dlg.on_hand_over() == 0 and len(dlg.lines) == 3
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: True)
    target = tmp_path / "spisak.pdf"
    asked = []
    monkeypatch.setattr(dlg, "ask_path", lambda name: asked.append(name) or target)
    assert dlg.on_hand_over() == 2
    assert target.stat().st_size > 1000 and opened_files == [str(target)]
    assert asked[0].startswith("predaja_") and asked[0].endswith("_BEX.pdf")
    assert dlg.handed_ids == [ids[0], ids[2]] and dlg.courier.GetStringSelection() == "BEX (1)"
    # Spisak napravljen unapred: posle predaje se ne nudi ponovo
    assert dlg.on_pdf(dlg.checked_ids()) and len(asked) == 2
    assert dlg.on_hand_over() == 1 and len(asked) == 2
    assert dlg.courier.GetStringSelection() == "AKS (1)"
    assert dlg.on_hand_over() == 1
    assert dlg.lines == [] and not dlg.hand_btn.IsEnabled() and "Nema pošiljaka" in dlg.info.GetLabel()
    dlg.Destroy()


def test_form_suggests_courier_by_number(frame, db):
    from dnevnik.services.companies import CompanyInput, create_company
    from dnevnik.ui.dialogs import ShipmentDialog

    with db.session() as s:
        create_company(s, CompanyInput(name="Firma B"))
    frame.after_change([])
    dlg = ShipmentDialog(frame, db, None)
    dlg.courier.SetStringSelection("BEX")
    dlg._on_courier()
    dlg.tracking.SetValue("206897445")
    assert not dlg.courier_btn.IsShown()
    dlg.tracking.SetValue("688 002/12345678")
    assert dlg.courier_btn.IsShown() and dlg.courier_btn.GetLabel() == "Kurir: City Express?"
    assert dlg.courier.GetStringSelection() == "BEX"  # samo predlog
    dlg.use_suggested_courier()
    assert dlg.courier.GetStringSelection() == "City Express" and not dlg.courier_btn.IsShown()
    assert (dlg.prefix.GetStringSelection(), dlg.tracking.GetValue()) == ("688002", "12345678")
    assert dlg.tracking_number() == "68800212345678"
    dlg.tracking.SetValue("PE123456789RS")
    dlg.use_suggested_courier()
    assert dlg.courier.GetStringSelection() == "Post Express" and dlg.tracking_number() == "PE123456789RS"
    dlg.Destroy()
