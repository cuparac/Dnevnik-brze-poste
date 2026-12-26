"""1.2.11: praćenje reklamacija — zapis uz PDF, odgovor kurira, filteri, podsetnik i vraćanje poštarine."""

from datetime import date, timedelta

import pytest

from dnevnik.db.models import ClaimStatus, PostagePayer, Shipment
from dnevnik.services import ValidationError, claim, finance
from dnevnik.services import shipments as sh
from dnevnik.services.couriers import list_couriers

TODAY = date.today()
WAITING, APPROVED, REJECTED = ClaimStatus.WAITING, ClaimStatus.APPROVED, ClaimStatus.REJECTED


def _add(session, company, name, postage="300,00", payer=PostagePayer.SENDER, courier_pays=True):
    cid = next(c.id for c in list_couriers(session) if c.name == "BEX")
    s = sh.create_shipment(session, sh.ShipmentInput(
        company_id=company.id, courier_id=cid, sent_date=TODAY - timedelta(days=30), recipient_name=name,
        postage=postage, postage_payer=payer, picked_up=True))
    if courier_pays:
        sh.set_courier_pays(session, [s.id])
    return s


def _claim(session, *shipments, days=0):
    ids = [s.id for s in shipments]
    c = claim.create_claim(session, ids, claim.claim_detail(session, ids))
    c.claim_date = TODAY - timedelta(days=days)
    session.commit()
    return c


def _names(session, **flt):
    return sorted(r.recipient_name for r in sh.list_rows(session, sh.ShipmentFilter(**flt)))


# --- servis -------------------------------------------------------------------------------
def test_numbers_per_company_and_year(session, two_companies):
    a, b = two_companies
    first = _claim(session, _add(session, a, "1"))
    second = _claim(session, _add(session, a, "2"))
    assert (first.number, second.number) == (f"1/{TODAY.year}", f"2/{TODAY.year}")
    assert _claim(session, _add(session, b, "3")).number == f"1/{TODAY.year}"
    claim.delete_claim(session, first.id)
    assert claim.next_number(session, a.id, TODAY) == f"3/{TODAY.year}"
    assert claim.next_number(session, a.id, date(2020, 1, 1)) == "1/2020"


def test_answers_and_totals(session, two_companies):
    a, _b = two_companies
    s1, s2, s3, s4 = (_add(session, a, n) for n in ("1", "2", "3", "4"))
    c = _claim(session, s1, s2, s3, s4, days=10)
    assert claim.save_answer(session, c.id, [s1.id], APPROVED) == 1
    assert claim.save_answer(session, c.id, [s2.id], APPROVED, "100", TODAY - timedelta(days=2), "deo") == 1
    assert claim.save_answer(session, c.id, [s3.id], REJECTED) == 1
    row = claim.list_claims(session, a.id, c.claim_date.year)[0]
    assert (row.claimed, row.approved, row.rejected, row.waiting) == (1200, 400, 500, 300)
    assert row.claimed == row.approved + row.rejected + row.waiting and (row.count, row.waiting_count) == (4, 1)
    answers = {r.recipient_name: r for r in claim.claim_answers(session, c.id)}
    assert answers["1"].answer_date == TODAY and answers["2"].answer_date == TODAY - timedelta(days=2)
    assert answers["2"].note == "deo" and answers["3"].approved is None and answers["4"].answer_date is None
    claim.save_answer(session, c.id, [s2.id], APPROVED, "150")  # ispravka iznosa ne menja datum odgovora
    assert claim.claim_answers(session, c.id)[1].answer_date == TODAY - timedelta(days=2)
    claim.save_answer(session, c.id, [s1.id], WAITING)
    again = claim.claim_answers(session, c.id)[0]
    assert (again.status, again.approved, again.answer_date) == (WAITING, None, None)
    history = [h for h in finance.finance_history(session, s2.id) if h.field == "Reklamacija"]
    assert len(history) == 3 and "Priznata, 150,00 RSD" in history[0].new_value
    assert claim.list_claims(session, a.id, 2020) == []


def test_wrong_answers_change_nothing(session, two_companies):
    a, _b = two_companies
    known = _add(session, a, "Poznat")
    unknown = _add(session, a, "Bez iznosa", postage="", payer=PostagePayer.RECIPIENT)
    c = _claim(session, known, unknown, days=5)
    both = [known.id, unknown.id]
    for args, text in (((both, APPROVED), "Bez iznosa"), (([known.id], APPROVED, "301"), "veći od traženog"),
                       (([known.id], APPROVED, "0"), "veći od nule"), (([known.id], APPROVED, "x"), "neispravan"),
                       (([known.id], REJECTED, "", TODAY + timedelta(days=1)), "budućnosti"),
                       (([known.id], REJECTED, "", TODAY - timedelta(days=6)), "pre datuma reklamacije"),
                       (([], APPROVED), "Označite")):
        with pytest.raises(ValidationError) as err:
            claim.save_answer(session, c.id, *args)
        assert text in err.value.errors[0], args
    assert {r.status for r in claim.claim_answers(session, c.id)} == {WAITING}
    assert claim.save_answer(session, c.id, [unknown.id], APPROVED, "250") == 1


def test_filters_reminder_and_second_claim(session, two_companies):
    a, b = two_companies
    new, old, fresh, mine = (_add(session, a, n) for n in ("nova", "stara", "sveža", "moja"))
    sender = _add(session, a, "pošiljalac", courier_pays=False)
    other = _add(session, b, "tuđa")
    late = _claim(session, old, mine, days=16)
    _claim(session, fresh, days=15)
    _claim(session, other, days=40)
    assert _names(session, claim=sh.NOT_CLAIMED) == ["nova"]
    assert _names(session, claim=WAITING.value, company_id=a.id) == ["moja", "stara", "sveža"]
    assert _names(session, claim=sh.CLAIM_LATE, company_id=a.id) == ["moja", "stara"]
    assert (claim.late_claims(session, a.id), claim.late_claims(session, None)) == (1, 2)
    sh.save_claim_limit(session, 20)
    assert (sh.claim_limit(session), claim.late_claims(session, a.id)) == (20, 0)
    claim.save_answer(session, late.id, [old.id, mine.id], REJECTED)
    assert _names(session, claim=REJECTED.value) == ["moja", "stara"]
    assert "Odbijena" in claim.already_claimed(session, [old.id, new.id])[0]
    _claim(session, old)  # nova reklamacija: važi poslednji odgovor
    rows = {r.recipient_name: r.claim_status for r in sh.list_rows(session, sh.ShipmentFilter(), "claim_status")}
    assert rows["stara"] == "ceka" and rows["moja"] == "odbijena" and rows["pošiljalac"] is None
    assert sh.totals(session, sh.ShipmentFilter(claim=sh.NOT_CLAIMED)).count == 1 and sender.id


def test_claimed_shipment_is_not_deleted(session, two_companies):
    s = _add(session, two_companies[0], "U reklamaciji")
    c = _claim(session, s)
    with pytest.raises(ValidationError) as err:
        sh.delete_shipments(session, [s.id])
    assert "U reklamaciji" in err.value.errors[0]
    claim.delete_claim(session, c.id)
    assert sh.delete_shipments(session, [s.id]) == 1
    assert finance.finance_history(session, s.id)[0].new_value == "obrisano"


def test_postage_returns_to_previous_payer(session, two_companies):
    a, _b = two_companies
    sender, recipient = _add(session, a, "p"), _add(session, a, "r", payer=PostagePayer.RECIPIENT)
    direct = sh.create_shipment(session, sh.ShipmentInput(
        company_id=a.id, courier_id=sender.courier_id, sent_date=TODAY, recipient_name="odmah kurir",
        postage_payer=PostagePayer.COURIER))
    ids = [sender.id, recipient.id, direct.id]
    assert claim.courier_paid(session, ids) == ids
    assert sh.return_postage(session, ids) == (2, ["odmah kurir"])
    assert [session.get(Shipment, i).postage_payer for i in ids] == ["posiljalac", "primalac", "kurir"]
    assert sender.invoice_status == "nije_fakturisano" and recipient.invoice_status is None
    assert sh.return_postage(session, ids[:2]) == (0, [])


def test_saved_claim_pdf_and_report(session, two_companies, tmp_path):
    from dnevnik.services.exports import COLUMN_BY_KEY, export_claim_pdf

    s = _add(session, two_companies[0], "Đorđe")
    c = _claim(session, s, days=3)
    s.postage = 999  # iznos u reklamaciji ostaje onaj koji je tražen
    session.commit()
    detail, pages = claim.saved_detail(session, c.id), []
    export_claim_pdf(detail, tmp_path / "r.pdf", pages)
    text = " ".join(p.text() for p in pages)
    assert c.number in text and "300,00 RSD" in text and f"{c.claim_date:%d.%m.%Y.}" in text
    assert detail.lines[0].days == 27  # do dana reklamacije
    row = sh.list_rows(session, sh.ShipmentFilter())[0]
    assert COLUMN_BY_KEY["claim_status"].text(row) == "Čeka odgovor"


# --- prozori ------------------------------------------------------------------------------
@pytest.fixture
def frame(wx_app, db, session, two_companies):
    from dnevnik.ui.main_window import MainFrame

    window = MainFrame(db)
    window.Show()
    yield window
    window.Destroy()


@pytest.fixture
def answers(monkeypatch):
    """Odgovori na pitanja Da/Ne i prikazane greške."""
    from dnevnik.ui import dialogs, main_window

    state = {"reply": True, "asked": [], "errors": []}

    def confirm(parent, message, title=""):
        state["asked"].append(message)
        return state["reply"]

    for module in (dialogs, main_window):
        monkeypatch.setattr(module, "confirm", confirm)
        monkeypatch.setattr(module, "show_errors", lambda parent, errs: state["errors"].append(errs))
    monkeypatch.setattr(dialogs, "offer_open", lambda *a, **k: None)
    return state


def test_claim_is_recorded_when_confirmed(frame, session, two_companies, tmp_path, monkeypatch, answers):
    from dnevnik.ui import preview

    s = _add(session, two_companies[0], "Kasna")
    monkeypatch.setattr(frame, "_need_selection", lambda: [s.id])
    monkeypatch.setattr(frame, "_ask_save_path", lambda wildcard, name: tmp_path / name)
    monkeypatch.setattr(preview, "show_modal", lambda dlg: None)  # pregled zatvoren bez čuvanja i štampe
    answers["reply"] = False
    assert frame.on_claim() is None and claim.list_claims(session) == []
    answers["reply"] = True
    assert frame.on_claim() is None and len(claim.list_claims(session)) == 1
    assert len(answers["asked"]) == 2 and "Zapisati reklamaciju" in answers["asked"][1]
    answers["asked"].clear()
    monkeypatch.setattr(preview, "show_modal", lambda dlg: dlg.save(dlg))
    answers["reply"] = False
    assert frame.on_claim() is None and "Čeka odgovor" in answers["asked"][0]
    answers["reply"] = True
    path = frame.on_claim()
    session.expire_all()
    assert path.is_file() and path.name == f"reklamacija_BEX_2_{TODAY.year}.pdf"
    assert len(claim.list_claims(session)) == 2 and frame.table.rows[0].claim_status == "ceka"


def test_answer_window(frame, db, session, two_companies, answers):
    from dnevnik.ui.claims import ClaimAnswerDialog, ClaimsDialog

    a, _b = two_companies
    shipments = [_add(session, a, n) for n in ("1", "2", "3")]
    c = _claim(session, *shipments, days=4)
    dlg = ClaimAnswerDialog(frame, db, c.id)
    assert len(dlg.selected()) == 3 and not dlg.amount.IsEnabled() and dlg.day.IsEnabled()
    dlg.select([0])
    assert dlg.amount.IsEnabled()
    dlg.amount.SetValue("9999")
    assert not dlg.save() and len(answers["errors"]) == 1
    dlg.day.ChangeValue("99.99.")
    assert not dlg.save() and answers["errors"][1][0].startswith("Datum odgovora")
    dlg.day.set_date(None)
    dlg.amount.SetValue("100,00")
    assert dlg.save() and dlg.changed and answers["asked"] == []
    assert len(dlg.selected()) == 2 and dlg.list.GetItemText(0, 4) == "100,00"  # označene su preostale
    dlg.select([1])
    dlg.status.SetSelection(list(ClaimStatus).index(REJECTED))
    dlg.update_fields()
    assert dlg.save() and len(answers["asked"]) == 1
    answers["reply"] = False
    assert dlg.save() and len(answers["asked"]) == 2
    dlg.select([])
    assert not dlg.save_button.IsEnabled()
    dlg.Destroy()
    session.expire_all()
    assert [s.postage_payer for s in shipments] == ["kurir", "posiljalac", "kurir"]

    lst = ClaimsDialog(frame, db, None, None)
    assert not any(b.IsEnabled() for b in lst.actions)
    assert [lst.list.GetItemText(0, i) for i in (4, 5, 6, 7, 8)] == ["3", "900,00", "100,00", "800,00", "0,00"]
    lst.list.Select(0)
    lst.update_buttons()
    assert all(b.IsEnabled() for b in lst.actions)
    lst.on_delete()
    assert lst.rows  # odgovor je „Ne“
    answers["reply"] = True
    lst.on_delete()
    assert lst.rows == [] and lst.changed
    lst.Destroy()


def test_main_window_filter_status_bar_and_settings(frame, db, session, two_companies):
    from dnevnik.ui.main_window import CLAIM_CHOICES
    from dnevnik.ui.settings import SettingsDialog

    a, _b = two_companies
    s = _add(session, a, "čeka")
    _add(session, a, "nova")
    _claim(session, s, days=16)
    frame.refresh()
    assert "odgovor na reklamaciju: 1" in frame.status.GetStatusText(3)
    names = [n for n, _f in sh.PRESET_VIEWS]
    for view, expected in (("Za reklamaciju", ["nova"]), ("Reklamacije bez odgovora", ["čeka"])):
        frame.apply_view(names.index(view))
        assert [r.recipient_name for r in frame.table.rows] == expected
    flt = frame.current_filter()
    frame.reset_filters()
    assert frame.claim_choice.GetSelection() == 0 and len(frame.table.rows) == 2
    frame.show_filter(flt)
    assert CLAIM_CHOICES[frame.claim_choice.GetSelection()][1] == sh.CLAIM_LATE
    dlg = SettingsDialog(frame, db)
    assert dlg.claim_days.GetValue() == 15
    dlg.claim_days.SetValue(30)
    assert dlg.apply() if hasattr(dlg, "apply") else dlg.save()
    dlg.Destroy()
    assert sh.claim_limit(session) == 30 and "reklamaciju" not in frame.status.GetStatusText(3)
