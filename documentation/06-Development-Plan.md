# Siazar | Development plan

Planning notes, 27 December 2026

## Before writing code

Review the requirements, flow, ERD, API contract and test plan. Adjust any mismatches now. Confirm the project name and no live external integrations in v1. Initialize a Git repository at the parent project folder so documentation and implementation can be reviewed in the same repo. Do not commit credentials, local databases, uploaded files or generated exports.

## Suggested implementation order

| Stage | Work | Finish condition |
|---|---|---|
| 1 | Environment and baseline | Verify Git, Node/npm and Python versions, create local environments, add repo README and ignore rules. |
| 2 | Reconciliation logic | Build and test pure Python CSV parsing, mapping, normalization and classification using the fictional fixture. |
| 3 | Persistence and API | Implement SQLite schema, snapshot history, approvals and export endpoints; run integration tests. |
| 4 | UI | First build the actual workflow, then polish spacing, tables, summary cards, error states and mobile responsiveness. |
| 5 | End-to-end validation | Run the acceptance matrix and compare exported CSVs against expected values. Record actual results. |
| 6 | Portfolio delivery | Refine README, include design docs and screenshots, produce a short demo using fictional data. Decide whether and how to deploy afterward. |

Use small, meaningful commits rather than one final code dump. Example progression: `docs: agree MVP scope`, `feat: validate CSV inputs`, `feat: compare inventory by SKU`, `test: cover duplicate and invalid rows`, `feat: persist review history`, `feat: build review dashboard`, `docs: record verified test results`. These are suggested commit messages, not commits that already exist.

## Technical decisions

- React + Vite for a fast, responsive UI.
- Python + FastAPI for the processing and typed API surface; SQLite instead of a hosted DB in the initial build.
- Data model is deliberately about reconciliation runs, not a full inventory management platform.
- Use synthetic records for the demo. Never expose actual supplier data or imply a paid client engagement.

## When to stop

Do not start another portfolio project until this one has a functioning import, mapping, comparison and export, a consistent UI and credible tests. A clean, working v1 matters more than extra features.

## Storage and hosting status

SQLite is the local default. Supabase PostgreSQL is an optional backend and
was verified in Stage 7 with fictional data, including persistence after
an API restart. The public demo is still pending. See the
[PostgreSQL migration guide](07-PostgreSQL-Migration.md).

## Outstanding work

| Stage | Status | Finish condition |
| --- | --- | --- |
| 8 · Visitor isolation | Pending | Give each browser session its own demo runs. Enforce ownership across listing, detail, mutations, deletion, and exports. Restrict the public workflow to bundled fictional fixtures and expire abandoned runs. Verify isolation with independent browser sessions. |
| 10 · CI | Pending | Automate the frontend build, Python tests, and Playwright workflows. Exercise PostgreSQL against a disposable test database with fictional data. |
| 11 · Final video and landing page | Pending | Record a new walkthrough of the current UI and prepare the landing page with current screenshots, setup context, and verified results. |
| 12 · Hosting | Pending | Choose the host after isolation and CI pass. Serve the React build and FastAPI on the same HTTPS origin, keep the database credential in the host's secrets, and verify the hosted sample workflow and restart persistence before sharing a public URL. |

The current UI pass covers upload, mapping, review, export, and history.
The Stage 6 screenshots and recording document the earlier portfolio build.
