from datetime import date

import pytest

from dnevnik.db.session import open_database
from dnevnik.services.companies import CompanyInput, create_company
from dnevnik.services.couriers import list_couriers


@pytest.fixture(autouse=True)
def no_unexpected_message_box(monkeypatch):
    """Prava poruka (wx.MessageBox) u testu čeka klik i na CI-ju zaustavlja build zauvek.

    Zato neočekivana poruka obara test sa porukom; testovi koji očekuju poruke koriste `no_dialogs` ili svoju
    zamenu za wx.MessageBox (ona važi jer se postavlja posle ove).
    """
    try:
        import wx
    except ImportError:
        return

    def fail(message, caption="", *args, **kwargs):
        raise AssertionError(f"Neočekivan prozor sa porukom u testu: {caption}: {message}")

    monkeypatch.setattr(wx, "MessageBox", fail)


@pytest.fixture(autouse=True)
def release_closed_windows():
    """Destroy() prozor oslobađa tek u petlji programa, koje u testovima nema. Bez ovoga se zatvoreni prozori
    gomilaju u istom procesu, dok Windows ne ostane bez resursa („invalid icon“, build 1.2.10)."""
    yield
    import sys

    wx = sys.modules.get("wx")
    if wx and wx.GetApp():
        loop = wx.GUIEventLoop()
        with wx.EventLoopActivator(loop):
            loop.ProcessIdle()


@pytest.fixture(scope="module")
def wx_app():
    """wx.App živi duže od pojedinačnog testa, da bi zatvoreni prozori mogli da se oslobode."""
    import wx

    yield wx.App.Get() or wx.App(False)


@pytest.fixture
def db(tmp_path):
    database = open_database(tmp_path / "data" / "dnevnik.sqlite3")
    yield database
    database.close()


@pytest.fixture
def session(db):
    with db.session() as s:
        yield s


@pytest.fixture
def two_companies(session):
    a = create_company(session, CompanyInput(name="Firma A", pib="123456789"))
    b = create_company(session, CompanyInput(name="Firma B"))
    return a, b


@pytest.fixture
def city_express(session):
    return next(c for c in list_couriers(session) if c.name == "City Express")


@pytest.fixture
def today():
    return date(2026, 12, 5)


@pytest.fixture(autouse=True)
def opened_files(monkeypatch):
    """Testovi nikad ne otvaraju napravljene fajlove u spoljnim programima; otvaranja se samo pamte."""
    from dnevnik.ui import dialogs

    opened = []
    monkeypatch.setattr(dialogs, "open_file", lambda path: opened.append(path) or True)
    return opened


@pytest.fixture(autouse=True)
def previews(monkeypatch):
    """Pregled PDF-a (modalan prozor) u testovima: pamti se, a „korisnik“ odmah klikne „Sačuvaj PDF…“."""
    from dnevnik.ui import preview

    shown = []
    monkeypatch.setattr(preview, "show_modal", lambda dlg: shown.append(len(dlg.pages)) or dlg.save(dlg))
    return shown
