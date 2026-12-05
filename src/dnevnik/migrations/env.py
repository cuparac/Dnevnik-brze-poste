"""Alembic okruženje. Konekciju prosleđuje dnevnik.db.session.upgrade_to_head."""

from alembic import context

from dnevnik.db.models import Base

target_metadata = Base.metadata

connection = context.config.attributes.get("connection")
if connection is None:
    raise RuntimeError("Migracije se pokreću iz aplikacije (dnevnik.db.session.upgrade_to_head).")

context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
with context.begin_transaction():
    context.run_migrations()
