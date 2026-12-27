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

To activate the environment in a shell, run `source Code/.venv/bin/activate`. The baseline uses Python's standard library. Backend and frontend dependencies will be added locally when their stages require them.

| Directory | Purpose |
|---|---|
| `backend/` | Python reconciliation engine and later API and persistence |
| `frontend/` | Future React and Vite application |
| `tests/` | Automated tests |
| `fixtures/` | Fictional input and expected output files |

Keep runtime uploads, exports and databases out of Git. The tracked fixture directory is for fictional data only.
