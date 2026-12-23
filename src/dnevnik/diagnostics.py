"""Tehnička provera (FAZA 0) za stvarni računar, npr. Windows 10 32-bit.

Radi nad POSEBNOM test bazom u izabranom folderu (korisnička baza se ne dira).
Generisani zapisi postoje samo u toj test bazi i služe za merenje opterećenja.
Rezultat: `dijagnostika.txt` + PDF, Excel, rezervna kopija i snimak prozora u istom folderu.
"""

from __future__ import annotations

import ctypes
import os
import platform
import sqlite3
import struct
import sysconfig
import sys
import time
import traceback
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

N_SHIPMENTS = 50_000
PDF_ROWS = 2_000


class Report:
    def __init__(self, folder: Path):
        self.folder = folder
        self.lines: list[str] = []
        self.failed = 0

    def info(self, text: str) -> None:
        self.lines.append(text)

    def step(self, name: str, func):
        t0 = time.perf_counter()
        try:
            detail = func()
        except Exception:  # noqa: BLE001 - beležimo svaku grešku u izveštaj
            self.failed += 1
            self.lines.append(f"[GREŠKA] {name} ({time.perf_counter() - t0:.2f} s)")
            self.lines.extend("    " + ln for ln in traceback.format_exc().splitlines())
            return None
        self.lines.append(f"[OK]     {name} ({time.perf_counter() - t0:.2f} s){' — ' + detail if detail else ''}")
        return detail

    def write(self) -> Path:
        path = self.folder / "dijagnostika.txt"
        summary = "SVE PROVERE SU PROŠLE" if self.failed == 0 else f"NEUSPEŠNIH PROVERA: {self.failed}"
        path.write_text("\n".join(self.lines + ["", f"REZULTAT: {summary}", ""]), encoding="utf-8")
        return path


def _peak_memory_mb() -> str:
    try:
        if sys.platform == "win32":
            class PMC(ctypes.Structure):
                _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            kernel32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
            # Tipovi moraju biti zadati: na 64-bitnom Windows-u HANDLE je 64-bitni.
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
            psapi.GetProcessMemoryInfo.restype = ctypes.c_int
            if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return "nepoznato"
            return f"{pmc.PeakWorkingSetSize / 1024 / 1024:.0f} MB"
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return f"{peak / 1024 / 1024 if sys.platform == 'darwin' else peak / 1024:.0f} MB"
    except Exception:  # noqa: BLE001
        return "nepoznato"


def _cpu_features() -> str:
    """Skup instrukcija procesora (Windows); bitno za starije procesore bez SSE4.2."""
    if sys.platform != "win32":
        return "nije dostupno na ovom sistemu"
    if sysconfig.get_platform() == "win-arm64":
        return "ARM64 procesor (SSE/AVX se odnose samo na x86 procesore)"
    try:
        present = ctypes.windll.kernel32.IsProcessorFeaturePresent
        names = [("SSE2", 10), ("SSE3", 13), ("SSE4.1", 37), ("SSE4.2", 38), ("AVX", 39), ("AVX2", 40)]
        return ", ".join(f"{name} {'da' if present(code) else 'ne'}" for name, code in names)
    except Exception as err:  # noqa: BLE001 - samo informacija
        return f"nepoznato ({err})"


def check_no_numpy() -> str:
    """U zapakovanom programu numpy ne sme da postoji (vidi excludes u DnevnikBrzePoste.spec)."""
    import importlib.util

    if not getattr(sys, "frozen", False):
        return "preskočeno (program nije zapakovan)"
    if importlib.util.find_spec("numpy") is not None:
        raise AssertionError("numpy je ušao u paket; na procesorima bez SSE4.2 program se ne pokreće")
    return "numpy nije u paketu"


def check_https_certificates() -> str:
    """Provera ažuriranja ide preko HTTPS-a: program mora imati korenske sertifikate (bez mreže)."""
    from dnevnik.services.updates import certifi_file, certificate_count

    bundle = certifi_file()
    if bundle is None:
        raise AssertionError("lista sertifikata (certifi) nije u programu — na Windows-u bez svih korenskih "
                             "sertifikata „Proveri ažuriranja“ ne bi mogao da se poveže")
    count = certificate_count()
    if count == 0:
        raise AssertionError("nema korenskih sertifikata — „Proveri ažuriranja“ ne bi mogao da se poveže")
    return f"korenskih sertifikata: {count} (sistem + certifi)"


def check_manual() -> str:
    """Korisničko uputstvo (Pomoć → Korisničko uputstvo) mora biti u programu, sa slikama, na oba jezika."""
    import re

    from dnevnik import i18n
    from dnevnik.paths import manual_path

    pages = [manual_path(i18n.SERBIAN), manual_path(i18n.ENGLISH)]
    images = set()
    for path in pages:
        if not path.is_file():
            raise AssertionError(f"uputstvo nije u programu: {path}")
        found = re.findall(r'src="([^"]+)"', path.read_text(encoding="utf-8"))
        missing = [src for src in found if not (path.parent / src).is_file()]
        if missing:
            raise AssertionError("nedostaju slike uputstva: " + ", ".join(missing))
        images.update(found)
    if pages[0] == pages[1]:
        raise AssertionError("englesko uputstvo nije u programu")
    # Pomoć → Izmene po verzijama: spisak izmena mora biti u programu i počinjati trenutnom verzijom.
    from dnevnik import __version__
    from dnevnik.paths import changelog_path
    from dnevnik.services.changes import all_changes_text

    changes = changelog_path()
    if not changes.is_file():
        raise AssertionError(f"spisak izmena nije u programu: {changes}")
    if not all_changes_text(changes.read_text(encoding="utf-8")).startswith(f"Verzija {__version__}"):
        raise AssertionError(f"spisak izmena ne počinje verzijom {__version__}")
    return f"uputstvo (srpski i engleski) i {len(images)} slika, spisak izmena"



# Mali stari Excel fajl (.xls, Excel 97–2003; isti kao tests/fixtures/artikli-knjigovodstvo.xls), sažet zlib-om:
# proverava da zapakovan program čita .xls pri uvozu artikala i primalaca (biblioteka xlrd).
_XLS_SAMPLE = (
    "eNrtWEtoVGcU/v77mDxMJpM0VlSwF/H9qCY21o2OttSA1aARUaRQ7zi3ZUwyE6Yx0FlYW81SEFwpbgQRurHtwhdW0J0LIaILQRES"
    "XboqVHShGb9z5t4xiS4MtEHlnuE//znnP6///u+5Pdw8cuavOaOYBBtgY6xch8Q4mWGpi5gU2F4uCxnVtSzlGD4oqKvlQCZcXG28"
    "VSNjKOM9Cgt/OjeIgUcs36EfXYV84E0jfKU5+EZyWE9scJqSJGZrVi2K9yv+RPEfqvm34o0qOaZ4PXVHzF4Mp7uWrQtn8R5rvrYl"
    "IX4vqc19lbRhJm7KLP7luKnouthUzPm972fDPKcBZ8Fx6wzyQdHvHUErB/AsnpY94N9opV73Yvn0yg0ofz5RXvMW+QnLAQ6jvE8n"
    "+BAacMGRFgfdhYz/Ai0mSa6BZQHMTq7CHH6Cjx66KaKADAJSrZ5HeQmDlJRQoT3q5HGA9I+USkuWlgOkfJnn3ZlGmH0mhx/ox6e2"
    "z3qA2j3oJd0EdPml3KDXXyzkSoOFrM9df0uQ/dzrC4rBDJguBh6gU484wCE6ytOMqX8d5H1adx7s87321R2rOjq87ra1NtBT6GPz"
    "ppVtX86C+ZamjTQq0Ex60M+oFcn+kC+yzmoPAun+rt4Dgdexe81q74ut9XII6aaVmrBpNepibiDOsgNCN+uSTvFYevH7P3e2Zban"
    "v1fJYT2oKsfZQhkBlPGrWNA4ichfBS9Ti+WKf1Ovc5Weo7iVC5H1ou0zQ2LzEdU5qq2LGGeNwt304nH0EtJDT3Zcnjf0OL2U9PnO"
    "0VLr+XvpM5jP4zVLe/kdwQqzwpw6KXAlHdUm3PoeKp79xjZYa6XCvpXDM7sJL1GvZLNi0bC0dxM1LNWQb1Lhou9X4SxydpWzyTlV"
    "ziHnVjmXXCKMY0+Kc43Z2xonofhck2QqdrZGqAm92BpBRqliIREeJMWi/SAYQXw7k3wfsupV1qy9FS+O9qGuylkT2sZHcDTCMyPW"
    "VnsUwX1L9q5GSCre8lmUvau+Z4S+3apvYyXIiW/JztVv07KRlyurBRfl4/Koeg31iCGGGGKIIYYYYpgGkAuf3ERsfXYgvPRAr2Ly"
    "v85LlrH4b5KPFrr58irwGefhG763Bvjy+nlK8+dTuCbyZd7RJvq/UGA3oxf57sxoHj1Tnr98Dpnx/Xlnw9R/t4SmGn9sKnn+z/Ff"
    "AaQZCBI="
)


def check_xls_import(folder: Path) -> str:
    """Uvoz šifarnika: čitanje .xls drugog programa i prepoznavanje kolona (šifra, naziv, težina)."""
    import base64
    import zlib

    from dnevnik.services import articles
    from dnevnik.services.tables import guess_mapping, read_table

    path = folder / "dijagnostika-artikli.xls"
    path.write_bytes(zlib.decompress(base64.b64decode(_XLS_SAMPLE)))
    table = read_table(path)
    mapping = guess_mapping(table.headers, articles.FIELDS)
    if mapping != {"code": 1, "name": 2, "weight": 4} or table.rows[1][1:3] != ["A-17", "Kočione pločice prednje"]:
        raise AssertionError(f"neočekivan sadržaj: {table.headers} {mapping}")
    return f"{len(table.rows)} artikla, kolone prepoznate"

def _system_info(report: Report) -> None:
    from dnevnik import __version__

    report.info(f"Dnevnik brze pošte {__version__} — tehnička provera, {datetime.now():%d.%m.%Y. %H:%M:%S}")
    report.info(f"Operativni sistem: {platform.platform()} | {platform.version()}")
    if sys.platform == "win32":
        arch = os.environ.get("PROCESSOR_ARCHITECTURE", "?")
        wow = os.environ.get("PROCESSOR_ARCHITEW6432")
        os_bits = "64-bitni Windows" if wow or arch.upper() in ("AMD64", "ARM64") else "32-bitni Windows"
        report.info(f"Windows arhitektura: PROCESSOR_ARCHITECTURE={arch}, "
                    f"PROCESSOR_ARCHITEW6432={wow or '(nema)'} => {os_bits}")
    report.info(f"Procesor (machine): {platform.machine()}")
    report.info(f"Procesor (mogućnosti): {_cpu_features()}")
    report.info(f"Python: {sys.version.split()[0]}, proces je {struct.calcsize('P') * 8}-bitni")
    report.info(f"Zapakovano (PyInstaller): {'da' if getattr(sys, 'frozen', False) else 'ne'} | "
                f"program za: {sysconfig.get_platform()}")
    from dnevnik.services.updates import is_installed

    report.info(f"Način rada: {'instaliran (Windows instalacija)' if is_installed() else 'portable / bez instalacije'}"
                f" | {sys.executable}")
    # Biblioteke tek posle podataka o sistemu: ako neka padne pri učitavanju, podaci o sistemu ostaju u izveštaju.
    import openpyxl
    import reportlab
    import sqlalchemy
    import wx

    report.info(f"wxPython {wx.version()} | SQLite {sqlite3.sqlite_version} | SQLAlchemy {sqlalchemy.__version__}"
                f" | openpyxl {openpyxl.__version__} | ReportLab {reportlab.Version}")
    report.info("")


def run_diagnostics(folder: Path, n_shipments: int = N_SHIPMENTS) -> int:
    """Tehnička provera; `n_shipments` test pošiljaka (podrazumevano 50.000, za veliku bazu npr. 200.000)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    report = Report(folder)
    state: dict = {}
    try:
        _system_info(report)
    except Exception:  # noqa: BLE001
        report.failed += 1
        report.info("[GREŠKA] Podaci o sistemu:\n" + traceback.format_exc())

    from dnevnik.db.models import Shipment
    from dnevnik.db.session import open_database
    from dnevnik.services.backup import create_backup, integrity_ok
    from dnevnik.services.companies import CompanyInput, create_company
    from dnevnik.services.couriers import list_couriers
    from dnevnik.services.exports import ReportInfo, export_pdf, export_xlsx
    from dnevnik.services.pdf_preview import render
    from dnevnik.services.shipments import ShipmentFilter, list_rows, totals

    db_path = folder / "dijagnostika.sqlite3"
    for leftover in (db_path,):
        leftover.unlink(missing_ok=True)

    def open_db():
        state["db"] = open_database(db_path)
        return f"{db_path}"

    def seed():
        db = state["db"]
        with db.session() as s:
            a = create_company(s, CompanyInput(name="Dijagnostika Šumadija d.o.o."))
            b = create_company(s, CompanyInput(name="Dijagnostika Đerdap d.o.o."))
            courier_ids = [c.id for c in list_couriers(s)]
            def make(i):
                return {"company_id": a.id if i % 2 else b.id, "courier_id": courier_ids[i % len(courier_ids)],
                        "created_at": datetime(2026, 1, 1, 8, 0), "sent_date": date(2024 + i % 3, 1 + i % 12, 1 + i % 28),
                        "recipient_name": f"Čedomir Žarković {i}", "recipient_phone": f"06{i:08d}", "article": "Paket",
                        "postage_payer": "posiljalac" if i % 3 else "primalac", "postage": Decimal("350.00"),
                        "cod_amount": Decimal("1250.50") if i % 2 else Decimal("0.00"),
                        "tracking_number": f"688 00{1 + i % 5}/{i:08d}", "picked_up": bool(i % 2),
                        "delivery_status": "u_transportu", "is_deleted": False}

            for start in range(0, n_shipments, 5_000):  # u delovima, da memorija ostane mala
                s.execute(Shipment.__table__.insert(), [make(i) for i in range(start, min(start + 5_000, n_shipments))])
            s.commit()
            state["company_a"] = a.id
        return f"{n_shipments} test zapisa"

    def load_all():
        with state["db"].session() as s:
            state["rows"] = list_rows(s, ShipmentFilter())
            state["totals"] = totals(s, ShipmentFilter())
        t = state["totals"]
        assert len(state["rows"]) == n_shipments
        return f"{len(state['rows'])} redova, poštarina pošiljaoca {t.postage_sender}, otkup {t.cod_total}"

    def filter_search():
        with state["db"].session() as s:
            f = list_rows(s, ShipmentFilter(company_id=state["company_a"], year=2025))
            found = list_rows(s, ShipmentFilter(search="00012345"))
        assert 0 < len(f) < n_shipments and len(found) == 1
        return f"filter firma+godina: {len(f)} redova; pretraga po broju: {len(found)}"

    info = ReportInfo(title="Pregled pošiljaka — dijagnostika", company_label="Sve firme", period_label="Sve godine")

    def pdf():
        pages: list = []
        path = export_pdf(state["rows"][:PDF_ROWS], state["totals"], info, folder / "dijagnostika.pdf", pages=pages)
        image = render(pages[0], 1.5)  # pregled pre čuvanja (1.2.9): crtanje strane u zapakovanom programu
        if len(image.getcolors(image.width * image.height)) < 10:
            raise RuntimeError("Pregled PDF-a je prazan.")
        return f"{PDF_ROWS} redova, {path.stat().st_size // 1024} KB -> {path.name}"

    def xlsx():
        path = export_xlsx(state["rows"], state["totals"], info, folder / "dijagnostika.xlsx")
        return f"{n_shipments} redova, {path.stat().st_size // 1024} KB -> {path.name}"

    def backup():
        state["db"].engine.dispose()
        path = create_backup(db_path, folder)
        assert integrity_ok(path)
        return path.name

    def gui():
        return _gui_check(state["db"], folder)

    def startup():
        return check_startup(db_path, folder)

    report.step("Paket bez numpy (stariji procesori)", check_no_numpy)
    report.step("HTTPS sertifikati (provera ažuriranja)", check_https_certificates)
    report.step("Korisničko uputstvo", check_manual)
    report.step("Kreiranje SQLite baze i migracija", open_db)
    if "db" in state:
        report.step("Upis test zapisa (opterećenje)", seed)
        report.step("Učitavanje svih pošiljaka i zbirova", load_all)
        report.step("Filter po firmi i godini, pretraga", filter_search)
        if "rows" in state:
            report.step("PDF izveštaj (ReportLab)", pdf)
            report.step("Excel izvoz (openpyxl)", xlsx)
        report.step("Uvoz artikala iz .xls (xlrd)", lambda: check_xls_import(folder))
        report.step("Rezervna kopija i provera integriteta", backup)
        report.step("Glavni prozor (wxPython) sa svim zapisima", gui)
        state["db"].close()
        report.step("Pokretanje programa do glavnog prozora (3 puta)", startup)
    report.info("")
    report.info(f"Najveća upotreba memorije: {_peak_memory_mb()}")
    path = report.write()
    return 0 if report.failed == 0 and path.is_file() else 1


STARTUP_RUNS = 3
STARTUP_PHASES = (("wx", "wxPython"), ("kod", "kod programa"), ("baza", "baza"), ("prozor", "glavni prozor"),
                  ("prikazan", "prikazan"))


def startup_command(measure_file: Path, db_path: Path) -> tuple[list[str], dict]:
    """Komanda koja pokreće ovaj isti program (zapakovan .exe/.app ili izvorni kod) u režimu merenja."""
    env = dict(os.environ)
    # Kao novo pokretanje kod korisnika: program od jednog fajla se raspakuje iznova (bez ovoga bi novi proces
    # koristio već raspakovan folder ovog procesa, pa merenje ne bi uključilo raspakivanje).
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    for key in [k for k in env if k.startswith("_PYI_") or k == "_MEIPASS2"]:
        env.pop(key)
    if getattr(sys, "frozen", False):
        cmd = [sys.executable]
    else:
        cmd = [sys.executable, "-m", "dnevnik"]
        src = str(Path(__file__).resolve().parent.parent)
        env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return cmd + ["--meri-pokretanje", str(measure_file), "--baza", str(db_path)], env


def check_startup(db_path: Path, folder: Path, runs: int = STARTUP_RUNS) -> str:
    """Stvarno pokretanje programa kao kod korisnika (zapakovan program: uključujući raspakivanje) do prikazanog
    glavnog prozora, nad test bazom sa svim zapisima. Prvo pokretanje je obično sporije (prazan keš diska)."""
    import json
    import subprocess

    measure_file = folder / "pokretanje.json"
    cmd, env = startup_command(measure_file, db_path)
    totals, phases = [], {}
    for _ in range(runs):
        measure_file.unlink(missing_ok=True)
        start = time.time()
        proc = subprocess.run(cmd, env=env, timeout=300, capture_output=True)
        if not measure_file.is_file():
            raise RuntimeError(f"Program nije prijavio otvoren prozor (izlazni kod {proc.returncode}).\n"
                               + proc.stderr.decode("utf-8", "replace")[-2000:])
        data = json.loads(measure_file.read_text(encoding="utf-8"))
        totals.append(data["ready_wall"] - start)
        phases = data["faze"]
    measure_file.unlink(missing_ok=True)
    runs_text = ", ".join(f"{i}. {t:.2f} s" for i, t in enumerate(totals, start=1))
    phase_text = ", ".join(f"{label} {phases[key]:.2f} s" for key, label in STARTUP_PHASES if key in phases)
    return f"{runs_text}; u Python delu (poslednje, od početka): {phase_text}"


def _gui_check(db, folder: Path) -> str:
    import wx

    from dnevnik.ui.main_window import MainFrame

    from dnevnik.services.backup import SETTING_AUTO
    from dnevnik.services.settings import set_setting

    with db.session() as s:
        set_setting(s, SETTING_AUTO, "0")  # test baza: bez automatske kopije pri zatvaranju prozora
    app = wx.App(False)
    result: dict = {}
    if sys.platform == "win32":
        # Windows: glavni prozor se otvara u tamnom izgledu (probna podrška wxWidgets-a, Datoteka → Izgled), da
        # se proveri da program sa njim radi; svetli izgled proveravaju automatski testovi.
        result["dark"] = "uključen" if app.MSWEnableDarkMode(wx.PyApp.DarkMode_Always) else "nije podržan"
    t0 = time.perf_counter()
    frame = MainFrame(db)
    frame.Show()
    result["open_s"] = time.perf_counter() - t0

    def capture_and_close():
        try:
            rows = frame.grid.GetNumberRows()
            frame.grid.MakeCellVisible(rows - 1, 0)  # skok na poslednji red (virtuelna tabela)
            frame.grid.MakeCellVisible(0, 0)
            frame.Update()
            w, h = frame.GetClientSize()
            bmp = wx.Bitmap(w, h)
            mdc = wx.MemoryDC(bmp)
            mdc.Blit(0, 0, w, h, wx.ClientDC(frame), 0, 0)
            mdc.SelectObject(wx.NullBitmap)
            shot = folder / "dijagnostika_prozor.png"
            result["shot"] = shot.name if bmp.SaveFile(str(shot), wx.BITMAP_TYPE_PNG) else "nije sačuvan"
            result["rows"] = rows
        except Exception:  # noqa: BLE001
            result["error"] = traceback.format_exc()
        finally:
            frame.Close()
            app.ExitMainLoop()

    wx.CallLater(1500, capture_and_close)
    app.MainLoop()
    if "error" in result:
        raise RuntimeError(result["error"])
    dark = f", tamni izgled: {result['dark']}" if "dark" in result else ""
    return (f"otvoren za {result['open_s']:.2f} s, redova u tabeli: {result['rows']}, "
            f"snimak: {result['shot']}{dark}")
