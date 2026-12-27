# Siazar | Data model and ERD

Design draft 0.1 | 27 December 2026

## Why use a database?

The CSVs are inputs, not the source of truth after review. SQLite stores each reconciliation run, imported snapshots and decisions. This makes it possible to reopen an earlier run and reproduce its export while leaving its uploaded files untouched.

```mermaid
erDiagram
    RECONCILIATION_RUN ||--o{ IMPORT_FILE : contains
    IMPORT_FILE ||--o{ IMPORT_ROW : contains
    RECONCILIATION_RUN ||--o{ COMPARISON_ITEM : produces
    IMPORT_ROW o|--o{ COMPARISON_ITEM : inventory_source
    IMPORT_ROW o|--o{ COMPARISON_ITEM : supplier_source
    COMPARISON_ITEM ||--o| REVIEW_DECISION : has

    RECONCILIATION_RUN {
        text id PK
        text created_at
        text status
        text currency
        int revision
        text finalized_at
    }
    IMPORT_FILE {
        text id PK
        text run_id FK
        text source_kind
        text display_name
        text headers_json
        text mapping_json
        int row_count
    }
    IMPORT_ROW {
        text id PK
        text file_id FK
        int row_number
        text original_values_json
        text sku
        text price_decimal
        int stock_quantity
        text validation_errors_json
    }
    COMPARISON_ITEM {
        text id PK
        text run_id FK
        text inventory_row_id FK
        text supplier_row_id FK
        text sku
        text classification
        text reason
    }
    REVIEW_DECISION {
        text item_id PK, FK
        text decision
        text decided_at
    }
```

## Table notes

| Table | Purpose and constraints |
|---|---|
| reconciliation_run | One comparison session. Status: draft, compared, finalized. Revision increments when inputs or mappings change. |
| import_file | Exactly one current inventory and one supplier file per run before comparison. Unique (run_id, source_kind). Store original ordered headers and confirmed mapping. |
| import_row | One parsed source row. Unique (file_id, row_number). Preserve original field values and normalized values; invalid normalized fields may be null. Store canonical decimal prices as text to avoid floating point rounding. |
| comparison_item | One item per unambiguous matched or unmatched SKU, or a blocked logical SKU group. Source pointers are nullable when no row exists or duplicates make a single pointer unsafe. Row-level errors remain on import rows. Blank SKU rows are reported independently. |
| review_decision | Optional decision per comparison item; approve or skip. No record means pending. Only valid changed items can be approved. |

Enable SQLite foreign keys. A comparison item and its referenced import rows must belong to the same run; enforce this in the service and tests. Do not enforce unique SKU in import_row: we need to detect duplicates rather than discard evidence.

## Consistency rules

- For a valid SKU with exactly one row in each file, compare the normalized values.
- A duplicate grouping is blocked. Do not pick a representative row to apply. Link all offending source row numbers in the exceptions report from the imported snapshots.
- Changing a mapping or replacing an input clears stale comparison items and decisions within a transaction. Finalized runs cannot change.
- Finalizing records the exact decisions atomically and freezes the snapshots. Export recomputes from the frozen inventory rows and approved comparisons, so retrying a download does not make additional changes.
- Keep the original input ordering, including rows with missing or duplicate SKUs. Reports show source and row number rather than silently dropping rows.

## Storage and privacy

Use an application-local SQLite file ignored by Git. Keep data for local review, provide a delete-run control before using real datasets, and never reuse real supplier/CV/client exports in the public demo. A public deployment would need independent sessions and data retention controls; that is a follow-up design decision, not part of this local MVP.
