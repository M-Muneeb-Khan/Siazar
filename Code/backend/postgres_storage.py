"""PostgreSQL transport and transaction policy for the shared run store."""

from contextlib import closing, contextmanager
import os
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .storage import BaseRunStore

SCHEMA = "siazar"
INITIAL_MIGRATION = Path(__file__).with_name("migrations") / "postgresql" / "001_initial.sql"


class _PostgresStatements:
    """Adapt the shared SQL's positional markers to Psycopg."""

    def __init__(self, connection):
        self.connection = connection

    def execute(self, statement, params=()):
        return self.connection.execute(statement.replace("?", "%s"), params)

    def executemany(self, statement, params):
        with self.connection.cursor() as cursor:
            cursor.executemany(statement.replace("?", "%s"), params)


class PostgresRunStore(BaseRunStore):
    _row_lock = " FOR UPDATE"
    _sku_search = 'strpos(lower(c.sku), lower(CAST(? AS text) COLLATE "C")) > 0'

    def __init__(self, database_url, *, schema=SCHEMA):
        self.database_url = database_url
        self.schema = schema

    def _connect(self):
        return psycopg.connect(
            self.database_url, connect_timeout=5, row_factory=dict_row, prepare_threshold=None,
        )

    def initialize(self):
        with self._transaction() as db:
            db.execute("SELECT 1 FROM reconciliation_run LIMIT 0")

    @contextmanager
    def _transaction(self, *, write=False):
        with closing(self._connect()) as connection, connection.transaction():
            if write:
                connection.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ WRITE")
            else:
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            connection.execute(
                sql.SQL("SET LOCAL search_path TO pg_catalog, {}, pg_temp").format(
                    sql.Identifier(self.schema)
                )
            )
            yield _PostgresStatements(connection)

    def apply_migration(self):
        """Install the initial schema with a migration owner before starting the API."""
        schema = sql.Identifier(self.schema)
        with closing(self._connect()) as connection, connection.transaction():
            # Serialize concurrent bootstrap commands for this schema.
            connection.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", (f"siazar-migration:{self.schema}",)
            )
            connection.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(schema))
            connection.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM PUBLIC").format(schema))
            connection.execute(
                sql.SQL("SET LOCAL search_path TO {}, pg_catalog, pg_temp").format(schema)
            )
            connection.execute(INITIAL_MIGRATION.read_text(encoding="utf-8"))


def main():
    database_url = os.environ.get("SIAZAR_MIGRATION_DATABASE_URL") or os.environ.get("SIAZAR_DATABASE_URL")
    if not database_url:
        raise SystemExit("Set SIAZAR_MIGRATION_DATABASE_URL or SIAZAR_DATABASE_URL before migrating.")
    PostgresRunStore(database_url).apply_migration()
    print("Siazar PostgreSQL schema is ready.")


if __name__ == "__main__":
    main()
