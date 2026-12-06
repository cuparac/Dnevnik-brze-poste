"""Snimci ekrana za korisničko uputstvo (samo macOS, za razvoj).

Pravi privremenu bazu sa izmišljenim test podacima (nijedan stvaran primalac), otvara prozore programa i snima
ih sistemskim alatom `screencapture` u `src/dnevnik/resources/uputstvo/slike/`.

Pokretanje: PYTHONPATH=src .venv/bin/python packaging/snimci_uputstva.py
Samo dodatni snimci za README (`.github/slike/`): ... packaging/snimci_uputstva.py --samo-readme
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from datetime import date, timedelta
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
        plan = [("City Express", "68800112345678"), ("BEX", "206897445"), ("Post Express", "PE123456789RS"),
                ("City Express", "68800287654321"), ("D Express", "CE0000172147"), ("City Express", "68800511223344"),
                ("BEX", "206897446"), ("AKS", "")]
        statuses = [(True, DeliveryStatus.DELIVERED), (True, DeliveryStatus.IN_TRANSIT), (False, DeliveryStatus.IN_TRANSIT),
                    (True, DeliveryStatus.DELIVERED), (True, DeliveryStatus.RETURNED), (False, DeliveryStatus.IN_TRANSIT),
                    (True, DeliveryStatus.PROBLEM), (True, DeliveryStatus.DELIVERED)]
        ids = []
        for i, ((name, phone, addr, city, art, kind), (courier, number), (picked, delivery)) in enumerate(
                zip(TEST_PRIMAOCI, plan, statuses)):
            sh = create_shipment(s, ShipmentInput(
                company_id=firma.id, courier_id=couriers[courier], sent_date=today - timedelta(days=7 - i),
                recipient_name=name, recipient_phone=phone, article=art, address=addr, city=city,
                recipient_kind=RecipientKind(kind),
                postage_payer=PostagePayer.SENDER if i % 3 else PostagePayer.RECIPIENT,
                postage="450,00" if i % 3 else "", cod_amount=f"{1500 + i * 350},00" if i % 2 == 0 else "",
                tracking_number=number, picked_up=picked, delivery_status=delivery))
            ids.append(sh.id)
        create_invoice(s, DocumentInput(company_id=firma.id, courier_id=couriers["City Express"], number="F-2026-101",
                                        doc_date=today, items=[(ids[5], "450,00")]))
        s.commit()
        return {"company": firma.id, "ids": ids}


def capture(window: wx.TopLevelWindow, name: str, folder: Path | None = None) -> None:
    window.Show()
    window.Raise()
    subprocess.run(["osascript", "-e", 'tell application "System Events" to set frontmost of '
                    f"(first process whose unix id is {os.getpid()}) to true"], capture_output=True)
    for _ in range(25):
        wx.Yield()
        wx.MilliSleep(40)
    r = window.GetScreenRect()
    target = (folder or OUT) / name
    subprocess.run(["screencapture", "-x", "-o", "-R", f"{r.x},{r.y},{r.width},{r.height}", str(target)], check=True)
    # Retina ekran snima u dvostrukoj rezoluciji; uputstvu je dovoljna obična (manji program).
    subprocess.run(["sips", "--resampleWidth", str(r.width), str(target)], capture_output=True, check=True)
    print("snimljeno:", name, r.width, "x", r.height)


def main() -> int:
    if sys.platform != "darwin":
        print("Skripta radi samo na macOS-u.")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["DNEVNIK_DATA_DIR"] = tempfile.mkdtemp(prefix="dnevnik-snimci-")
    from dnevnik.db.session import open_database
    from dnevnik.paths import database_path
    from dnevnik.ui.backup import BackupDialog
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

    image = wx.Image(str(ROOT / "src" / "dnevnik" / "resources" / "icon.png"))
    image.Rescale(144, 144, wx.IMAGE_QUALITY_HIGH).SaveFile(str(OUT / "ikona.png"), wx.BITMAP_TYPE_PNG)

    frame = MainFrame(db)
    frame.Maximize(False)
    frame.SetSize(frame.FromDIP(wx.Size(1250, 600)))
    frame.Centre()
    frame.reload_choices(select_company_id=data["company"])
    frame.refresh()
    capture(frame, "glavni-prozor.png")

    dlg = ShipmentDialog(frame, db, data["company"])
    dlg.recipient.ChangeValue("Petar Petrović")
    dlg.phone.SetValue("060 111 2233")
    dlg.address.SetValue("Bulevar oslobođenja 10")
    dlg.city.SetValue("Novi Sad")
    dlg.article.SetValue("Majica")
    dlg.postage.SetValue("450,00")
    dlg.cod.SetValue("2.300,00")
    dlg.tracking.SetValue("12345678")
    capture(dlg, "nova-posiljka.png")
    dlg.Destroy()

    import dnevnik.ui.status_check as sc
    sc.copy_to_clipboard = lambda text: True  # snimak ne dira clipboard
    dlg = StatusCheckDialog(frame, db, data["ids"][:6])
    capture(dlg, "provera-statusa.png")
    dlg.Destroy()

    dlg = StatisticsDialog(frame, db, data["company"], None)
    capture(dlg, "statistika.png")
    dlg.Destroy()

    dlg = BackupDialog(frame, db, frame.set_database)
    capture(dlg, "rezervne-kopije.png")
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
