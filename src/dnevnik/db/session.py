"""Otvaranje baze: kreiranje foldera, Alembic migracije, sesije."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import URL, Engine, create_engine, event, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from dnevnik.i18n import tr
from dnevnik.paths import resource_dir


@dataclass
class Database:
    path: Path
    engine: Engine
    session_factory: sessionmaker[Session]

    def session(self) -> Session:
        return self.session_factory()

    def close(self) -> None:
        # SQLite preporučuje `PRAGMA optimize` pri zatvaranju: sam osveži statistiku koju koristi za brže pretrage
        # (obično ne radi ništa i traje delić sekunde). Greška tu ne sme da spreči zatvaranje.
        try:
            with self.engine.connect() as connection:
                connection.exec_driver_sql("PRAGMA optimize")
        except Exception:  # noqa: BLE001
            pass
        self.engine.dispose()


def _unicode_lower(value):
    return value.lower() if isinstance(value, str) else value


_FOLD = str.maketrans({"š": "s", "č": "c", "ć": "c", "ž": "z", "đ": "d"})


def fold_text(value):
    """Tekst za pretragu bez obzira na velika slova i kvačice: „Đorđe Šćekić“ → „dorde scekic“.

    I „dj“ se izjednačava sa „đ“ („Djordje“ = „Đorđe“), jer se tako često piše bez srpskih slova.
    """
    if not isinstance(value, str):
        return value
    return value.lower().translate(_FOLD).replace("dj", "d")


def sql_fold(expression):
    """SQL izraz za `fold_text` (funkcija se registruje pri svakom otvaranju veze)."""
    return func.dnevnik_fold(expression)


def id_in(column, ids):
    """Kao `column.in_(ids)`, ali za neograničen broj: SQLite prima najviše 32.766 vrednosti u jednom upitu."""
    return column.in_(select(func.json_each(json.dumps(list(ids))).table_valued("value").c.value))


def _enable_foreign_keys(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
    # SQLite-ov lower() menja samo ASCII slova; pretraga mora da nađe „Šabac“ i kad se ukuca „šabac“.
    dbapi_connection.create_function("lower", 1, _unicode_lower, deterministic=True)
    # Pretraga „sabac“ nalazi i „Šabac“ (korisnik često kuca bez srpskih slova).
    dbapi_connection.create_function("dnevnik_fold", 1, fold_text, deterministic=True)


def migrations_dir() -> Path:
    return resource_dir() / "migrations"


# Poslednja migracija (test proverava da je ista kao u Alembic-u). Kad je baza već na njoj, Alembic se pri
# pokretanju ni ne učitava (FAZA 5: brže pokretanje). Uz svaku novu migraciju ovde se upisuje njena oznaka.
HEAD_REVISION = "0016"


class NewerDatabaseError(RuntimeError):
    """Bazu je nadogradila novija verzija programa; poruka je namenjena korisniku."""


def current_revision(engine: Engine) -> str | None:
    """Verzija šeme upisana u bazi (tabela alembic_version) ili None za novu/praznu bazu."""
    with engine.connect() as connection:
        exists = connection.execute(
            text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='alembic_version'")).first()
        if not exists:
            return None
        row = connection.execute(text("SELECT version_num FROM alembic_version")).first()
        return row[0] if row else None


def alembic_config():
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()).replace("%", "%%"))  # „%“ je za Alembic poseban znak
    return cfg


def upgrade_to_head(engine: Engine) -> None:
    """Nadogradnja baze. Migracija koja menja kolonu u SQLite-u pravi tabelu iznova (npr. 0008 za pošiljke), a
    brisanje stare tabele ne prolazi dok druge tabele (istorija, fakture) pokazuju na nju — zato se strani ključevi
    tokom nadogradnje isključuju (kako preporučuje SQLite), a pre potvrde se proverava da su sve veze ispravne.
    Ako je baza već na poslednjoj verziji šeme, ništa se ne radi."""
    if current_revision(engine) == HEAD_REVISION:
        return
    from alembic import command  # učitava se samo kad baza zaista treba nadogradnju

    cfg = alembic_config()
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")  # radi samo van transakcije
        connection.commit()
        try:
            with connection.begin():
                cfg.attributes["connection"] = connection
                command.upgrade(cfg, "head")
                broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if broken:
                    raise RuntimeError(tr("Nadogradnja baze nije uspela: neispravne veze u tabelama ({0}).", broken[:3]))
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()


def open_database(path: Path, safety_copy: bool = True) -> Database:
    """Otvara bazu na putanji; ako ne postoji, pravi je. Uvek primenjuje migracije.

    Pre nadogradnje postojeće baze pravi se kopija (1.2.6). Migracija u SQLite-u nije uvek poništiva do kraja (npr.
    napravljena tabela ostaje), pa se posle neuspele nadogradnje sadržaj baze vraća iz te kopije.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # hide_parameters: poruke grešaka baze ne sadrže vrednosti (podatke iz pošiljaka) — važi i za dnevnik grešaka.
    engine = create_engine(URL.create("sqlite", database=str(path)), hide_parameters=True)
    event.listen(engine, "connect", _enable_foreign_keys)
    copy = None
    try:
        revision = current_revision(engine)
        if revision is not None and revision > HEAD_REVISION:
            raise NewerDatabaseError(tr("Ovu bazu je koristila novija verzija programa, pa ova verzija ne može da je otvori. "
                                        "Podaci nisu oštećeni. Pokrenite noviju verziju programa.\n\nBaza: {0}", path))
        if safety_copy and revision is not None and revision < HEAD_REVISION:
            from dnevnik.services.backup import copy_before_upgrade

            copy = copy_before_upgrade(path)
        upgrade_to_head(engine)
    except Exception:
        engine.dispose()
        if copy is not None:
            from dnevnik.services.backup import _copy_into

            _copy_into(copy, path)
        raise
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    if copy is not None:
        from dnevnik.services.backup import finish_upgrade

        with factory() as session:
            finish_upgrade(session, copy)
    return Database(path=path, engine=engine, session_factory=factory)
