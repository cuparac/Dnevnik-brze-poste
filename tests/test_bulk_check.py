"""1.2.8: zbirna provera statusa (bez prozora i mreže)."""

import pytest

from dnevnik.db.models import DeliveryStatus
from dnevnik.services import cityexpress_api as ce
from dnevnik.services import postexpress_api as pe
from dnevnik.services.bulk_check import Job, ask_all, proposal, skip_reason
from dnevnik.services.courier_api import CourierApiError
from dnevnik.services.status_check import CheckItem


def _item(courier="City Express", number="688 001/12345678", picked=False, status=DeliveryStatus.IN_TRANSIT):
    return CheckItem(1, None, "Primalac", courier, number, None, picked, status.value, (), 1)


def _run(errors, accesses=None, courier="City Express", stop_after_asks=None):
    asked, got = [], []
    jobs = [Job(i, _item(courier), (accesses or ["a"] * len(errors))[i]) for i in range(len(errors))]

    def ask(job):
        asked.append(job.index)
        if errors[job.index]:
            raise errors[job.index]
        return "ok"

    ask_all(jobs, ask, lambda: stop_after_asks is not None and len(asked) >= stop_after_asks,
            lambda job, result, error: got.append((job.index, result, error)))
    return asked, got


def test_unknown_numbers_do_not_stop_the_others():
    asked, got = _run([ce.CityExpressError("nema je")] * 4 + [None])
    assert asked == [0, 1, 2, 3, 4] and got[-1] == (4, "ok", None)


def test_bad_access_or_connection_is_not_repeated_but_other_company_is_asked():
    bad = ce.CityExpressError("ključ nije prihvaćen", stop_after=1)
    asked, got = _run([bad, None, None, None], accesses=["a", "a", "b", "a"])
    assert asked == [0, 2]
    assert [g[2] for g in got] == ["ključ nije prihvaćen", "ključ nije prihvaćen", None, "ključ nije prihvaćen"]


def test_same_refusal_three_times_stops_and_success_resets():
    def no(text="odbijeno"):
        return pe.PostExpressError(text, stop_after=3)

    assert _run([no(), no(), no(), None, None], courier="Post Express")[0] == [0, 1, 2]
    assert _run([no(), no(), None, no(), no(), None])[0] == [0, 1, 2, 3, 4, 5]
    assert _run([no(), no("drugo"), no(), no(), None])[0] == [0, 1, 2, 3, 4]


def test_unexpected_error_and_interrupt():
    asked, got = _run([KeyError("x"), None])
    assert asked == [0, 1] and "KeyError" in got[0][2]
    assert _run([None] * 5, stop_after_asks=2)[0] == [0, 1]


def test_errors_carry_the_right_stop_rule():
    from test_cityexpress_api import Opener
    from test_postexpress_api import _check

    def rule(code):
        with pytest.raises(CourierApiError) as info:
            ce.check("k", "688 001/12345678", opener=Opener(error_code=code))
        return info.value.stop_after

    assert rule(ce.ERROR_BAD_KEY) == 1 and rule(ce.ERROR_NOT_FOUND) == 0 and rule(ce.ERROR_BAD_ID) == 0
    with pytest.raises(CourierApiError) as info:
        ce.check("k", "688 001/12345678", opener=Opener(exc=ConnectionResetError()))
    assert info.value.stop_after == 1
    with pytest.raises(CourierApiError) as info:
        _check({"Rezultat": 1, "StrOut": None, "StrRezultat": None})
    assert info.value.stop_after == 3


def test_skip_reason_and_proposal():
    assert skip_reason(_item(), True, "k") is None
    assert "završena" in skip_reason(_item(status=DeliveryStatus.RETURNED), True, "k")
    assert "nema provere" in skip_reason(_item("BEX"), False, None)
    assert "nema broj" in skip_reason(_item(number=None), True, "k")
    assert "nije upisan" in skip_reason(_item(), True, None)
    delivered = ce.Result((ce.Event(None, 40, "Isporučeno"),), False)
    assert proposal(_item(), delivered) == (True, DeliveryStatus.DELIVERED)
    assert proposal(_item(picked=True, status=DeliveryStatus.DELIVERED), delivered) is None
    assert proposal(_item(), ce.Result((), False)) is None
    entered = ce.Result((ce.Event(None, 8, "Uneti podaci"),), False)
    assert proposal(_item(picked=True), entered) is None  # „preuzeto“ se ne skida
