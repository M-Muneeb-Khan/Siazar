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

## Hosted demo decision

The portfolio version uses fictional inventory. Keep SQLite when moving it
online so the demo can run independently of the developer's laptop. Use a
single long-running application instance with HTTPS. Serve the built React
client and the FastAPI routes on the same origin. Configure `SIAZAR_DB` to
point to a file on the host's persistent volume so runs survive restarts and
redeploys.

Before sharing a public URL, scope runs to the visitor's session, limit the
public workflow to the bundled fixtures, and expire saved demo runs. Verify
the deployed sample workflow and restart behavior with fictional data.
Hosting provider selection and deployment are a follow-up. The current
portfolio deliverables are local setup, test evidence, screenshots, and a
recorded walkthrough.

PostgreSQL is also available as an optional backend for the fictional demo.
See the [Supabase migration guide](07-PostgreSQL-Migration.md) to try it before
choosing storage for a hosted deployment.
