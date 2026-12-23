"""Snimci ekrana za korisničko uputstvo (samo macOS, za razvoj).

Pravi privremenu bazu sa izmišljenim test podacima (nijedan stvaran primalac), otvara prozore programa i snima
**samo sadržaj prozora programa** (wx.ClientDC → slika) u `src/dnevnik/resources/uputstvo/slike/` — ne snima se
ekran, pa na slici ne može biti ništa drugo sa računara.

Pokretanje: PYTHONPATH=src .venv/bin/python packaging/snimci_uputstva.py
Snimci za englesko uputstvo (`…-en.png`, program na engleskom): ... packaging/snimci_uputstva.py --en
Samo dodatni snimci za README (`.github/slike/`): ... packaging/snimci_uputstva.py --samo-readme
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import wx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "dnevnik" / "resources" / "uputstvo" / "slike"
README_OUT = ROOT / ".github" / "slike"

TEST_PRIMAOCI = [
    ("Petar Petrović", "060 111 2233", "Bulevar oslobođenja 10", "Novi Sad", "Majica", "fizicko"),
    ("Jelena Jovanović", "064 222 3344", "Knez Mihailova 5", "Beograd", "Patike", "fizicko"),
    ("Primer Trgovina d.o.o.", "011 333 4455", "Industrijska 7", "Kragujevac", "Rezervni delovi", "pravno"),
    ("Marko Marković", "063 444 5566", "Cara Dušana 22", "Niš", "Knjige", "fizicko"),
    ("Ana Anić", "065 555 6677", "Vojvode Mišića 3", "Čačak", "Torba", "fizicko"),
    ("Nikola Nikolić", "062 666 7788", "Glavna 15", "Subotica", "Telefon maska", "fizicko"),
    ("Milica Milić", "061 777 8899", "Njegoševa 8", "Kraljevo", "Haljina", "fizicko"),
    ("Test Servis d.o.o.", "021 888 9900", "Futoška 40", "Novi Sad", "Alat", "pravno"),
]


def seed(db) -> dict:
    from dnevnik.db.models import DeliveryStatus, PostagePayer, RecipientKind
    from dnevnik.services.companies import CompanyInput, create_company
    from dnevnik.services.couriers import list_couriers
    from dnevnik.services.finance import DocumentInput, create_invoice
    from dnevnik.services.shipments import ShipmentInput, create_shipment

    today = date.today()
    with db.session() as s:
        firma = create_company(s, CompanyInput(name="Primer Prodavnica", city="Beograd"))
        create_company(s, CompanyInput(name="Druga Firma Test", city="Novi Sad"))
        couriers = {c.name: c.id for c in list_couriers(s)}
        from dnevnik.services import pricing
        for weight, price in (("2", "400"), ("5", "550"), ("10", "700")):
            pricing.create_item(s, couriers["City Express"], pricing.PriceItemInput(pricing.KIND_WEIGHT, weight=weight,
                                                                                    price=price))
        pricing.create_item(s, couriers["City Express"], pricing.PriceItemInput(pricing.KIND_SPECIAL,
                                                                                name="Putnička guma", price="900"))
        plan = [("City Express", "68800112345678"), ("BEX", "206897445"), ("Post Express", "PE123456789RS"),
                ("City Express", "68800287654321"), ("D Express", "CE0000172147"), ("City Express", "68800511223344"),
                ("BEX", "206897446"), ("AKS", "")]
        statuses = [(True, DeliveryStatus.DELIVERED), (True, DeliveryStatus.IN_TRANSIT), (False, DeliveryStatus.IN_TRANSIT),
                    (True, DeliveryStatus.DELIVERED), (True, DeliveryStatus.RETURNED), (False, DeliveryStatus.IN_TRANSIT),
                    (True, DeliveryStatus.PROBLEM), (True, DeliveryStatus.DELIVERED)]
        ids = []
        for i, ((name, phone, addr, city, art, kind), (courier, number), (picked, delivery)) in enumerate(
                zip(TEST_PRIMAOCI, plan, statuses)):
            pkg = {0: ("Pojedinačni paket", ["1,5"]), 1: ("Pojedinačni paket", ["2", "3,5"]),
                   3: ("Putnička guma", []), 5: ("Pojedinačni paket", ["0,8"])}.get(i, ("", []))
            sh = create_shipment(s, ShipmentInput(
                company_id=firma.id, courier_id=couriers[courier], sent_date=today - timedelta(days=7 - i),
                recipient_name=name, recipient_phone=phone, article=art, address=addr, city=city,
                recipient_kind=RecipientKind(kind),
                postage_payer=PostagePayer.SENDER if i % 3 else PostagePayer.RECIPIENT,
                postage="450,00" if i % 3 else "", cod_amount=f"{1500 + i * 350},00" if i % 2 == 0 else "",
                tracking_number=number, picked_up=picked, delivery_status=delivery,
                package_type=pkg[0], weights=pkg[1]))
            ids.append(sh.id)
        create_invoice(s, DocumentInput(company_id=firma.id, courier_id=couriers["City Express"], number="F-2026-101",
                                        doc_date=today, items=[(ids[5], "450,00")]))
        s.commit()
        return {"company": firma.id, "ids": ids}


def capture(window: wx.TopLevelWindow, name: str, folder: Path | None = None) -> None:
    """Snima samo unutrašnjost prozora programa (bez naslovne trake i bez ičeg drugog sa ekrana)."""
    # Pozadinu dijaloga macOS crta van prozora (ne vidi se u snimku), pa joj se zadaje boja eksplicitno.
    face = wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE)

    def paint_background(win: wx.Window) -> None:
        if isinstance(win, (wx.Dialog, wx.Panel)) and not win.InheritsBackgroundColour():
            win.SetBackgroundColour(face)
        for child in win.GetChildren():
            paint_background(child)

    if isinstance(window, wx.Dialog):
        paint_background(window)
        window.Refresh()
    window.Show()
    for _ in range(30):
        wx.Yield()
        wx.MilliSleep(30)
    # Delovi prozora: unutrašnjost i, kod glavnog prozora, donja traka (zbirovi, ukupna težina).
    parts = [window]
    status = window.GetStatusBar() if isinstance(window, wx.Frame) else None
    if status is not None and status.IsShown():
        parts.append(status)
    sizes = [p.GetClientSize() for p in parts]
    width, height = sizes[0].width, sum(s.height for s in sizes)
    # Snimak je providan tamo gde prozor nema svoju boju; stavlja se na boju pozadine prozora.
    bitmap = wx.Bitmap(width, height)
    memory = wx.MemoryDC(bitmap)
    memory.SetBackground(wx.Brush(wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE)))
    memory.Clear()
    y = 0
    for part, size in zip(parts, sizes):
        shot = wx.Bitmap(size.width, size.height, 32)
        shot.UseAlpha()
        shot_dc = wx.MemoryDC(shot)
        shot_dc.Blit(0, 0, size.width, size.height, wx.ClientDC(part), 0, 0)
        shot_dc.SelectObject(wx.NullBitmap)
        memory.DrawBitmap(shot, 0, y, True)
        y += size.height
    memory.SelectObject(wx.NullBitmap)
    target = (folder or OUT) / name
    bitmap.SaveFile(str(target), wx.BITMAP_TYPE_PNG)
    print("snimljeno:", name, width, "x", height, flush=True)


def seed_months(db, company_id: int) -> None:
    """Izmišljene pošiljke za poslednjih 8 meseci, samo za sliku prozora „Grafikoni“."""
    from dnevnik.db.models import DeliveryStatus, StatusChange
    from dnevnik.services import shipments as sh
    from dnevnik.services.couriers import list_couriers

    prices = {"City Express": 430, "BEX": 465, "Post Express": 410, "D Express": 480}
    counts = [5, 7, 6, 9, 8, 11, 10, 12]
    with db.session() as s:
        couriers = {c.name: c.id for c in list_couriers(s)}
        for month, count in enumerate(counts):
            sent = date.today() - timedelta(days=30 * (len(counts) - month))
            for i in range(count):
                name = list(prices)[(i + month) % 4 if i % 3 else 0]
                row = sh.create_shipment(s, sh.ShipmentInput(
                    company_id=company_id, courier_id=couriers[name], sent_date=sent, picked_up=True,
                    recipient_name=TEST_PRIMAOCI[i % 8][0], postage=f"{prices[name] + 40 * (i % 3)},00",
                    cod_amount=f"{1200 + 350 * (i % 5)},00" if i % 2 else ""))
                sh.set_delivery_status(s, [row.id], DeliveryStatus.DELIVERED)
                change = s.query(StatusChange).filter_by(shipment_id=row.id, new_value="isporucena").one()
                change.changed_at = datetime.combine(sent, datetime.min.time()) + timedelta(
                    days=8 if (i * 7 + month) % 9 == 0 else 2)
        s.commit()


def main() -> int:
    if sys.platform != "darwin":
        print("Skripta radi samo na macOS-u.")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["DNEVNIK_DATA_DIR"] = tempfile.mkdtemp(prefix="dnevnik-snimci-")
    from dnevnik import i18n

    english = "--en" in sys.argv
    if english:
        i18n.set_language(i18n.ENGLISH)  # pre uvoza ostalih modula (kao u programu)
    suffix = "-en" if english else ""
    from dnevnik.db.session import open_database
    from dnevnik.paths import database_path
    from dnevnik.ui.charts import ChartsDialog
    from dnevnik.ui.dialogs import ShipmentDialog
    from dnevnik.ui.main_window import MainFrame
    from dnevnik.ui.stats import StatisticsDialog
    from dnevnik.ui.status_check import StatusCheckDialog

    app = wx.App(False)
    app.SetAppearance(wx.App.Appearance.Light)  # svetao izgled, kao Windows
    db = open_database(database_path())
    data = seed(db)
    if "--samo-readme" in sys.argv:
        readme_shots(app, db, data, MainFrame)
        os._exit(0)

    if not english:
        image = wx.Image(str(ROOT / "src" / "dnevnik" / "resources" / "icon.png"))
        image.Rescale(144, 144, wx.IMAGE_QUALITY_HIGH).SaveFile(str(OUT / "ikona.png"), wx.BITMAP_TYPE_PNG)

    frame = MainFrame(db)
    frame.Maximize(False)
    frame.SetSize(frame.FromDIP(wx.Size(1250, 600)))
    frame.Centre()
    frame.reload_choices(select_company_id=data["company"])
    frame.refresh()
    capture(frame, f"glavni-prozor{suffix}.png")

    dlg = ShipmentDialog(frame, db, data["company"])
    dlg.courier.SetStringSelection("City Express")
    dlg._on_courier()
    dlg.recipient.ChangeValue("Petar Petrović")
    dlg.phone.SetValue("060 111 2233")
    dlg.address.SetValue("Bulevar oslobođenja 10")
    dlg.city.SetValue("Novi Sad")
    dlg.article.ChangeValue("Majica")
    dlg.package.SetStringSelection(i18n.tr("Pojedinačni paket"))
    dlg._on_package()
    for weight in ("1,5", "4"):
        dlg.weight.SetValue(weight)
        dlg.add_package()
    dlg.cod.SetValue("2.300,00")
    dlg.tracking.SetValue("12345678")
    capture(dlg, f"nova-posiljka{suffix}.png")
    dlg.Destroy()

    import dnevnik.ui.status_check as sc
    sc.copy_to_clipboard = lambda text: True  # snimak ne dira clipboard
    dlg = StatusCheckDialog(frame, db, data["ids"][:6])
    capture(dlg, f"provera-statusa{suffix}.png")
    dlg.Destroy()

    dlg = StatisticsDialog(frame, db, data["company"], None)
    capture(dlg, f"statistika{suffix}.png")
    seed_months(db, data["company"])
    charts = ChartsDialog(dlg, db, dlg.scope(), f"{dlg.company.GetStringSelection()}, {dlg.year.GetStringSelection()}")
    capture(charts, f"grafikoni{suffix}.png")
    charts.Destroy()
    dlg.Destroy()

    os._exit(0)


def readme_shots(app, db, data, MainFrame) -> None:
    """„O programu“ i glavni prozor u tamnom izgledu — samo za README na GitHub-u."""
    from dnevnik.ui.about import AboutDialog

    README_OUT.mkdir(parents=True, exist_ok=True)
    frame = MainFrame(db)
    frame.Maximize(False)
    frame.SetSize(frame.FromDIP(wx.Size(1250, 600)))
    frame.Centre()
    frame.reload_choices(select_company_id=data["company"])
    frame.refresh()
    frame.Show()
    dlg = AboutDialog(frame, db)
    capture(dlg, "o-programu.png", README_OUT)
    dlg.Destroy()
    app.SetAppearance(wx.App.Appearance.Dark)
    frame.Destroy()
    dark = MainFrame(db)
    dark.Maximize(False)
    dark.SetSize(dark.FromDIP(wx.Size(1250, 600)))
    dark.Centre()
    dark.reload_choices(select_company_id=data["company"])
    dark.refresh()
    capture(dark, "tamni-izgled.png", README_OUT)


if __name__ == "__main__":
    sys.exit(main())
