"""Engleski jezik (1.2.0): potpunost prevoda, čuvanje izbora, nepromenjena baza i Excel fajlovi na oba jezika."""

import ast
import os
import re
import string
import subprocess
import sys
from pathlib import Path

import pytest

import dnevnik
from dnevnik import i18n
from dnevnik.lang_en import EN
from dnevnik.services import pricing
from dnevnik.services.settings import set_setting

SOURCE = Path(dnevnik.__file__).parent
SERBIAN_LETTERS = re.compile("[čćžšđČĆŽŠĐ]")


def _translated_literals():
    for path in sorted(SOURCE.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr" and node.args:
                first = node.args[0]
                if isinstance(first, ast.Constant):
                    yield path.name, node.lineno, first.value, len(node.args) - 1


def _fields(text):
    return sorted(str(name) + (f"!{conv}" if conv else "") + f":{spec}"
                  for _t, name, spec, conv in string.Formatter().parse(text) if name is not None)


def test_every_text_has_translation_with_same_fields():
    found = list(_translated_literals())
    assert len(found) > 900
    missing = [(f, n, t) for f, n, t, _a in found if t not in EN]
    assert missing == []
    for file, line, text, args in found:
        if args:
            assert _fields(text) == _fields(EN[text]), (file, line, text)
            assert len({f.split(":")[0].split("!")[0] for f in _fields(text)}) == args, (file, line, text)


def test_translations_are_english_and_used():
    used = {t for _f, _n, t, _a in _translated_literals()} | set(pricing._FIXED) | set(pricing._COLUMNS)
    used |= {"Izmena je sačuvana. Da bi se primenila, program treba ponovo da se pokrene.", "Pokreni ponovo",
             "Kasnije"}  # prevod preko i18n.english (pitanje na oba jezika)
    assert set(EN) - used == set()
    # dozvoljeno: samo naziv ustanove
    assert [t for t in EN.values() if SERBIAN_LETTERS.search(t.replace("Pošta Srbije", "").replace("brze pošte", ""))] == []


def test_default_is_serbian():
    assert i18n.language() == i18n.SERBIAN
    assert i18n.tr("Strana {0}", 3) == "Strana 3"


def test_saved_language(db, tmp_path):
    assert i18n.saved_language(tmp_path / "nema.sqlite3") == "sr"
    broken = tmp_path / "ostecena.sqlite3"
    broken.write_bytes(b"nije baza")
    assert i18n.saved_language(broken) == "sr"
    assert i18n.saved_language(db.path) == "sr"
    with db.session() as s:
        set_setting(s, i18n.LANGUAGE_SETTING, "en")
    assert i18n.saved_language(db.path) == "en"
    with db.session() as s:
        set_setting(s, i18n.LANGUAGE_SETTING, "de")
    assert i18n.saved_language(db.path) == "sr"


def _run(language: str, code: str, folder: Path) -> None:
    """Deo testa u posebnom procesu: jezik se postavlja pre učitavanja ostalih modula, kao u programu."""
    env = {**os.environ, "PYTHONPATH": str(SOURCE.parent), "PYTHONIOENCODING": "utf-8"}
    script = (f"import sys\nfrom pathlib import Path\nfrom dnevnik import i18n\ni18n.set_language({language!r})\n"
              "T = Path(sys.argv[1])\n"
              "from dnevnik.db.session import open_database\ndb = open_database(T / 'b.sqlite3')\n" + code)
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", script, str(folder)], env=env, capture_output=True,
                          text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr[-3000:]


SETUP = """
from decimal import Decimal
from dnevnik.services.companies import CompanyInput, create_company
from dnevnik.services.couriers import list_couriers
from dnevnik.services import pricing
with db.session() as s:
    if not s.query(__import__('dnevnik.db.models', fromlist=['Company']).Company).count():
        create_company(s, CompanyInput(name='Firma A'))
    cid = next(c.id for c in list_couriers(s) if c.name == 'City Express')
"""

WRITE = SETUP + """
from datetime import date
from dnevnik.db.models import Company, DeliveryStatus, PostagePayer, RecipientKind
from dnevnik.services.shipments import ShipmentFilter, ShipmentInput, create_shipment, list_rows, totals as compute_totals
from dnevnik.services import exports, importer
with db.session() as s:
    pricing.create_item(s, cid, pricing.PriceItemInput(pricing.KIND_WEIGHT, '', '2', '450'))
    pricing.create_item(s, cid, pricing.PriceItemInput(pricing.KIND_SPECIAL, pricing.display_kind('Putnička guma'), '', '900'))
    pricing.create_item(s, cid, pricing.PriceItemInput(pricing.KIND_SPECIAL, 'Moja stavka', '', '700'))
    names = sorted(i.name for i in pricing.list_items(s, cid) if i.name)
    assert names == ['Moja stavka', 'Putnička guma'], names  # u bazi uvek srpski naziv osnovne vrste
    pricing.export_template(s, T / 'cenovnik.xlsx')
    company = s.query(Company).one()
    create_shipment(s, ShipmentInput(company_id=company.id, courier_id=cid, sent_date=date(2026, 12, 5),
        recipient_name='Petar Petrović', recipient_kind=RecipientKind.COMPANY, postage_payer=PostagePayer.RECIPIENT,
        cod_amount='1500', picked_up=True, delivery_status=DeliveryStatus.RETURNED, package_type='Putnička guma'))
    rows, totals = list_rows(s, ShipmentFilter()), compute_totals(s, ShipmentFilter())
    info = exports.ReportInfo('Test', 'Firma A', '2026')
    exports.export_xlsx(rows, totals, info, T / 'izvoz.xlsx', [c.key for c in exports.REPORT_COLUMNS])
    exports.export_pdf(rows, totals, info, T / 'izvoz.pdf')
    importer.export_import_template(s, T / 'sablon.xlsx')
"""

READ = SETUP + """
from dnevnik.db.models import Company, DeliveryStatus, PostagePayer, RecipientKind
from dnevnik.services import importer
with db.session() as s:
    p = pricing.preview_price_list(s, T / 'cenovnik.xlsx')
    assert p.errors == []
    assert pricing.apply_price_list(s, p) == 3
    assert sorted(i.name for i in pricing.list_items(s, cid) if i.name) == ['Moja stavka', 'Putnička guma']
    assert pricing.price_for(s, cid, 'Putnička guma', None).price == 900
    r = importer.preview_import(s, T / 'izvoz.xlsx', s.query(Company).one().id)
    assert len(r.rows) == 1, r.rows
    row = r.rows[0]
    assert row.action == importer.ACTION_NEW, row.messages
    d = row.data
    assert (d.recipient_kind, d.postage_payer, d.delivery_status, d.picked_up) == (
        RecipientKind.COMPANY, PostagePayer.RECIPIENT, DeliveryStatus.RETURNED, True)
    assert d.recipient_name == 'Petar Petrović' and d.cod_amount
    assert set(importer._find_header(__import__('openpyxl').load_workbook(T / 'sablon.xlsx').worksheets[0])[1]) == {
        c.field for c in importer.IMPORT_COLUMNS}
"""


@pytest.mark.parametrize("written, read", [("en", "sr"), ("sr", "en"), ("en", "en")])
def test_excel_files_work_in_both_languages(tmp_path, written, read):
    _run(written, WRITE, tmp_path)
    for f in tmp_path.glob("b.sqlite3*"):
        f.unlink()  # uvoz u praznu bazu
    _run(read, READ, tmp_path)
    from openpyxl import load_workbook

    title = load_workbook(tmp_path / "cenovnik.xlsx").sheetnames[0]
    assert title == ("Price list" if written == "en" else "Cenovnik")


def test_register_templates_in_both_languages(tmp_path):
    code = """
from dnevnik.services import articles, recipient_import, tables
for module, name in ((articles, 'a'), (recipient_import, 'r')):
    for lang in ('sr', 'en'):
        f = T / f'{name}_{lang}.xlsx'
        if f.exists():
            m = tables.guess_mapping(tables.read_table(f).headers, module.FIELDS)
            assert list(m.values()) == list(range(len(module.FIELDS))), (f, m)
    module.export_template(T / f'{name}_{i18n.language()}.xlsx')
K = recipient_import.RecipientKind
assert [recipient_import._kind(t, '') for t in ('Pravno lice', 'Legal entity')] == [K.COMPANY] * 2
assert [recipient_import._kind(t, '123456789') for t in ('Fizičko lice', 'Individual')] == [K.PERSON] * 2
db.close()
"""
    for language in ("sr", "en", "sr", "en"):
        _run(language, code, tmp_path)


def test_day_label_in_english(tmp_path):
    _run("en", "from dnevnik.ui.updates import days_label\n"
               "assert [days_label(n) for n in (1, 3, 21)] == ['1 day', '3 days', '21 days']\n", tmp_path)


def test_program_window_in_english(tmp_path):
    """Glavni prozor i Podešavanja na engleskom (jezik iz baze, kao pri pokretanju programa)."""
    pytest.importorskip("wx")
    _run("en", """
import wx
app = wx.App(False)
from dnevnik.ui.main_window import MainFrame
from dnevnik.ui.settings import SettingsDialog
f = MainFrame(db)
menus = [f.GetMenuBar().GetMenuLabelText(i) for i in range(f.GetMenuBar().GetMenuCount())]
assert {'File', 'Shipments', 'Finance', 'Lists', 'View', 'Reports', 'Help'} <= set(menus), menus
assert 'All companies' in f.company_choice.GetStrings()
d = SettingsDialog(f, db)
assert d.GetTitle() == 'Settings'
d.Destroy()
f.Destroy()
""", tmp_path)


def test_manual_in_program_language(tmp_path):
    """F1 otvara englesko uputstvo, a svaka putanja „Menu → Item“ iz njega postoji u meniju programa."""
    pytest.importorskip("wx")
    _run("en", """
import html, re, wx
app = wx.App(False)
from dnevnik.paths import manual_path
from dnevnik.ui.main_window import MainFrame
f = MainFrame(db)
opened = []
f.launch_manual = lambda url: opened.append(url) or True
assert f.on_manual() and opened[0].endswith('/index-en.html')
assert manual_path('sr').name == 'index.html'
bar = f.GetMenuBar()
menus = {bar.GetMenuLabelText(i): [m.GetItemLabelText() for m in bar.GetMenu(i).GetMenuItems()]
         for i in range(bar.GetMenuCount())}
text = manual_path().read_text(encoding='utf-8')
paths = [html.unescape(m) for m in re.findall('<span class="meni">([^<]*→[^<]*)</span>', text)]
assert len(paths) > 20
for path in paths:
    menu, item = [part.strip() for part in path.split('→')]
    assert item in menus[menu], path
f.Destroy()
""", tmp_path)
    _run("sr", "from dnevnik.paths import manual_path\nassert manual_path().name == 'index.html'\n", tmp_path)


def test_manual_falls_back_to_serbian(tmp_path, monkeypatch):
    from dnevnik import paths

    monkeypatch.setattr(paths, "resource_dir", lambda: tmp_path)
    assert paths.manual_path("en").name == "index.html"
