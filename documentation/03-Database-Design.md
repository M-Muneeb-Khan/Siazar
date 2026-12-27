# Siazar | Data model and ERD

Design draft 0.1 | 27 December 2026

## Why use a database?

The CSVs are inputs, not the source of truth after review. The database stores each reconciliation run, imported snapshots and decisions. This makes it possible to reopen an earlier run and reproduce its export while leaving its uploaded files untouched.

```mermaid
erDiagram
    RECONCILIATION_RUN ||--o{ IMPORT_FILE : contains
    IMPORT_FILE ||--o{ IMPORT_ROW : contains
    RECONCILIATION_RUN ||--o{ COMPARISON_ITEM : produces
    COMPARISON_ITEM ||--o{ COMPARISON_SOURCE : links
    IMPORT_ROW ||--o| COMPARISON_SOURCE : identifies
    COMPARISON_ITEM ||--o| REVIEW_DECISION : has
```

## Table notes

| Table | Key and purpose |
|---|---|
| reconciliation_run | `id`. Stores timestamps, currency, status, and revision. |
| import_file | `(run_id, kind)`. Stores display name, ordered headers, and confirmed mapping. |
| import_row | `(run_id, kind, line_number)`. Stores original cells and, after comparison, normalized values and field issues. |
| comparison_item | `(run_id, id)`. Stores SKU and classification. A blank SKU row is an independent item. |
| comparison_source | `(run_id, item_id, kind, line_number)`. Links every source row to its item, including all rows in a duplicate group. Composite foreign keys enforce that sources and items belong to the same run. |
| review_decision | `(run_id, item_id)`. Stores an optional approve or skip decision and its timestamp. Only valid changed items can be approved. |

SQLite foreign keys are enabled on each connection. Deleting a run cascades to
its snapshots, items, source links and decisions. Prices and stock are stored
as text after normalization to preserve exact decimal values and Python
integers beyond SQLite's 64-bit integer range. The API serializes prices as
strings and stock as integers.

## Consistency rules

- For a valid SKU with exactly one row in each file, compare the normalized values.
- A duplicate grouping is blocked. Do not pick a representative row to apply. Link all offending source row numbers in the exceptions report from the imported snapshots.
- Changing a mapping or replacing an input clears stale comparison items and decisions within a transaction. Finalized runs cannot change.
- Finalizing freezes the saved decisions and snapshots in a transaction. Export recomputes from the frozen inventory rows and approved comparisons, so retrying a download does not make additional changes.
- Keep the original input ordering, including rows with missing or duplicate SKUs. Reports show source and row number rather than silently dropping rows.

## Storage and privacy

Use an application-local SQLite file ignored by Git. Keep data for local review, provide a delete-run control before using real datasets, and never reuse real supplier/CV/client exports in the public demo. A public deployment would need independent sessions and data retention controls; that is a follow-up design decision, not part of this local MVP.

## PostgreSQL storage option

The PostgreSQL adapter uses the same logical tables and composite foreign keys
inside a private application schema. Original cells, normalized prices and
normalized stock retain their existing storage representations. Python
continues to compare prices as Decimal and use integer quantities. The API
continues to return prices as strings and stock as integers, with exact
stock text for display.

SQLite reserves a write transaction with BEGIN IMMEDIATE. PostgreSQL uses
READ COMMITTED for writes and locks the run row before checking state or
revision. Edits, invalidation, review decisions, and finalization remain
atomic. Independent runs can write concurrently. PostgreSQL uses a read-only
REPEATABLE READ transaction for multi-query reads so an export, item page,
or run summary sees one snapshot.

See the [migration and rollback guide](07-PostgreSQL-Migration.md).
