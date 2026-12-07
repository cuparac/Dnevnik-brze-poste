"""Otvaranje baze: kreiranje foldera, Alembic migracije, sesije."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event, func
from sqlalchemy.orm import Session, sessionmaker

from dnevnik.paths import resource_dir


@dataclass
class Database:
    path: Path
    engine: Engine
    session_factory: sessionmaker[Session]

    def session(self) -> Session:
        return self.session_factory()

    def close(self) -> None:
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


def upgrade_to_head(engine: Engine) -> None:
    """Nadogradnja baze. Migracija koja menja kolonu u SQLite-u pravi tabelu iznova (npr. 0008 za pošiljke), a
    brisanje stare tabele ne prolazi dok druge tabele (istorija, fakture) pokazuju na nju — zato se strani ključevi
    tokom nadogradnje isključuju (kako preporučuje SQLite), a pre potvrde se proverava da su sve veze ispravne."""
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")  # radi samo van transakcije
        connection.commit()
        try:
            with connection.begin():
                cfg.attributes["connection"] = connection
                command.upgrade(cfg, "head")
                broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if broken:
                    raise RuntimeError(f"Nadogradnja baze nije uspela: neispravne veze u tabelama ({broken[:3]}).")
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()


def open_database(path: Path) -> Database:
    """Otvara bazu na putanji; ako ne postoji, pravi je. Uvek primenjuje migracije."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}")
    event.listen(engine, "connect", _enable_foreign_keys)
    upgrade_to_head(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    return Database(path=path, engine=engine, session_factory=factory)
