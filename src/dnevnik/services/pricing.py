"""Cenovnik kurira (zahtev vlasnika 2026-12-10): cena pojedinačnog paketa po težini i posebne stavke sa
jedinstvenom cenom (npr. „Putnička guma“).

- Cenovnik se pravi u Excel šablonu programa (list „Cenovnik“: Kurir, Vrsta, Naziv, Težina do (kg), Cena (RSD))
  i uvozi; uvoz menja ceo cenovnik kurira koji su u fajlu, ostali kuriri ostaju kakvi jesu.
- Pri unosu pošiljke korisnik bira „Pojedinačni paket“ i upisuje težinu, ili posebnu stavku; program upiše
  poštarinu iz cenovnika (može se ručno ispraviti). Pošiljka pamti vrstu i težinu.
- Težina se čuva u gramima (ceo broj), cena kao novčani iznos (Decimal, cele pare u bazi).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from dnevnik.db.models import Courier, PriceItem
from dnevnik.i18n import ENGLISH, both_languages, language, tr
from dnevnik.money import MoneyError, format_amount, parse_amount
from dnevnik.services import ValidationError

PACKAGE = "Pojedinačni paket"  # u bazi uvek na srpskom, kao i osnovne vrste; za prikaz: display_kind
KIND_WEIGHT = "tezina"
KIND_SPECIAL = "posebno"
KIND_LABELS = {KIND_WEIGHT: tr("Paket"), KIND_SPECIAL: tr("Posebno")}
SHEET = tr("Cenovnik")
_COLUMNS = ["Kurir", "Vrsta", "Naziv", "Težina do (kg)", "Cena (RSD)"]
COLUMNS = [tr(c) for c in _COLUMNS]
MAX_WEIGHT_G = 1_000_000  # 1.000 kg — veće je sigurno greška u unosu
# Osnovne vrste pošiljke koje se nude i kada kurir nema cenovnik (zahtev vlasnika 2026-12-10, verzija 1.1.4);
# ako kurir u cenovniku ima stavku istog naziva, upisuje se njena cena, inače se poštarina unosi ručno.
BASIC_KINDS = ["Dokument / koverta", "Glomazna pošiljka", "Paleta", "Putnička guma", "Ostalo"]
_FIXED = [PACKAGE, *BASIC_KINDS]
NO_PRICE = tr("nema u cenovniku — unesite ručno")


def display_kind(stored: str | None) -> str:
    """Vrsta pošiljke za prikaz: osnovne vrste na izabranom jeziku, stavke koje je korisnik upisao kakve jesu."""
    return tr(stored) if stored in _FIXED else stored or ""


def stored_kind(text: str, any_language: bool = False) -> str:
    """Obrnuto od `display_kind`: naziv osnovne vrste na engleskom → vrednost za bazu (pri uvozu na oba jezika)."""
    if language() == ENGLISH or any_language:
        for kind in _FIXED:
            if _fold(text) in both_languages([kind], _fold):
                return kind
    return text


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
            raise ValueError(tr("Težina nije upisana."))
        try:
            value = Decimal(raw)
        except InvalidOperation as exc:
            raise ValueError(tr("Neispravna težina: {0}", text)) from exc
    if not value.is_finite() or value <= 0:
        raise ValueError(tr("Težina mora biti veća od nule."))
    grams = int((value * 1000).to_integral_value(rounding=ROUND_HALF_UP))
    if grams > MAX_WEIGHT_G:
        raise ValueError(tr("Težina je prevelika."))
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
            raise ValueError(tr("{0}. paket — {1}", number, err)) from err
    if len(grams) > MAX_PACKAGES:
        raise ValueError(tr("najviše {0} paketa u jednoj pošiljci", MAX_PACKAGES))
    return grams


def join_weights(grams: list[int]) -> str | None:
    """Za bazu: „2500;1200“ (prazno ako nema paketa)."""
    return ";".join(str(g) for g in grams) or None


def split_weights(stored: str | None, total_g: int | None = None) -> list[int]:
    """Iz baze: težine paketa; ako spisak ne postoji, a ukupna težina postoji — jedan paket te težine."""
    if stored:
        return [int(x) for x in stored.split(";") if x.strip().isdigit()]
    return [total_g] if total_g else []


# --- paket: težina, cena upisana za taj paket i artikli u njemu (1.2.12, zahtev vlasnika) ---------
MAX_COUNT = 999


@dataclass(frozen=True)
class Package:
    weight_g: int
    price: Decimal | None = None  # samo ako je korisnik upisao cenu baš za ovaj paket
    articles: tuple[str, ...] = ()


def parse_packages(weights: list[str], prices: list[str] = (), articles: list[list[str]] = ()) -> list[Package]:
    """Paketi iz unosa (kg, RSD, nazivi artikala; isti redosled). Potpuno prazan paket se preskače."""
    out: list[Package] = []
    for i, text in enumerate(weights):
        price_text = str(prices[i] or "").strip() if i < len(prices) else ""
        names = tuple(" ".join(a.split()) for a in (articles[i] if i < len(articles) else ()) if a.strip())
        if not str(text or "").strip() and not price_text and not names:
            continue
        number = len(out) + 1
        try:
            grams = parse_weight(text)
        except ValueError as err:
            raise ValueError(tr("{0}. paket — {1}", number, err)) from err
        out.append(Package(grams, parse_price(price_text, number), names))
    if len(out) > MAX_PACKAGES:
        raise ValueError(tr("najviše {0} paketa u jednoj pošiljci", MAX_PACKAGES))
    return out


def parse_price(text: str, number: int = 1) -> Decimal | None:
    """Cena jednog paketa; prazno = iz cenovnika."""
    if not text.strip():
        return None
    try:
        price = parse_amount(text)
    except MoneyError as err:
        raise ValueError(tr("{0}. paket — neispravna cena", number)) from err
    if price < 0:
        raise ValueError(tr("{0}. paket — neispravna cena", number))
    return price


def join_details(packages: list[Package]) -> str | None:
    """Za bazu: cene (u parama) i artikli po paketu; prazno ako ih nijedan paket nema."""
    if not any(p.price is not None or p.articles for p in packages):
        return None
    return json.dumps([[None if p.price is None else int(p.price * 100), list(p.articles)] for p in packages],
                      ensure_ascii=False)


def split_packages(weights: str | None, total_g: int | None, details: str | None) -> list[Package]:
    """Iz baze: paketi sa težinom, cenom i artiklima."""
    grams = split_weights(weights, total_g)
    try:
        rows = json.loads(details) if details else []
    except ValueError:
        rows = []
    out = []
    for i, g in enumerate(grams):
        para, names = rows[i] if i < len(rows) else (None, [])
        out.append(Package(g, None if para is None else Decimal(para) / 100, tuple(names)))
    return out


def article_summary(packages: list[Package]) -> str:
    """Artikli svih paketa u jednom redu (polje Artikal pošiljke): „Ulje 4L × 2, Filter“."""
    counts: dict[str, int] = {}
    for p in packages:
        for name in p.articles:
            counts[name] = counts.get(name, 0) + 1
    return ", ".join(name if n == 1 else f"{name} × {n}" for name, n in counts.items())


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
            return PriceResult(None, tr("upišite težinu"))
        fits = [i for i in items if i.kind == KIND_WEIGHT and (i.max_weight_g or 0) >= weight_g]
        if not fits:
            top = max((i.max_weight_g or 0 for i in items if i.kind == KIND_WEIGHT), default=0)
            return PriceResult(None, tr("u cenovniku nema cene preko {0} kg", format_weight(top)))
        best = min(fits, key=lambda i: i.max_weight_g or 0)
        return PriceResult(best.price, tr("po cenovniku: do {0} kg", format_weight(best.max_weight_g)))
    for i in items:
        if i.kind == KIND_SPECIAL and _fold(i.name or "") == _fold(package_type):
            return PriceResult(i.price, tr("po cenovniku"))
    return PriceResult(None, NO_PRICE)


def price_for_count(session: Session, courier_id: int | None, package_type: str, count: int) -> PriceResult:
    """Posebna stavka cenovnika (npr. „Putnička guma“): cena jednog komada puta broj komada."""
    result = price_for(session, courier_id, package_type, None)
    if result.price is None or count <= 1:
        return result
    return PriceResult(result.price * count, tr("po cenovniku: {0} × {1}", count, format_amount(result.price)))


def price_for_packages(session: Session, courier_id: int | None, weights_g: list[int],
                       own_prices: list[Decimal | None] | None = None) -> PriceResult:
    """Poštarina za pošiljku od više pojedinačnih paketa: zbir cena svakog paketa po težini. Cena upisana za sam
    paket ima prednost nad cenovnikom."""
    own = own_prices or [None] * len(weights_g)
    if not weights_g:
        return price_for(session, courier_id, PACKAGE, None)
    total = Decimal("0.00")
    for number, grams in enumerate(weights_g, start=1):
        if own[number - 1] is not None:
            total += own[number - 1]
            continue
        result = price_for(session, courier_id, PACKAGE, grams)
        if result.price is None:
            prefix = tr("{0}. paket: ", number) if len(weights_g) > 1 else ""
            return PriceResult(None, prefix + result.message)
        total += result.price
    if any(p is not None for p in own):
        return PriceResult(total, tr("zbir cena paketa ({0})", len(weights_g)))
    if len(weights_g) == 1:
        return price_for(session, courier_id, PACKAGE, weights_g[0])
    return PriceResult(total, tr("po cenovniku: zbir za {0} paketa", len(weights_g)))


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
            errors.append(tr("Težina do (kg): {0}", err))
    elif data.kind == KIND_SPECIAL:
        item.name = stored_kind(" ".join(data.name.split())) or None
        if not item.name:
            errors.append(tr("Naziv stavke je obavezan."))
        elif _fold(item.name) == _fold(PACKAGE):
            errors.append(tr("„{0}“ se zadaje kao paket po težini.", display_kind(PACKAGE)))
    else:
        errors.append(tr("Izaberite vrstu stavke."))
    if not data.price.strip():
        errors.append(tr("Cena je obavezna."))
    else:
        try:
            item.price = parse_amount(data.price)
            if item.price < 0:
                errors.append(tr("Cena ne može biti negativna."))
        except MoneyError:
            errors.append(tr("Neispravna cena."))
    if not errors:
        for other in list_items(session, courier_id):
            if other.id == item_id or other.kind != item.kind:
                continue
            if item.kind == KIND_WEIGHT and other.max_weight_g == item.max_weight_g:
                errors.append(tr("Cena do {0} kg već postoji u cenovniku.", format_weight(item.max_weight_g)))
            if item.kind == KIND_SPECIAL and _fold(other.name or "") == _fold(item.name):
                errors.append(tr("Stavka „{0}“ već postoji u cenovniku.", display_kind(item.name)))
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
        raise ValidationError([tr("Stavka cenovnika više ne postoji.")])
    checked = _check_item(session, item.courier_id, data, item_id)
    item.kind, item.name, item.max_weight_g, item.price = (checked.kind, checked.name, checked.max_weight_g,
                                                           checked.price)
    session.commit()
    return item


def delete_item(session: Session, item_id: int) -> None:
    session.execute(delete(PriceItem).where(PriceItem.id == item_id))
    session.commit()


def item_to_input(item: PriceItem) -> PriceItemInput:
    return PriceItemInput(item.kind, display_kind(item.name),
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
            ws.append([courier.name, KIND_LABELS[item.kind], display_kind(item.name),
                       float(weight) if weight is not None else None, float(item.price)])
    for row in ws.iter_rows(min_row=2, min_col=4, max_col=5):
        row[0].number_format = "0.###"
        row[1].number_format = "#,##0.00"
    help_ws = wb.create_sheet(tr("Uputstvo"))
    help_ws.column_dimensions["A"].width = 18
    help_ws.column_dimensions["B"].width = 95
    rows = [
        [tr("Cenovnik kurira — uputstvo")],
        [tr("Popunite list „Cenovnik“ od drugog reda, jedan red po ceni. Uvoz zamenjuje ceo cenovnik kurira koji su u"
         " fajlu; kuriri kojih nema u fajlu zadržavaju svoj cenovnik.")],
        [],
        [tr("Kolona"), tr("Opis")],
        [tr("Kurir"), tr("Naziv kurirske službe tačno kao u programu: ") + ", ".join(c.name for c in couriers) + "."],
        [tr("Vrsta"), tr("„Paket“ — pojedinačni paket, cena po težini; „Posebno“ — stavka sa jedinstvenom cenom"
                  " (npr. putnička guma).")],
        [tr("Naziv"), tr("Za „Posebno“: naziv stavke koji se bira pri unosu pošiljke (npr. Putnička guma). Za „Paket“ se"
                  " ne popunjava.")],
        [tr("Težina do (kg)"), tr("Za „Paket“: najveća težina za tu cenu, npr. 0,5 ili 2 ili 5. Paket od 1,3 kg dobija"
                           " cenu prvog reda „do“ u koji staje (npr. „do 2 kg“).")],
        [tr("Cena (RSD)"), tr("Poštarina za tu težinu ili stavku, npr. 450 ili 450,00.")],
    ]
    for r in rows:
        help_ws.append(r)
    help_ws["A1"].font = Font(bold=True, size=13)
    from dnevnik.services.exports import no_formulas

    no_formulas(wb)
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
            lines.append(tr("{0}: {1} cena po težini, {2} posebnih stavki", self.courier_names[cid], weights, len(items) - weights))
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
        raise PriceListError(tr("Fajl ne može da se otvori kao Excel: {0}", err)) from err
    try:
        sheets = both_languages([SHEET], _fold)
        ws = next((w for w in wb.worksheets if _fold(w.title) in sheets), wb.worksheets[0])
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        raise PriceListError(tr("Fajl je prazan."))
    header = [_fold(_cell_text(v)) for v in rows[0]]
    index = {}
    for label in _COLUMNS:  # fajl napravljen na srpskom ili engleskom
        names = both_languages([label], _fold)
        i = next((i for i, h in enumerate(header) if h in names), None)
        if i is None:
            raise PriceListError(tr("Nedostaje kolona „{0}“ (koristite šablon iz programa).", tr(label)))
        index[label] = i
    couriers = {_fold(c.name): c for c in session.scalars(select(Courier))}
    kinds = {name: k for k, v in KIND_LABELS.items() for name in both_languages([v], _fold)}
    preview = PriceListPreview()
    seen: set[tuple[int, str, object]] = set()
    for r_no, row in enumerate(rows[1:], start=2):
        def get(label):
            i = index[label]
            return row[i] if i < len(row) else None
        values = [get(label) for label in _COLUMNS]
        if all(v is None or _cell_text(v) == "" for v in values):
            continue
        errors = []
        courier = couriers.get(_fold(_cell_text(get("Kurir"))))
        if courier is None:
            errors.append(tr("nepoznat kurir „{0}“", _cell_text(get('Kurir'))))
        kind = kinds.get(_fold(_cell_text(get("Vrsta"))))
        if kind is None:
            errors.append(tr("Vrsta mora biti „Paket“ ili „Posebno“"))
        name = stored_kind(_cell_text(get("Naziv")), any_language=True) or None
        weight_g = None
        if kind == KIND_WEIGHT:
            try:
                weight_g = parse_weight(_number_text(get("Težina do (kg)")))
            except ValueError as err:
                errors.append(tr("Težina do (kg): {0}", err))
            name = None
        elif kind == KIND_SPECIAL and not name:
            errors.append(tr("za „Posebno“ je obavezan naziv stavke"))
        price = None
        try:
            price = parse_amount(_number_text(get("Cena (RSD)")))
            if price < 0:
                errors.append(tr("cena ne može biti negativna"))
        except MoneyError:
            errors.append(tr("neispravna cena"))
        if not errors:
            key = (courier.id, kind, weight_g if kind == KIND_WEIGHT else _fold(name))
            if key in seen:
                what = tr("do {0} kg", format_weight(weight_g)) if kind == KIND_WEIGHT else f"„{name}“"
                errors.append(tr("cena {0} za kurira {1} je navedena dva puta", what, courier.name))
            seen.add(key)
        if errors:
            preview.errors.append(tr("Red {0}: ", r_no) + "; ".join(errors))
            continue
        preview.courier_names[courier.id] = courier.name
        preview.items.setdefault(courier.id, []).append(
            PriceItem(courier_id=courier.id, kind=kind, name=name, max_weight_g=weight_g, price=price))
    if not preview.items and not preview.errors:
        preview.errors.append(tr("U fajlu nema nijedne cene."))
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
        return KIND_LABELS[KIND_WEIGHT], tr("do {0} kg", format_weight(item.max_weight_g)), format_amount(item.price)
    return KIND_LABELS[KIND_SPECIAL], display_kind(item.name), format_amount(item.price)
