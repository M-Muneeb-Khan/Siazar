# Siazar

Siazar compares a supplier CSV with an existing inventory. An operator can
review proposed price and stock changes by SKU, approve the ones to apply, and
download an updated inventory CSV and an exceptions report.

[Watch the short walkthrough](documentation/media/siazar-demo.webm) ·
[Project and design documents](documentation/README.md)

![Siazar review screen showing two changes, two unmatched SKUs, and two blocked items](documentation/media/review-changes.png)

## Try the demo locally

Start the API from the repository root.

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
stock uses whole numbers. SQLite keeps imported snapshots, comparison results,
and approvals so finalized exports can be reproduced.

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

The portfolio demo currently runs locally. The hosted-demo plan retains
SQLite and uses fictional data. [Hosting decision](documentation/06-Development-Plan.md#hosted-demo-decision)
