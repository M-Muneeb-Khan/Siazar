"""Start the browser suite's API with isolated SQLite or PostgreSQL storage."""

from contextlib import ExitStack
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from backend.api import create_app
from backend.storage import RunStore


def main():
    with ExitStack() as resources:
        database_url = os.environ.get("SIAZAR_TEST_POSTGRES_URL")
        if database_url:
            from tests.postgres_support import temporary_postgres_store

            store = resources.enter_context(temporary_postgres_store(database_url))
        else:
            directory = resources.enter_context(TemporaryDirectory())
            store = RunStore(Path(directory) / "acceptance.sqlite3")

        uvicorn.run(create_app(store=store), host="127.0.0.1", port=8015)


if __name__ == "__main__":
    main()
