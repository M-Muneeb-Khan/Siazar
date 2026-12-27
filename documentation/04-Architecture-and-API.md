# Siazar | Architecture and API contract

Design draft 0.1 | 27 December 2026

## System overview

```mermaid
flowchart LR
    U[Inventory operator] --> UI[React + Vite interface]
    UI <--> API[FastAPI HTTP API]
    API --> V[CSV parser and validator]
    V --> E[Reconciliation engine]
    API <--> DB[(SQLite or PostgreSQL history)]
    E --> DB
    API --> X[CSV export service]
    X --> UI
```

Keep the first release simple. React handles upload, mapping, review and history screens. FastAPI owns the validation, comparison, approvals and export rules. SQLite or PostgreSQL saves run records. The reconciliation engine should be pure Python functions that can be unit tested independently of the API and database.

## Expected development layout

```text
Siazar/
  documentation/
  Code/
    frontend/
    backend/
    tests/
    fixtures/
    README.md
```

Use a Python virtual environment rather than installing packages globally. Use a locked npm dependency file. No paid services, OAuth or container infrastructure needed for the initial working prototype.

## Local API

Base path: `/api/v1`. All JSON error responses return a readable message and, when available, field or source row details. Use 400 for invalid input, 404 for missing runs, 409 for invalid state/stale revision, 413 for oversized uploads and 422 for ambiguous/missing mapping.

| Method and endpoint | Input | Result |
|---|---|---|
| POST /runs | optional currency, sample flag | 201: new run ID, status, revision |
| PUT /runs/{id}/files/{kind} | multipart field `file`; kind = inventory or supplier; optional query `revision` | 200: headers, row count, up to five preview rows, mapping suggestions, updated revision |
| PUT /runs/{id}/mapping | revision, both mappings | 200: validated mappings and revision |
| POST /runs/{id}/compare | revision | 200: counts, classifications, revision |
| GET /runs/{id}/items | optional classification, search, page, page_size | 200: items with old/new values, source row references and decision |
| PUT /runs/{id}/decisions | revision and `decisions` array of `{item_id, decision}` objects | 200: saved decisions and approval count |
| POST /runs/{id}/finalize | revision | 200: finalized summary; reject stale or repeat mutations |
| GET /runs/{id}/export/inventory | finalized run | 200: CSV attachment |
| GET /runs/{id}/export/exceptions | finalized run | 200: CSV attachment with source, row, SKU, reason and classification |
| GET /runs | page and page_size | 200: run history |
| GET /runs/{id} | run ID, optional `include_previews` | 200: metadata, counts, mappings and status |
| DELETE /runs/{id} | explicit user action in app | 204: remove the run and related records |

Example mapping body:

```json
{
  "revision": 2,
  "inventory": {"sku":"SKU","price":"Retail Price","stock":"On Hand"},
  "supplier": {"sku":"Product Code","price":"New Price","stock":"Available"}
}
```

Example comparison item (synthetic):

```json
{
  "sku": "00124",
  "classification": "changed",
  "inventory": {"price": "19.99", "stock": 10},
  "supplier": {"price": "21.49", "stock": 8},
  "decision": null,
  "selectable": true
}
```

## Implementation rules

- Validate required mappings and enforce the state transition draft > compared > finalized. Replacement inputs and mapping changes may move a nonfinalized run back to draft.
- Keep pure parsing/normalization, reconciliation, storage and CSV export modules separate. Compare using Decimal and integer quantities; serialize prices as strings.
- Enforce file and row limits on the server. Do not trust MIME type, file name, formulas or values from client input. Parse as CSV only; reject unsupported encoding or explain it.
- Escape formula-like text fields when generating spreadsheet-readable CSV, including leading equals, plus, minus, at sign and control characters, while preserving validated numeric fields.
- Bind local API to localhost with a narrow CORS allowlist for the frontend during development; no secrets in JS or Git. Production deployment and multiuser security require separate review.
- Audit counts and final decisions internally, without logging complete uploaded records unnecessarily.
- API endpoint details may be refined during implementation; update this document when decisions change rather than silently diverging.

## Stage 2 input handling

The engine accepts comma-delimited UTF-8 CSVs with an optional UTF-8 BOM and a
header row with distinct, nonblank column names. It skips completely empty
lines and reports the first physical line of each CSV record. It enforces the
5 MiB (5,242,880 byte) and 5,000 data row limits, with the standard-library CSV
reader's field size limit also applying. Mapping suggestions use known header
aliases and omit fields with multiple candidates. An operator can confirm
distinct columns even when their names have no known alias.

Prices accept unsigned decimal notation with a period as the decimal separator.
Stock accepts unsigned whole numbers. Surrounding whitespace is stripped for
validation and SKU matching, and original cells are kept in the parsed snapshot.
Duplicate SKUs are grouped before row-level errors are classified, so a
duplicate stays blocked and all its validation issues remain available.

## Stage 3 workflow details

Sample runs start at revision 0 with both fictional files loaded and their
unambiguous mappings prefilled. Uploads to a regular run return mapping
suggestions for the client to confirm. Replacing a file clears that file's
mapping and invalidates the comparison and review decisions. The counterpart
mapping stays available.

Every successful upload, mapping confirmation, comparison, decision batch, and
finalization increments the revision. Uploads accept an optional revision
query parameter. Clients should supply it when replacing an input. Other
mutations in the review workflow require the current revision in the JSON
body. A repeated comparison requires a return to draft via an input or mapping
change. Rejected requests preserve the previous revision and snapshot.

Decision batches apply atomically. Only changed items can be approved, while
`skip` records an explicit decision. Pending items are excluded from approved
updates on finalization. Item responses include `id` and a `sources` object
with separate inventory and supplier arrays. The convenient `inventory` and
`supplier` fields are null when the corresponding source has zero or multiple
rows. Individual source rows include their line number, price, stock, and
field issues. The paginated responses include `page`, `page_size`, and `total`.

## Stage 4 browser integration

Vite proxies `/api` to FastAPI on loopback. Run detail with
`include_previews=true` includes the first five rows and mapping suggestions
for each uploaded file, so draft runs can resume mapping from history. Each
comparison source also includes `stock_text`, the exact integer as decimal
text for display in JavaScript. The existing `stock` field remains an integer.

## Storage adapters

SQLite is the default. If `SIAZAR_DATABASE_URL` is set, FastAPI connects to
PostgreSQL through Psycopg using a backend-only credential. A Supabase
database can be used via its direct connection or session pooler. Both
adapters share the run workflow, preserve the HTTP contract, and call the
same parser, reconciliation engine, and CSV renderers. The frontend continues
to call FastAPI for every operation.

PostgreSQL checks revisions under a per-run row lock and uses transaction
snapshots for reads. Comparison writes and source retrieval are batched
to avoid one database exchange per CSV row. See the
[PostgreSQL migration guide](07-PostgreSQL-Migration.md) for setup and verification.
