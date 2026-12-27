# Local development

From the repository root, create the backend virtual environment and verify the baseline.

```sh
git --version
python3 --version
node --version
npm --version
python3 -m venv Code/.venv
Code/.venv/bin/python -m pip --version
Code/.venv/bin/python -c 'import csv, sqlite3; from decimal import Decimal; assert Decimal("19.99") + Decimal("0.01") == Decimal("20.00"); print("SQLite", sqlite3.sqlite_version)'
```

To activate the environment in a shell, run `source Code/.venv/bin/activate`. The reconciliation engine uses Python's standard library. API and test dependencies are installed inside the virtual environment.

| Directory | Purpose |
|---|---|
| `backend/` | Python reconciliation engine, API and SQLite persistence |
| `frontend/` | React and Vite workspace |
| `tests/` | Automated tests |
| `fixtures/` | Fictional inventory and supplier CSVs |

Keep runtime uploads, exports and databases out of Git. The tracked fixture directory is for fictional data only.

## Run the local API

From the repository root, install dependencies and start the API on loopback.

```sh
cd Code
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Open [the interactive API documentation](http://127.0.0.1:8000/docs). To try the
fictional data, send `{"sample": true}` to `POST /api/v1/runs`, then use the
returned ID and revision to compare. The default database is
`Code/siazar.sqlite3` and is ignored by Git. Set `SIAZAR_DB` to use a different
local file. Delete a run through the API to remove its snapshots and decisions.

## Run the local frontend

Keep the API running on port 8000. In a second terminal, from the repository root:

```sh
cd Code/frontend
npm ci
npm run dev
```

Open [Siazar](http://127.0.0.1:5173) and choose **Try sample data** to walk
through mapping, review, finalization, exports, and history. Vite proxies the
API through the same origin. For a local API on another port, set
`SIAZAR_API_TARGET` when starting Vite.

Run `npm run build` from `Code/frontend` to produce the client build.

## Tests

Run the engine and integration tests from the repository root. Integration tests
create their own temporary SQLite databases.

```sh
cd Code
.venv/bin/python -m unittest discover -s tests -v
```

The backend parses CSV bytes with `parse_csv`, suggests mappings with
`suggest_mapping`, and compares two parsed tables with `compare` using
confirmed mappings. Comparison items retain source cells and row numbers.
Only valid changed items are selectable.

### Browser acceptance checks

With the backend virtual environment and frontend dependencies installed, run
these commands from the project root. Playwright starts both test servers with
an isolated SQLite database. Chromium is installed under project dependencies.

```sh
cd Code/frontend
PLAYWRIGHT_BROWSERS_PATH=0 npx playwright install chromium --only-shell
npm run test:e2e
```

### Comparison benchmark

From the repository root:

```sh
cd Code
.venv/bin/python -m tests.benchmark_comparison
```

The benchmark generates both fictional inputs in memory and uses a temporary
SQLite database. Recorded results are in the [test plan](../documentation/05-Test-Plan.md).

## PostgreSQL option

To use Supabase PostgreSQL, put the backend database URI in an ignored
`Code/.env` based on `Code/.env.example`. See the
[PostgreSQL migration guide](../documentation/07-PostgreSQL-Migration.md)
for schema installation, isolated tests, and SQLite rollback.
