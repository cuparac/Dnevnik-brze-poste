"""Cenovnik kurira (zahtev vlasnika 2026-12-10): cena pojedinačnog paketa po težini i posebne stavke sa
jedinstvenom cenom (npr. „Putnička guma“).

- Cenovnik se pravi u Excel šablonu programa (list „Cenovnik“: Kurir, Vrsta, Naziv, Težina do (kg), Cena (RSD))
  i uvozi; uvoz menja ceo cenovnik kurira koji su u fajlu, ostali kuriri ostaju kakvi jesu.
- Pri unosu pošiljke korisnik bira „Pojedinačni paket“ i upisuje težinu, ili posebnu stavku; program upiše
  poštarinu iz cenovnika (može se ručno ispraviti). Pošiljka pamti vrstu i težinu.
- Težina se čuva u gramima (ceo broj), cena kao novčani iznos (Decimal, cele pare u bazi).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from dnevnik.db.models import Courier, PriceItem
from dnevnik.money import MoneyError, format_amount, parse_amount
from dnevnik.services import ValidationError

PACKAGE = "Pojedinačni paket"
KIND_WEIGHT = "tezina"
KIND_SPECIAL = "posebno"
KIND_LABELS = {KIND_WEIGHT: "Paket", KIND_SPECIAL: "Posebno"}
SHEET = "Cenovnik"
COLUMNS = ["Kurir", "Vrsta", "Naziv", "Težina do (kg)", "Cena (RSD)"]
MAX_WEIGHT_G = 1_000_000  # 1.000 kg — veće je sigurno greška u unosu
# Osnovne vrste pošiljke koje se nude i kada kurir nema cenovnik (zahtev vlasnika 2026-12-10, verzija 1.1.4);
# ako kurir u cenovniku ima stavku istog naziva, upisuje se njena cena, inače se poštarina unosi ručno.
BASIC_KINDS = ["Dokument / koverta", "Glomazna pošiljka", "Paleta", "Putnička guma", "Ostalo"]
NO_PRICE = "nema u cenovniku — unesite ručno"


class PriceListError(ValueError):
    pass


# --- težina ------------------------------------------------------------------------------
def parse_weight(text: object) -> int:
    """Težina u kg (zarez ili tačka za decimale, npr. „2,5“) → grami. Baca ValueError za neispravan unos."""
    if isinstance(text, (int, Decimal)):
        value = Decimal(text)
    else:
        raw = str(text if text is not None else "").strip().lower().replace("kg", "").strip().replace(",", ".")
        if not raw:
            raise ValueError("Težina nije upisana.")
        try:
            value = Decimal(raw)
        except InvalidOperation as exc:
            raise ValueError(f"Neispravna težina: {text}") from exc
    if not value.is_finite() or value <= 0:
        raise ValueError("Težina mora biti veća od nule.")
    grams = int((value * 1000).to_integral_value(rounding=ROUND_HALF_UP))
    if grams > MAX_WEIGHT_G:
        raise ValueError("Težina je prevelika.")
    return max(grams, 1)


def format_weight(grams: int | None) -> str:
    """Grami → kg sa zarezom, bez suvišnih nula: 2500 → „2,5“, 1000 → „1“."""
    if grams is None:
        return ""
    text = f"{Decimal(grams) / 1000:f}".rstrip("0").rstrip(".") if grams % 1000 else str(grams // 1000)
    return text.replace(".", ",")


MAX_PACKAGES = 50


def parse_weights(texts: list[str]) -> list[int]:
    """Težine paketa (kg, tekst) → grami; prazna polja se preskaču. Baca ValueError sa brojem paketa."""
    grams = []
    for number, text in enumerate([t for t in texts if str(t or "").strip()], start=1):
        try:
            grams.append(parse_weight(text))
        except ValueError as err:
            raise ValueError(f"{number}. paket — {err}") from err
    if len(grams) > MAX_PACKAGES:
        raise ValueError(f"najviše {MAX_PACKAGES} paketa u jednoj pošiljci")
    return grams


def join_weights(grams: list[int]) -> str | None:
    """Za bazu: „2500;1200“ (prazno ako nema paketa)."""
    return ";".join(str(g) for g in grams) or None


def split_weights(stored: str | None, total_g: int | None = None) -> list[int]:
    """Iz baze: težine paketa; ako spisak ne postoji, a ukupna težina postoji — jedan paket te težine."""
    if stored:
        return [int(x) for x in stored.split(";") if x.strip().isdigit()]
    return [total_g] if total_g else []


# --- cenovnik ----------------------------------------------------------------------------
def list_items(session: Session, courier_id: int) -> list[PriceItem]:
    """Stavke cenovnika kurira: prvo paketi po težini (od najlakšeg), pa posebne stavke po nazivu."""
    items = list(session.scalars(select(PriceItem).where(PriceItem.courier_id == courier_id)))
    return sorted(items, key=lambda i: (i.kind != KIND_WEIGHT, i.max_weight_g or 0, (i.name or "").lower()))


def package_options(session: Session, courier_id: int | None) -> list[str]:
    """Vrste pošiljke: „Pojedinačni paket“, posebne stavke iz cenovnika kurira i osnovne vrste (bez ponavljanja)."""
    items = list_items(session, courier_id) if courier_id else []
    options = [PACKAGE] + [i.name for i in items if i.kind == KIND_SPECIAL and i.name]
    seen = {_fold(o) for o in options}
    return options + [k for k in BASIC_KINDS if _fold(k) not in seen]


@dataclass
class PriceResult:
    price: Decimal | None
    message: str = ""


def price_for(session: Session, courier_id: int | None, package_type: str, weight_g: int | None) -> PriceResult:
    """Poštarina iz cenovnika: pojedinačni paket — najniža cena „do X kg“ u koju staje težina; posebna stavka —
    njena cena."""
    if not courier_id or not package_type:
        return PriceResult(None)
    items = list_items(session, courier_id)
    if package_type == PACKAGE:
        if not any(i.kind == KIND_WEIGHT for i in items):
            return PriceResult(None, NO_PRICE)
        if not weight_g:
            return PriceResult(None, "upišite težinu")
        fits = [i for i in items if i.kind == KIND_WEIGHT and (i.max_weight_g or 0) >= weight_g]
        if not fits:
            top = max((i.max_weight_g or 0 for i in items if i.kind == KIND_WEIGHT), default=0)
            return PriceResult(None, f"u cenovniku nema cene preko {format_weight(top)} kg")
        best = min(fits, key=lambda i: i.max_weight_g or 0)
        return PriceResult(best.price, f"po cenovniku: do {format_weight(best.max_weight_g)} kg")
    for i in items:
        if i.kind == KIND_SPECIAL and _fold(i.name or "") == _fold(package_type):
            return PriceResult(i.price, "po cenovniku")
    return PriceResult(None, NO_PRICE)


def price_for_packages(session: Session, courier_id: int | None, weights_g: list[int]) -> PriceResult:
    """Poštarina za pošiljku od više pojedinačnih paketa: zbir cena svakog paketa po težini."""
    if not weights_g:
        return price_for(session, courier_id, PACKAGE, None)
    total = Decimal("0.00")
    for number, grams in enumerate(weights_g, start=1):
        result = price_for(session, courier_id, PACKAGE, grams)
        if result.price is None:
            prefix = f"{number}. paket: " if len(weights_g) > 1 else ""
            return PriceResult(None, prefix + result.message)
        total += result.price
    if len(weights_g) == 1:
        return price_for(session, courier_id, PACKAGE, weights_g[0])
    return PriceResult(total, f"po cenovniku: zbir za {len(weights_g)} paketa")


def courier_summary(session: Session) -> dict[int, tuple[int, int]]:
    """Po kuriru: (broj cena po težini, broj posebnih stavki)."""
    out: dict[int, list[int]] = {}
    for item in session.scalars(select(PriceItem)):
        counts = out.setdefault(item.courier_id, [0, 0])
        counts[0 if item.kind == KIND_WEIGHT else 1] += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


# --- ručni unos stavke (verzija 1.1.4) ------------------------------------------------------
@dataclass
class PriceItemInput:
    kind: str  # KIND_WEIGHT ili KIND_SPECIAL
    name: str = ""
    weight: str = ""  # „težina do“ u kg, samo za paket po težini
    price: str = ""


def _check_item(session: Session, courier_id: int, data: PriceItemInput, item_id: int | None) -> PriceItem:
    errors = []
    item = PriceItem(courier_id=courier_id, kind=data.kind)
    if data.kind == KIND_WEIGHT:
        try:
            item.max_weight_g = parse_weight(data.weight)
        except ValueError as err:
            errors.append(f"Težina do (kg): {err}")
    elif data.kind == KIND_SPECIAL:
        item.name = " ".join(data.name.split()) or None
        if not item.name:
            errors.append("Naziv stavke je obavezan.")
        elif _fold(item.name) == _fold(PACKAGE):
            errors.append(f"„{PACKAGE}“ se zadaje kao paket po težini.")
    else:
        errors.append("Izaberite vrstu stavke.")
    if not data.price.strip():
        errors.append("Cena je obavezna.")
    else:
        try:
            item.price = parse_amount(data.price)
            if item.price < 0:
                errors.append("Cena ne može biti negativna.")
        except MoneyError:
            errors.append("Neispravna cena.")
    if not errors:
        for other in list_items(session, courier_id):
            if other.id == item_id or other.kind != item.kind:
                continue
            if item.kind == KIND_WEIGHT and other.max_weight_g == item.max_weight_g:
                errors.append(f"Cena do {format_weight(item.max_weight_g)} kg već postoji u cenovniku.")
            if item.kind == KIND_SPECIAL and _fold(other.name or "") == _fold(item.name):
                errors.append(f"Stavka „{item.name}“ već postoji u cenovniku.")
    if errors:
        raise ValidationError(errors)
    return item


def create_item(session: Session, courier_id: int, data: PriceItemInput) -> PriceItem:
    item = _check_item(session, courier_id, data, None)
    session.add(item)
    session.commit()
    return item


def update_item(session: Session, item_id: int, data: PriceItemInput) -> PriceItem:
    item = session.get(PriceItem, item_id)
    if item is None:
        raise ValidationError(["Stavka cenovnika više ne postoji."])
    checked = _check_item(session, item.courier_id, data, item_id)
    item.kind, item.name, item.max_weight_g, item.price = (checked.kind, checked.name, checked.max_weight_g,
                                                           checked.price)
    session.commit()
    return item


def delete_item(session: Session, item_id: int) -> None:
    session.execute(delete(PriceItem).where(PriceItem.id == item_id))
    session.commit()


def item_to_input(item: PriceItem) -> PriceItemInput:
    return PriceItemInput(item.kind, item.name or "",
                          format_weight(item.max_weight_g) if item.kind == KIND_WEIGHT else "",
                          format_amount(item.price))


def delete_price_list(session: Session, courier_id: int) -> int:
    count = len(list_items(session, courier_id))
    session.execute(delete(PriceItem).where(PriceItem.courier_id == courier_id))
    session.commit()
    return count


# --- Excel: šablon, uvoz ------------------------------------------------------------------
def export_template(session: Session, path: Path) -> Path:
    """Excel šablon cenovnika sa trenutnim cenama (ako ih ima) i listom „Uputstvo“. Bez izmišljenih primera."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    path = Path(path)
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    widths = [18, 10, 26, 16, 14]
    for idx, (label, width) in enumerate(zip(COLUMNS, widths), start=1):
        cell = ws.cell(row=1, column=idx, value=label)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")
        ws.column_dimensions[cell.column_letter].width = width
    ws.freeze_panes = "A2"
    couriers = list(session.scalars(select(Courier).order_by(Courier.id)))
    for courier in couriers:
        for item in list_items(session, courier.id):
            weight = Decimal(item.max_weight_g) / 1000 if item.kind == KIND_WEIGHT and item.max_weight_g else None
            ws.append([courier.name, KIND_LABELS[item.kind], item.name or "",
                       float(weight) if weight is not None else None, float(item.price)])
    for row in ws.iter_rows(min_row=2, min_col=4, max_col=5):
        row[0].number_format = "0.###"
        row[1].number_format = "#,##0.00"
    help_ws = wb.create_sheet("Uputstvo")
    help_ws.column_dimensions["A"].width = 18
    help_ws.column_dimensions["B"].width = 95
    rows = [
        ["Cenovnik kurira — uputstvo"],
        ["Popunite list „Cenovnik“ od drugog reda, jedan red po ceni. Uvoz zamenjuje ceo cenovnik kurira koji su u"
         " fajlu; kuriri kojih nema u fajlu zadržavaju svoj cenovnik."],
        [],
        ["Kolona", "Opis"],
        ["Kurir", "Naziv kurirske službe tačno kao u programu: " + ", ".join(c.name for c in couriers) + "."],
        ["Vrsta", "„Paket“ — pojedinačni paket, cena po težini; „Posebno“ — stavka sa jedinstvenom cenom"
                  " (npr. putnička guma)."],
        ["Naziv", "Za „Posebno“: naziv stavke koji se bira pri unosu pošiljke (npr. Putnička guma). Za „Paket“ se"
                  " ne popunjava."],
        ["Težina do (kg)", "Za „Paket“: najveća težina za tu cenu, npr. 0,5 ili 2 ili 5. Paket od 1,3 kg dobija"
                           " cenu prvog reda „do“ u koji staje (npr. „do 2 kg“)."],
        ["Cena (RSD)", "Poštarina za tu težinu ili stavku, npr. 450 ili 450,00."],
    ]
    for r in rows:
        help_ws.append(r)
    help_ws["A1"].font = Font(bold=True, size=13)
    wb.save(path)
    return path


@dataclass
class PriceListPreview:
    items: dict[int, list[PriceItem]] = field(default_factory=dict)  # po kuriru (još nisu u bazi)
    courier_names: dict[int, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    def summary(self) -> list[str]:
        lines = []
        for cid, items in self.items.items():
            weights = sum(1 for i in items if i.kind == KIND_WEIGHT)
            lines.append(f"{self.courier_names[cid]}: {weights} cena po težini, {len(items) - weights} posebnih stavki")
        return lines


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _number_text(value) -> str:
    """Broj iz Excel-a kao tekst (float se pretvara preko teksta, nikad direktno u novac)."""
    if isinstance(value, float):
        return str(Decimal(str(value)))
    return _cell_text(value)


def _fold(text: str) -> str:
    return " ".join(text.lower().split())


def preview_price_list(session: Session, path: Path) -> PriceListPreview:
    """Čita šablon cenovnika i proverava svaki red; u bazu se ne upisuje ništa (to radi `apply_price_list`)."""
    from openpyxl import load_workbook

    try:
        wb = load_workbook(Path(path), read_only=True, data_only=True)
    except Exception as err:  # noqa: BLE001 - poruka korisniku
        raise PriceListError(f"Fajl ne može da se otvori kao Excel: {err}") from err
    try:
        ws = wb[SHEET] if SHEET in wb.sheetnames else wb.worksheets[0]
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        raise PriceListError("Fajl je prazan.")
    header = [_fold(_cell_text(v)) for v in rows[0]]
    index = {}
    for label in COLUMNS:
        key = _fold(label)
        if key not in header:
            raise PriceListError(f"Nedostaje kolona „{label}“ (koristite šablon iz programa).")
        index[label] = header.index(key)
    couriers = {_fold(c.name): c for c in session.scalars(select(Courier))}
    kinds = {_fold(v): k for k, v in KIND_LABELS.items()}
    preview = PriceListPreview()
    seen: set[tuple[int, str, object]] = set()
    for r_no, row in enumerate(rows[1:], start=2):
        def get(label):
            i = index[label]
            return row[i] if i < len(row) else None
        values = [get(label) for label in COLUMNS]
        if all(v is None or _cell_text(v) == "" for v in values):
            continue
        errors = []
        courier = couriers.get(_fold(_cell_text(get("Kurir"))))
        if courier is None:
            errors.append(f"nepoznat kurir „{_cell_text(get('Kurir'))}“")
        kind = kinds.get(_fold(_cell_text(get("Vrsta"))))
        if kind is None:
            errors.append("Vrsta mora biti „Paket“ ili „Posebno“")
        name = _cell_text(get("Naziv")) or None
        weight_g = None
        if kind == KIND_WEIGHT:
            try:
                weight_g = parse_weight(_number_text(get("Težina do (kg)")))
            except ValueError as err:
                errors.append(f"Težina do (kg): {err}")
            name = None
        elif kind == KIND_SPECIAL and not name:
            errors.append("za „Posebno“ je obavezan naziv stavke")
        price = None
        try:
            price = parse_amount(_number_text(get("Cena (RSD)")))
            if price < 0:
                errors.append("cena ne može biti negativna")
        except MoneyError:
            errors.append("neispravna cena")
        if not errors:
            key = (courier.id, kind, weight_g if kind == KIND_WEIGHT else _fold(name))
            if key in seen:
                what = f"do {format_weight(weight_g)} kg" if kind == KIND_WEIGHT else f"„{name}“"
                errors.append(f"cena {what} za kurira {courier.name} je navedena dva puta")
            seen.add(key)
        if errors:
            preview.errors.append(f"Red {r_no}: " + "; ".join(errors))
            continue
        preview.courier_names[courier.id] = courier.name
        preview.items.setdefault(courier.id, []).append(
            PriceItem(courier_id=courier.id, kind=kind, name=name, max_weight_g=weight_g, price=price))
    if not preview.items and not preview.errors:
        preview.errors.append("U fajlu nema nijedne cene.")
    return preview


def apply_price_list(session: Session, preview: PriceListPreview) -> int:
    """Upisuje pregledani cenovnik: kuriri iz fajla dobijaju nov cenovnik (stari se briše). Ne radi ako ima grešaka."""
    if preview.errors:
        raise ValidationError(preview.errors)
    count = 0
    for cid, items in preview.items.items():
        session.execute(delete(PriceItem).where(PriceItem.courier_id == cid))
        session.add_all(items)
        count += len(items)
    session.commit()
    return count


def item_label(item: PriceItem) -> tuple[str, str, str]:
    """Za prikaz: (vrsta, opis, cena)."""
    if item.kind == KIND_WEIGHT:
        return KIND_LABELS[KIND_WEIGHT], f"do {format_weight(item.max_weight_g)} kg", format_amount(item.price)
    return KIND_LABELS[KIND_SPECIAL], item.name or "", format_amount(item.price)
