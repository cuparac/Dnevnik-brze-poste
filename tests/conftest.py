from datetime import date

import pytest

from dnevnik.db.session import open_database
from dnevnik.services.companies import CompanyInput, create_company
from dnevnik.services.couriers import list_couriers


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
