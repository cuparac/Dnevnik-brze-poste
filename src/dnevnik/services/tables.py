"""Čitanje tabela za uvoz šifarnika (artikli, primaoci): Excel .xlsx i .xls, CSV.

Fajl ne mora biti šablon programa: program pronađe red sa nazivima kolona, pogodi koja kolona fajla odgovara kom
polju (po nazivu), a korisnik to u prozoru uvoza može da promeni. Sve vrednosti se čitaju kao tekst; broj iz
Excel-a se pretvara preko teksta (1001.0 → „1001“, 2.5 → „2,5“).
"""

from __future__ import annotations

import csv
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

from dnevnik.i18n import both_languages, tr

SUPPORTED = (".xlsx", ".xlsm", ".xls", ".csv", ".txt")
WILDCARD = tr("Tabela (*.xlsx;*.xls;*.csv)|*.xlsx;*.xlsm;*.xls;*.csv;*.txt|Svi fajlovi|*")
HEADER_SEARCH_ROWS = 20


class TableError(ValueError):
    """Fajl ne može da se pročita; poruka je namenjena korisniku."""


@dataclass
class Table:
    headers: list[str]
    rows: list[list[str]]  # redovi ispod zaglavlja (prazni redovi su izostavljeni)
    header_row: int  # broj reda zaglavlja u fajlu (od 1)
    sheet: str = ""
    row_numbers: list[int] = field(default_factory=list)  # broj reda u fajlu za svaki red iz `rows`


@dataclass(frozen=True)
class ImportField:
    key: str
    label: str
    required: bool = False
    aliases: tuple[str, ...] = ()
    help: str = ""


def fold(text) -> str:
    """Za poređenje naziva kolona: mala slova, bez kvačica, zvezdica, dvotačaka i višestrukih razmaka."""
    text = str(text or "").strip().lower().replace("đ", "dj").replace("*", "").replace(":", "")
    text = "".join(ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn")
    return " ".join(text.split())


def cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "da" if value else "ne"
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        try:
            return str(Decimal(str(value))).replace(".", ",")
        except InvalidOperation:
            return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, datetime):
        return value.strftime("%d.%m.%Y.")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y.")
    return str(value).strip()


# --- napredak uvoza ----------------------------------------------------------------------
Progress = Callable[[int, int], None]  # (urađeno, ukupno)
WRITE_BATCH = 250  # posle koliko redova se upis šalje bazi i javlja napredak


def no_progress(_done: int, _total: int) -> None:
    pass


# --- čitanje fajlova ---------------------------------------------------------------------
def _xlsx_rows(path: Path, progress: Progress = no_progress) -> tuple[str, list[list]]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:  # prvi list koji ima podatke (šablon: podaci su na prvom listu)
            rows, total = [], ws.max_row or 0  # broj redova iz zaglavlja lista (može da nedostaje)
            for r in ws.iter_rows(values_only=True):
                rows.append(list(r))
                progress(len(rows), max(total, len(rows)))
            if any(any(cell_text(v) for v in r) for r in rows):
                return ws.title, rows
        return "", []
    finally:
        wb.close()


def _xls_rows(path: Path) -> tuple[str, list[list]]:
    import xlrd  # stari Excel format (97–2003)

    book = xlrd.open_workbook(str(path), on_demand=True)
    try:
        for idx in range(book.nsheets):
            sheet = book.sheet_by_index(idx)
            rows = []
            for r in range(sheet.nrows):
                values = []
                for c in range(sheet.ncols):
                    cell = sheet.cell(r, c)
                    if cell.ctype == xlrd.XL_CELL_DATE:
                        try:
                            values.append(xlrd.xldate.xldate_as_datetime(cell.value, book.datemode))
                        except (ValueError, OverflowError):
                            values.append(cell.value)
                    else:
                        values.append(cell.value)
                rows.append(values)
            if any(any(cell_text(v) for v in r) for r in rows):
                return sheet.name, rows
        return "", []
    finally:
        book.release_resources()


def _csv_rows(path: Path) -> tuple[str, list[list]]:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1250"):  # Excel na Windows-u čuva CSV u kodnoj strani 1250
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise TableError(tr("CSV fajl nije u poznatom kodiranju (UTF-8 ili Windows-1250)."))
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t")
    except csv.Error:
        dialect = csv.excel
        dialect.delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    return "", [list(r) for r in csv.reader(text.splitlines(), dialect)]


def read_table(path: Path, progress: Progress = no_progress) -> Table:
    """Čita prvi list sa podacima; red sa nazivima kolona je prvi red (od prvih 20) sa bar dve popunjene ćelije."""
    path = Path(path)
    suffix = path.suffix.lower()
    try:
        if suffix in (".xlsx", ".xlsm"):
            sheet, raw = _xlsx_rows(path, progress)
        elif suffix == ".xls":
            sheet, raw = _xls_rows(path)
        elif suffix in (".csv", ".txt"):
            sheet, raw = _csv_rows(path)
        else:
            raise TableError(tr("Podržani su Excel fajlovi (.xlsx, .xls) i CSV (.csv)."))
    except TableError:
        raise
    except Exception as err:  # noqa: BLE001 - oštećen ili pogrešan fajl: poruka korisniku
        raise TableError(tr("Fajl ne može da se pročita: {0}", err)) from err
    rows = [[cell_text(v) for v in r] for r in raw]
    header_idx = next((i for i, r in enumerate(rows[:HEADER_SEARCH_ROWS]) if sum(1 for v in r if v) >= 2), None)
    if header_idx is None:
        header_idx = next((i for i, r in enumerate(rows) if any(rows[i])), None)
    if header_idx is None:
        raise TableError(tr("Fajl je prazan."))
    headers = rows[header_idx]
    width = max(len(headers), max((len(r) for r in rows[header_idx + 1:]), default=0))
    headers = [h or tr("Kolona {0}", i + 1) for i, h in enumerate(headers + [""] * (width - len(headers)))]
    data, numbers = [], []
    for i, r in enumerate(rows[header_idx + 1:], start=header_idx + 2):
        if any(r):
            data.append(r + [""] * (width - len(r)))
            numbers.append(i)
    return Table(headers, data, header_idx + 1, sheet, numbers)


def guess_mapping(headers: list[str], fields: list[ImportField]) -> dict[str, int | None]:
    """Polje → kolona fajla (indeks) prema nazivu kolone; None ako kolona nije pronađena."""
    folded = [fold(h) for h in headers]
    used: set[int] = set()
    mapping: dict[str, int | None] = {}
    for f in fields:
        names = both_languages((f.label, *f.aliases), fold)
        idx = next((i for i, h in enumerate(folded) if h in names and i not in used), None)
        if idx is None:  # npr. „Šifra artikla“, „Naziv proizvoda“ — naziv kolone počinje poznatim nazivom
            idx = next((i for i, h in enumerate(folded) if i not in used and any(
                h.startswith(n + " ") for n in names)), None)
        mapping[f.key] = idx
        if idx is not None:
            used.add(idx)
    return mapping


def missing_required(mapping: dict[str, int | None], fields: list[ImportField]) -> list[str]:
    return [f.label for f in fields if f.required and mapping.get(f.key) is None]


def save_template(path: Path, sheet: str, fields: list[ImportField], title: str, notes: list[str]) -> Path:
    """Prazan Excel šablon (bez izmišljenih primera): zaglavlje i list „Uputstvo“ sa opisom kolona."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    path = Path(path)
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    for idx, f in enumerate(fields, start=1):
        cell = ws.cell(row=1, column=idx, value=f.label + (" *" if f.required else ""))
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")
        ws.column_dimensions[get_column_letter(idx)].width = max(14, len(f.label) + 6)
    ws.freeze_panes = "A2"
    help_ws = wb.create_sheet(tr("Uputstvo"))
    help_ws.column_dimensions["A"].width = 22
    help_ws.column_dimensions["B"].width = 95
    help_ws.append([title])
    help_ws["A1"].font = Font(bold=True, size=13)
    for note in notes:
        help_ws.append([note])
    help_ws.append([])
    help_ws.append([tr("Kolona"), tr("Opis")])
    for f in fields:
        help_ws.append([f.label + (" *" if f.required else ""), f.help])
    from dnevnik.services.exports import no_formulas

    no_formulas(wb)
    wb.save(path)
    return path
