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

To activate the environment in a shell, run `source Code/.venv/bin/activate`. The reconciliation engine uses Python's standard library. Backend and frontend dependencies will be added locally when their stages require them.

| Directory | Purpose |
|---|---|
| `backend/` | Python reconciliation engine and later API and persistence |
| `frontend/` | Future React and Vite application |
| `tests/` | Automated tests |
| `fixtures/` | Fictional inventory and supplier CSVs |

Keep runtime uploads, exports and databases out of Git. The tracked fixture directory is for fictional data only.

## Reconciliation engine

Run the engine tests from the repository root.

```sh
cd Code
.venv/bin/python -m unittest discover -s tests -v
```

The backend parses CSV bytes with `parse_csv`, suggests mappings with
`suggest_mapping`, and compares two parsed tables with `compare` using
confirmed mappings. Comparison items retain source cells and row numbers.
Only valid changed items are selectable.
