"""Isolated PostgreSQL schemas for fictional-data test runs."""

from contextlib import contextmanager
from uuid import uuid4

from psycopg import sql

from backend.postgres_storage import PostgresRunStore


@contextmanager
def temporary_postgres_store(database_url):
    schema = f"siazar_test_{uuid4().hex}"
    store = PostgresRunStore(database_url, schema=schema)
    store.apply_migration()
    try:
        yield store
    finally:
        with store._connect() as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )
