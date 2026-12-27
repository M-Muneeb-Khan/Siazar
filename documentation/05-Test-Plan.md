# Siazar | Test plan

Design draft 0.1 | 27 December 2026

Stage 5 verification used fictional CSVs, temporary SQLite databases, and a local Chromium browser. The matrix identifies the evidence for each case.

## Fixture

Current inventory CSV:

```csv
SKU,Product,Price,Stock,Category
00124,Desk Lamp,19.99,10,Lighting
124,USB Cable,4.50,30,Accessories
S-003,Notebook,3.20,20,Stationery
S-004,Pen Set,8.00,5,Stationery
S-005,Mouse,12.00,4,Accessories
S-006,Stand,18.00,6,Accessories
```

Supplier CSV:

```csv
Product Code,New Price,Available
00124,21.49,8
124,4.50,30
S-003,3.50,0
S-005,13.00,-2
S-006,18.50,9
S-006,19.00,7
NEW-01,5.00,12
```

Expected logical classification: 2 changed (00124, S-003), 1 unchanged (124), 1 existing-only (S-004), 1 invalid (S-005), 1 duplicate group (S-006), 1 supplier-only (NEW-01). Two supplier rows are in the duplicate group; exception details show both. No SKU is added or removed.

If only 00124 is approved, exported inventory has the original six rows and headers, with 00124 price 21.49 and quantity 8. Every other row is unchanged, including S-003 even though its proposed stock is a valid zero.

## Acceptance matrix

| Case | Requirement | Action and expected result | Actual |
|---|---|---|---|
| T01 | FR-01 | Upload fixture. Both files are read, headers/preview correct. | Pass. API fixture uploads and browser mapping previews. |
| T02 | FR-02 | Map different supplier headers; an ambiguous mapping fails clearly. | Pass. Engine omits ambiguous suggestions, API rejects reused mappings, and browser blocks comparison. |
| T03 | FR-03 | Blank SKU, negative stock, nonnumeric and invalid price are reported. | Pass. Engine tests verify field issues for missing SKU and invalid price and stock. |
| T04 | FR-04 | 00124 matches only 00124, not 124; differing case stays distinct. | Pass. Fixture and case-sensitive engine comparison tests. |
| T05 | FR-05 | Fixture classifications equal the expected counts above. | Pass. API fixture comparison returned all six expected counts. |
| T06 | FR-03/06 | Duplicate S-006 and invalid S-005 cannot be approved. | Pass. API rejected both approvals and Chromium showed both controls disabled. |
| T07 | FR-06 | Approve 00124 only, then finalize. No other changes are accepted. | Pass. Chromium approved only 00124 and showed one approval at finalization. |
| T08 | FR-07 | Export preserves row and column order, changes only 00124; exception report contains blocked rows and unmatched SKUs. | Pass. Chromium download matched the expected inventory exactly and confirmed exception source lines. API test checked all exception SKUs. |
| T09 | FR-08 | Restart app; finalized run appears in history and produces identical export. | Pass. A fresh API instance reopened the SQLite database and returned identical exports. Chromium also reopened the run after page reload. |
| T10 | FR-08 | Attempt to change finalized mapping or decisions; request is rejected. | Pass. API returned HTTP 409 for finalized workflow mutations. |
| T11 | FR-01 | Oversized, malformed CSV and unsupported encoding produce clear errors, no partial write. | Pass. API rejected invalid inputs without changing the run. Chromium recovered from a malformed upload. |
| T12 | FR-02/06 | Replace a file or mapping during review; stale approvals are cleared; stale revision rejected. | Pass. API verified invalidation and stale revision rejection after mapping and input changes. |
| T13 | FR-07 | Formula-like text is neutralized in exported CSV; numeric data is correct. | Pass. API export tests checked formula-like headers, text and SKUs, and preserved numeric fields. |
| T14 | FR-09 | Sample mode completes upload, map, compare, approve/export and history without external services. | Pass. Chromium completed the sample workflow against local FastAPI and SQLite. |
| T15 | NFR | Keyboard navigation, meaningful labels, narrow viewport and error states work. | Pass. Chromium at 390 CSS pixels checked labels, keyboard focus and approval, dialog dismissal, error recovery, and table scrolling without page overflow. |
| T16 | NFR | Time a representative 5,000-row comparison and record throughput and memory where available. | Pass. Five trials with two 5,000-row CSVs. Median 0.162 s and peak process RSS 74.7 MiB. |

## Test approach

1. Python unit tests for normalization, decimals, duplicate groups, approval/export rules and exception rows.
2. API integration tests with a temporary SQLite database and sample/malformed uploads.
3. Browser checks of the end-to-end flow, responsive layout and accessible controls.
4. Record real terminal output, exported files and screen evidence once implemented. Flag any failure rather than claiming all requirements passed.

## Stage 2 engine results

`cd Code && .venv/bin/python -m unittest discover -s tests -v` passed all 12 tests.
The fixture produced two changed items and one item in each remaining
classification. The tests also checked source row references, UTF-8 and malformed
input handling, size and row boundaries, mapping validation, duplicate blocking,
exact SKU matching, and numeric validation.

## Stage 3 API integration results

The full test command above passed all 21 tests: 12 engine tests and 9 FastAPI
integration tests against temporary SQLite databases. The integration suite
verified uploads, mapping validation, comparison and filtering, approvals,
both exports, history after reopening the database, and cascading deletion.
It also checked upload limits and malformed input, revision conflicts under
concurrent review, rollback on invalid decisions, finalized run immutability,
formula-like text handling, and exact decimal and integer exports.


## Stage 4 browser smoke check

On the local Vite app with a temporary SQLite database, Safari loaded the
fictional sample, showed both mapping previews, compared the files, and
approved only SKU 00124. The duplicate approval was disabled. Finalization
showed both export links, and the finalized run appeared in history and
reopened from Recent runs. Browser zoom exercised the compact navigation.
The Vite production build and all 21 backend tests passed.

## Stage 5 results

All 21 Python tests and both Chromium end-to-end tests passed. The Vite
production build passed. The browser cases covered the sample workflow at the
default desktop viewport and manual uploads at 390 CSS pixels. Approval
controls now retain keyboard focus while a decision saves.

The benchmark ran on arm64 macOS with Python 3.15.3. It timed only the local
FastAPI comparison request, including SQLite reads and writes, after each
upload and mapping. Each file had 5,000 fictional rows. Each trial produced
2,500 changed and 2,500 unchanged SKUs. The two files totalled 332,328 bytes.
The five trials took 0.158, 0.172, 0.160, 0.162 and 0.168 seconds, with a
median throughput of 30,876 matched SKUs per second. Peak process RSS was
60.3 MiB before the trials and 74.7 MiB after them. RSS includes the API test
process, uploads and SQLite activity across all trials. These timings
describe the local test environment.

The planned hosted demo will use fictional data and retain SQLite. Hosting
and provision of persistent storage are outside this validation stage.
