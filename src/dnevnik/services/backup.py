"""Rezervne kopije baze: ručna i automatska kopija, vraćanje baze iz kopije, evidencija.

- Kopija se pravi SQLite backup API-jem (ispravna i dok je baza otvorena) i proverava (`PRAGMA integrity_check`).
- Vraćanje: provera izabranog fajla → automatska kopija trenutne baze → zamena sadržaja baze → otvaranje i
  migracija (kopija iz starije verzije programa se nadograđuje). Ako zamena ne uspe, vraća se kopija od pre vraćanja.
- Automatska kopija se pravi pri zatvaranju programa (bez servisa u pozadini), prema podešavanju; čuva se
  poslednjih N automatskih kopija u izabranom folderu, a uz njih i po jedna za poslednjih 7 dana i 4 nedelje (1.2.6).
- Pre nadogradnje baze na novu verziju šeme pravi se posebna kopija; ako nadogradnja ne uspe, baza se vraća iz nje.
- Kopija se piše u `.part` fajl i dobija pravo ime tek posle provere, pa nepotpuna nikad ne liči na ispravnu.
"""

from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from dnevnik.db.models import BackupRecord, Setting
from dnevnik.i18n import tr

KIND_MANUAL = "rucna"
KIND_AUTO = "automatska"
KIND_SECOND = "druga"
KIND_BEFORE_RESTORE = "pre_vracanja"
KIND_RESTORE = "vracanje"
KIND_BEFORE_COMPACT = "pre_sazimanja"
KIND_COMPACT = "sazimanje"
KIND_BEFORE_UPGRADE = "pre_nadogradnje"
KIND_LABELS = {
    KIND_MANUAL: tr("Ručna kopija"),
    KIND_AUTO: tr("Automatska kopija"),
    KIND_SECOND: tr("Druga kopija"),
    KIND_BEFORE_RESTORE: tr("Kopija pre vraćanja"),
    KIND_RESTORE: tr("Vraćanje baze"),
    KIND_BEFORE_COMPACT: tr("Kopija pre sažimanja"),
    KIND_COMPACT: tr("Sažimanje i provera"),
    KIND_BEFORE_UPGRADE: tr("Kopija pre nadogradnje"),
}

AUTO_PREFIX = "dnevnik_auto_"
MANUAL_PREFIX = "dnevnik_backup_"
COMPACT_PREFIX = "dnevnik_pre_sazimanja_"
UPGRADE_PREFIX = "dnevnik_pre_nadogradnje_"
DEFAULT_KEEP = 7
KEEP_DAYS = 7  # i poslednja kopija svakog od ovih dana (računajući dan najnovije kopije)
KEEP_WEEKS = 4  # i poslednja kopija svake od ovoliko prethodnih nedelja
KEEP_UPGRADE = 3
PART_SUFFIX = ".part"

# Podešavanja (tabela `setting`).
SETTING_AUTO = "auto_backup"
SETTING_AUTO_DIR = "auto_backup_dir"
SETTING_AUTO_KEEP = "auto_backup_keep"
SETTING_SECOND = "auto_backup_second"
SETTING_SECOND_DIR = "auto_backup_second_dir"


class BackupError(RuntimeError):
    pass


class SecondBackupError(BackupError):
    """Automatska kopija je napravljena, ali druga (npr. na USB-u) nije."""


def _open_readonly(path: Path) -> sqlite3.Connection:
    """Običnom putanjom, ne kao `file:` adresa: u adresi `#` i `?` seku putanju, a mrežni folder (\\\\NAS\\...) SQLite odbija.
    `query_only` čuva fajl od izmene, a provera postojanja od pravljenja praznog fajla."""
    if not Path(path).is_file():
        raise BackupError(tr("Fajl ne postoji: {0}", path))
    con = sqlite3.connect(str(path))
    con.execute("PRAGMA query_only=ON")
    return con


def integrity_ok(db_file: Path) -> bool:
    con = _open_readonly(db_file)
    try:
        return con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        con.close()


def create_backup(db_file: Path, target_dir: Path, prefix: str = MANUAL_PREFIX) -> Path:
    """Pravi ispravnu kopiju i dok je baza otvorena (SQLite backup API) i proverava je."""
    db_file, target_dir = Path(db_file), Path(target_dir)
    if not db_file.is_file():
        raise BackupError(tr("Baza ne postoji: {0}", db_file))
    if not target_dir.is_dir():
        raise BackupError(tr("Folder za rezervnu kopiju ne postoji: {0}", target_dir))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = target_dir / f"{prefix}{stamp}.sqlite3"
    n = 1
    while target.exists():
        target = target_dir / f"{prefix}{stamp}_{n}.sqlite3"
        n += 1
    src = sqlite3.connect(str(db_file))
    part = target.with_name(target.name + PART_SUFFIX)
    try:
        try:
            dst = sqlite3.connect(str(part))
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        if not integrity_ok(part):
            raise BackupError(tr("Provera integriteta rezervne kopije nije uspela; kopija je obrisana."))
        os.replace(part, target)
    except BaseException:
        _remove_part(part)
        raise
    return target


def _remove_part(part: Path) -> None:
    for path in (part, part.with_name(part.name + "-journal")):
        try:
            path.unlink(missing_ok=True)
        except OSError:  # npr. izvađen USB; ostatak se briše pri sledećoj kopiji
            pass


def copy_before_upgrade(db_file: Path) -> Path:
    """Kopija baze pre nadogradnje na novu verziju šeme, u podrazumevanom folderu kopija."""
    folder = default_auto_folder(db_file)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        return create_backup(db_file, folder, UPGRADE_PREFIX)
    except (BackupError, OSError, sqlite3.Error) as err:
        raise BackupError(tr("Baza nije nadograđena jer kopija pre nadogradnje nije mogla da se napravi (da li ima "
                             "mesta na disku?):\n{0}", err)) from err


def finish_upgrade(session: Session, copy: Path) -> None:
    """Posle uspešne nadogradnje: upis u evidenciju; čuvaju se poslednje KEEP_UPGRADE takve kopije."""
    record(session, KIND_BEFORE_UPGRADE, copy)
    for old in sorted(copy.parent.glob(f"{UPGRADE_PREFIX}*.sqlite3"), key=lambda p: p.name, reverse=True)[KEEP_UPGRADE:]:
        try:
            old.unlink(missing_ok=True)
        except OSError:
            pass


# --- evidencija -------------------------------------------------------------------------
def record(session: Session, kind: str, path: Path | str, ok: bool = True, message: str = "") -> BackupRecord:
    p = Path(path)
    size = p.stat().st_size if ok and p.is_file() else None
    rec = BackupRecord(created_at=datetime.now(), kind=kind, path=str(p), size_bytes=size, ok=ok,
                       message=message or None)
    session.add(rec)
    session.commit()
    return rec


def list_records(session: Session, limit: int = 500) -> list[BackupRecord]:
    return list(session.scalars(select(BackupRecord).order_by(BackupRecord.created_at.desc(),
                                                              BackupRecord.id.desc()).limit(limit)))


def backup_with_record(db, target_dir: Path, kind: str = KIND_MANUAL) -> Path:
    """Kopija + upis u evidenciju (i neuspeh se upisuje)."""
    prefix = {KIND_AUTO: AUTO_PREFIX, KIND_SECOND: AUTO_PREFIX, KIND_BEFORE_COMPACT: COMPACT_PREFIX}.get(kind, MANUAL_PREFIX)
    try:
        path = create_backup(db.path, target_dir, prefix)
    except (BackupError, OSError, sqlite3.Error) as err:
        with db.session() as s:
            record(s, kind, target_dir, ok=False, message=str(err))
        raise BackupError(str(err)) from err
    with db.session() as s:
        record(s, kind, path)
    return path


# --- automatska kopija ------------------------------------------------------------------
@dataclass
class AutoSettings:
    enabled: bool
    folder: Path
    keep: int
    # Druga kopija na drugom mestu (npr. USB); opciono, podrazumevano isključeno (1.2.3, zahtev vlasnika).
    second_enabled: bool = False
    second_folder: Path | None = None


def default_auto_folder(db_path: Path) -> Path:
    return Path(db_path).parent / "rezervne-kopije"


def auto_settings(session: Session, db_path: Path) -> AutoSettings:
    from dnevnik.services.settings import get_setting

    enabled = get_setting(session, SETTING_AUTO, "1") == "1"  # podrazumevano uključeno
    folder = get_setting(session, SETTING_AUTO_DIR, "") or str(default_auto_folder(db_path))
    keep_text = get_setting(session, SETTING_AUTO_KEEP, str(DEFAULT_KEEP)) or str(DEFAULT_KEEP)
    keep = int(keep_text) if keep_text.isdigit() and int(keep_text) > 0 else DEFAULT_KEEP
    second = (get_setting(session, SETTING_SECOND_DIR, "") or "").strip()
    return AutoSettings(enabled, Path(folder), keep, get_setting(session, SETTING_SECOND, "0") == "1" and bool(second),
                        Path(second) if second else None)


def _same_folder(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def save_auto_settings(session: Session, settings: AutoSettings) -> None:
    from dnevnik.services.settings import set_setting

    if settings.keep < 1 or settings.keep > 100:
        raise BackupError(tr("Broj automatskih kopija koje se čuvaju mora biti između 1 i 100."))
    if settings.second_enabled:
        if settings.second_folder is None:
            raise BackupError(tr("Izaberite folder za drugu kopiju."))
        if _same_folder(settings.folder, settings.second_folder):
            raise BackupError(tr("Druga kopija mora biti u drugom folderu (najbolje na USB-u ili drugom disku)."))
    set_setting(session, SETTING_AUTO, "1" if settings.enabled else "0")
    set_setting(session, SETTING_AUTO_DIR, str(settings.folder))
    set_setting(session, SETTING_AUTO_KEEP, str(settings.keep))
    set_setting(session, SETTING_SECOND, "1" if settings.second_enabled else "0")
    set_setting(session, SETTING_SECOND_DIR, str(settings.second_folder or ""))


def prune_auto_backups(folder: Path, keep: int) -> list[Path]:
    """Briše stare automatske kopije (samo fajlove `dnevnik_auto_*.sqlite3`).

    Ostaje `keep` najnovijih, a uz njih poslednja kopija svakog od KEEP_DAYS dana i svake od KEEP_WEEKS prethodnih
    nedelja: više zatvaranja programa u jednom danu ne sme da potroši sve starije kopije. Dani se računaju od
    najnovije kopije, pa ni duža pauza u radu ne briše sve odjednom.
    """
    for part in Path(folder).glob(f"{AUTO_PREFIX}*.sqlite3{PART_SUFFIX}"):
        _remove_part(part)
    files = sorted(Path(folder).glob(f"{AUTO_PREFIX}*.sqlite3"), key=lambda p: p.name, reverse=True)
    kept = set(files[:keep]) | _daily_and_weekly(files)
    removed = []
    for old in files:
        if old in kept:
            continue
        try:
            old.unlink(missing_ok=True)
        except OSError:  # drži ga drugi program (antivirus, OneDrive): briše se sledeći put, a zatvaranje ne sme da stane
            continue
        removed.append(old)
    return removed


def _backup_day(path: Path) -> date | None:
    match = re.match(re.escape(AUTO_PREFIX) + r"(\d{8})_", path.name)
    try:
        return datetime.strptime(match.group(1), "%Y%m%d").date() if match else None
    except ValueError:
        return None


def _daily_and_weekly(files: list[Path]) -> set[Path]:
    """Najnovija kopija svakog dana i svake nedelje iz perioda čuvanja; `files` su od najnovije ka najstarijoj."""
    dated = [(day, path) for path in files if (day := _backup_day(path))]
    if not dated:
        return set()
    newest = dated[0][0]
    monday = newest - timedelta(days=newest.weekday())
    days: dict[date, Path] = {}
    weeks: dict[date, Path] = {}
    for day, path in dated:
        if day > newest - timedelta(days=KEEP_DAYS):
            days.setdefault(day, path)
        week = day - timedelta(days=day.weekday())
        if week >= monday - timedelta(weeks=KEEP_WEEKS):
            weeks.setdefault(week, path)
    return {*days.values(), *weeks.values()}


def auto_backup(db) -> Path | None:
    """Pri zatvaranju programa: kopija ako je uključena u podešavanjima; None ako je isključena.

    Ako je uključena i druga kopija, pravi se i kada prva ne uspe. Folder druge kopije se ne pravi: ako ga nema (USB
    nije priključen), javlja se `SecondBackupError`.
    """
    with db.session() as s:
        settings = auto_settings(s, db.path)
    if not settings.enabled:
        return None
    try:
        path = _first_copy(db, settings)
    except BackupError as err:
        if settings.second_enabled:
            try:
                second = _second_copy(db, settings)
            except SecondBackupError as second_err:
                raise BackupError(f"{err}\n\n{second_err}") from err
            raise BackupError(tr("{0}\n\nDruga kopija je napravljena: {1}", err, second)) from err
        raise
    if settings.second_enabled:
        _second_copy(db, settings)
    return path


def _second_copy(db, settings: AutoSettings) -> Path:
    try:
        path = backup_with_record(db, settings.second_folder, KIND_SECOND)
        prune_auto_backups(settings.second_folder, settings.keep)
    except (BackupError, OSError) as err:
        raise SecondBackupError(tr("Druga kopija nije napravljena (da li je USB priključen?):\n{0}", err)) from err
    return path


def _first_copy(db, settings: AutoSettings) -> Path:
    try:
        settings.folder.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        with db.session() as s:
            record(s, KIND_AUTO, settings.folder, ok=False, message=str(err))
        raise BackupError(tr("Folder za automatsku kopiju nije dostupan: {0}\n{1}", settings.folder, err)) from err
    path = backup_with_record(db, settings.folder, KIND_AUTO)
    prune_auto_backups(settings.folder, settings.keep)
    return path


# --- sažimanje i provera ----------------------------------------------------------------
@dataclass
class CompactResult:
    size_before: int
    size_after: int
    safety_copy: Path


def compact_database(db, safety_dir: Path | None = None) -> CompactResult:
    """„Sažmi i proveri bazu“: provera ispravnosti → kopija baze → VACUUM (posle brisanja mnogo pošiljaka fajl se
    smanjuje) → ponovna provera. Ako baza nije ispravna, ništa se ne menja i javlja se greška."""
    path = Path(db.path)
    if not integrity_ok(path):
        with db.session() as s:
            record(s, KIND_COMPACT, path, ok=False, message=tr("provera ispravnosti nije prošla, baza nije menjana"))
        raise BackupError(tr("Provera ispravnosti baze nije prošla — baza nije menjana. Vratite bazu iz poslednje "
                          "ispravne rezervne kopije (Vrati bazu iz kopije…)."))
    if safety_dir is None:  # folder automatskih kopija iz podešavanja
        with db.session() as s:
            safety_dir = auto_settings(s, path).folder
    safety_dir = Path(safety_dir)
    try:
        safety_dir.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        raise BackupError(tr("Folder za kopiju pre sažimanja nije dostupan: {0}\n{1}", safety_dir, err)) from err
    safety = backup_with_record(db, safety_dir, KIND_BEFORE_COMPACT)
    before = path.stat().st_size
    db.engine.dispose()  # VACUUM traži da nijedna druga veza nema otvorenu transakciju
    con = sqlite3.connect(str(path), isolation_level=None)
    try:
        con.execute("VACUUM")
        con.execute("PRAGMA optimize")
    except sqlite3.Error as err:
        with db.session() as s:
            record(s, KIND_COMPACT, path, ok=False, message=str(err))
        raise BackupError(tr("Sažimanje baze nije uspelo (baza nije menjana): {0}", err)) from err
    finally:
        con.close()
    if not integrity_ok(path):  # ne bi trebalo da se desi; kopija od malopre ostaje za vraćanje
        with db.session() as s:
            record(s, KIND_COMPACT, path, ok=False, message=tr("provera posle sažimanja nije prošla"))
        raise BackupError(tr("Provera posle sažimanja nije prošla. Vratite bazu iz kopije:\n{0}", safety))
    after = path.stat().st_size
    with db.session() as s:
        record(s, KIND_COMPACT, path, message=tr("baza je ispravna; veličina pre {0} B, posle {1} B", before, after))
    return CompactResult(before, after, safety)


# --- vraćanje baze ----------------------------------------------------------------------
def check_backup_file(path: Path) -> str:
    """Proverava da je fajl ispravna baza ovog programa; vraća verziju šeme (Alembic) ili baca BackupError."""
    from alembic.script import ScriptDirectory

    from dnevnik.db.session import alembic_config

    path = Path(path)
    if not path.is_file():
        raise BackupError(tr("Fajl ne postoji: {0}", path))
    try:
        con = _open_readonly(path)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError(tr("Izabrani fajl je oštećen (provera integriteta nije prošla)."))
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"shipment", "company", "courier", "alembic_version"} <= tables:
                raise BackupError(tr("Izabrani fajl nije baza programa Dnevnik brze pošte."))
            version = con.execute("SELECT version_num FROM alembic_version").fetchone()
        finally:
            con.close()
    except sqlite3.DatabaseError as err:
        raise BackupError(tr("Izabrani fajl nije SQLite baza: {0}", err)) from err
    if not version:
        raise BackupError(tr("U izabranom fajlu nije upisana verzija baze."))
    known = {rev.revision for rev in ScriptDirectory.from_config(alembic_config()).walk_revisions()}
    if version[0] not in known:
        raise BackupError(tr("Kopija je napravljena novijom verzijom programa; prvo instalirajte noviju verziju."))
    return version[0]


@dataclass
class RestoreResult:
    db: object  # nova otvorena baza (Database)
    safety_copy: Path
    source_version: str


def restore_backup(db, source: Path, safety_dir: Path | None = None) -> RestoreResult:
    """Vraća bazu iz kopije. Stara `db` se zatvara; koristi se vraćena `RestoreResult.db`."""
    from dnevnik.db.session import open_database

    source = Path(source)
    version = check_backup_file(source)
    if source.resolve() == Path(db.path).resolve():
        raise BackupError(tr("Izabrani fajl je trenutna baza programa."))
    safety_dir = Path(safety_dir) if safety_dir else default_auto_folder(db.path)
    safety_dir.mkdir(parents=True, exist_ok=True)
    safety = backup_with_record(db, safety_dir, KIND_BEFORE_RESTORE)
    # Evidencija kopija i vraćanja i podešavanja programa (izgled, kolone, prozor, automatske kopije…) nisu podaci
    # iz kopije: prenose se u vraćenu bazu (zahtev vlasnika 2026-12-06), a vraćaju se samo podaci o pošiljkama.
    with db.session() as s:
        history = [_record_values(r) for r in s.scalars(
            select(BackupRecord).order_by(BackupRecord.created_at, BackupRecord.id))]
        settings = {row.key: row.value for row in s.scalars(select(Setting))}
    db.close()
    try:
        _copy_into(source, Path(db.path))
        new_db = open_database(db.path, safety_copy=False)  # kopija već postoji; migracije: kopija iz starije verzije se nadograđuje
    except Exception as err:
        _copy_into(safety, Path(db.path))  # vrati stanje od pre pokušaja
        open_database(db.path).close()
        raise BackupError(tr("Vraćanje nije uspelo, baza je ostala kakva je bila: {0}", err)) from err
    with new_db.session() as s:
        s.execute(delete(BackupRecord))
        s.add_all(BackupRecord(**values) for values in history)
        s.execute(delete(Setting))
        s.add_all(Setting(key=key, value=value) for key, value in settings.items())
        s.commit()
        record(s, KIND_RESTORE, source, message=tr("verzija baze u kopiji: {0}", version))
    return RestoreResult(new_db, safety, version)


def _record_values(rec: BackupRecord) -> dict:
    return {"created_at": rec.created_at, "kind": rec.kind, "path": rec.path, "size_bytes": rec.size_bytes,
            "ok": rec.ok, "message": rec.message}


def _copy_into(source: Path, target: Path) -> None:
    """Zamenjuje ceo sadržaj baze `target` sadržajem `source` (SQLite backup API, fajl ostaje isti)."""
    src = _open_readonly(source)
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
