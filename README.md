# Siazar

Siazar compares a supplier CSV with an existing inventory. An operator can
review proposed price and stock changes by SKU, approve the ones to apply, and
download an updated inventory CSV and an exceptions report.

[Try the live Siazar demo](https://siazar.onrender.com) ·
[Watch the current Siazar walkthrough (MP4)](documentation/media/Siazar-Portfolio.mp4) ·
[Project and design documents](documentation/README.md)

![Stage 6 review screen showing a fictional comparison](documentation/media/review-changes.png)

The live demo uses fictional data only, with isolated visitor sessions. Free hosting can take 50 seconds or more to wake after inactivity.

The MP4 walkthrough shows the updated light workspace with fictional data. The screenshots and [original Stage 6 recording](documentation/media/siazar-demo.webm) preserve earlier development evidence.

## Try the demo locally

Start the API from the repository root. It uses SQLite by default.

```sh
cd Code
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

In a second terminal, from the repository root:

```sh
cd Code/frontend
npm ci
npm run dev
```

Open [Siazar on localhost](http://127.0.0.1:5173) and choose **Try sample data**.
Confirm the suggested columns, compare the two CSVs, approve SKU `00124`, and
finalize. You can download both CSVs and reopen the run from **History**.
The example uses fictional inventory. See the
[local development guide](Code/README.md) for test commands and database settings.

## How it works

React and Vite provide the workspace. FastAPI validates uploads and handles
the review workflow. A pure Python engine compares exact, case-sensitive
SKUs after trimming outer whitespace. Price uses decimal arithmetic and
stock uses whole numbers. The SQLite and PostgreSQL adapters save imported
snapshots, comparison results, and approvals so finalized exports can be
reproduced.

To use Supabase PostgreSQL, copy [the environment template](Code/.env.example)
to the ignored `Code/.env`, set the server-side `SIAZAR_DATABASE_URL`, and
apply the schema before starting FastAPI. See the
[PostgreSQL migration guide](documentation/07-PostgreSQL-Migration.md) for
TLS setup, verification, and rollback to SQLite.

Siazar accepts UTF-8 CSVs up to **5 MiB and 5,000 data rows per file**.
Only approved changes are applied. Invalid rows and duplicate SKUs are
blocked. Unmatched SKUs appear in the exceptions report and are left out of
automatic updates. This is a standalone inventory review tool.

| Column mapping | Finalized run |
| --- | --- |
| ![File previews and confirmed SKU, price and stock mappings](documentation/media/column-mapping.png) | ![Finalized run showing one approved change and both CSV links](documentation/media/finalized-run.png) |

## Verified results

Stage 5 passed **16 acceptance cases**, supported by 21 Python tests, two
Chromium workflows, and a benchmark. The inventory export matched the expected
fictional fixture, and both reports were identical after reopening the run.
The median API comparison time across five local trials was **0.162 seconds**
for two 5,000-row CSVs. [Acceptance matrix and benchmark details](documentation/05-Test-Plan.md)

Stage 7 verified the fictional workflow on Supabase PostgreSQL 17.12. The
finalized run remained in history after an API restart, and both CSV
downloads were byte-identical. [Supabase verification results](documentation/07-PostgreSQL-Migration.md#stage-7-supabase-verification)

The public demo uses the same reconciliation engine and interface but accepts
only the bundled fictional sample data. Private local development still supports
uploads and Supabase PostgreSQL. The public service uses isolated temporary
SQLite stores, not the live database. It runs as a single same-origin service
and visitor history expires after an hour. See the
[public demo deployment guide](documentation/08-Public-Demo.md).
