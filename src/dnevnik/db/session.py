"""Otvaranje baze: kreiranje foldera, Alembic migracije, sesije."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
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


def _enable_foreign_keys(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
    # SQLite-ov lower() menja samo ASCII slova; pretraga mora da nađe „Šabac“ i kad se ukuca „šabac“.
    dbapi_connection.create_function("lower", 1, _unicode_lower, deterministic=True)


def migrations_dir() -> Path:
    return resource_dir() / "migrations"


def upgrade_to_head(engine: Engine) -> None:
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir()))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")


def open_database(path: Path) -> Database:
    """Otvara bazu na putanji; ako ne postoji, pravi je. Uvek primenjuje migracije."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}")
    event.listen(engine, "connect", _enable_foreign_keys)
    upgrade_to_head(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    return Database(path=path, engine=engine, session_factory=factory)
