"""Upgrade a local demo database made before account transfer was added, keeping its rows.

SQLite cannot make a column optional in place, so the payments table is rebuilt.
"""
import shutil

from sqlalchemy import inspect, text
from sqlalchemy.schema import CreateTable

from .transaction import Transaction


def upgrade(engine):
    table = Transaction.__table__
    inspector = inspect(engine)
    if not inspector.has_table(table.name):
        return
    old = [c["name"] for c in inspector.get_columns(table.name)]
    if "method" in old:
        return
    if engine.url.database not in (None, "", ":memory:"):
        shutil.copy2(engine.url.database, f"{engine.url.database}.before-upgrade.db")
    columns = ", ".join(old)
    create = str(CreateTable(table).compile(engine)).replace(
        f"CREATE TABLE {table.name} ", f"CREATE TABLE {table.name}_new ", 1)
    with engine.begin() as connection:
        connection.execute(text(create))
        connection.execute(text(
            f"INSERT INTO {table.name}_new ({columns}) SELECT {columns} FROM {table.name}"))
        connection.execute(text(f"DROP TABLE {table.name}"))
        connection.execute(text(f"ALTER TABLE {table.name}_new RENAME TO {table.name}"))
        for index in table.indexes:
            index.create(connection)
