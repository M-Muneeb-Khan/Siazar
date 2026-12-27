# Siazar | Software Requirements Specification

Version 1.0 | Scope agreed, 27 December 2026

## Problem

A retailer receives a supplier spreadsheet with updated prices and stock levels. Their existing product catalog may have different column names, outdated figures or products the supplier no longer lists. Manually comparing every item takes time and makes it easy to update the wrong product.

Siazar should help an inventory operator compare two CSV files, understand the differences and produce an updated inventory without losing the original records.

## What v1 covers

The user uploads an existing inventory CSV and a supplier CSV. Each needs a SKU, price and stock quantity. Product names and other columns are optional. Headers may be different in the two files.

The tool suggests field mappings, validates both files, matches products by SKU and displays which values have changed. The operator approves selected changes and downloads a new inventory CSV and a separate exceptions report. A local history keeps track of each run and its decisions.

The application is standalone. Not included: direct Shopify or marketplace updates, scheduled supplier feeds, real-time syncing, accounts, multiple organizations, payment or checkout, forecasting, currency conversions, XLSX files or AI-based matching.

## Functional requirements

| ID | Requirement | Expected result |
|---|---|---|
| FR-01 | Import two CSV files | Read headers and rows, show useful errors for invalid or oversized files. |
| FR-02 | Map columns | Suggest likely SKU, price and quantity headers. Allow the user to correct them before comparing. |
| FR-03 | Validate | Flag missing SKUs, invalid or negative values and duplicates. Explain each problem. |
| FR-04 | Compare | Match exact trimmed SKU strings and show old and suggested prices and quantities. |
| FR-05 | Classify | Identify changed, unchanged, inventory-only, supplier-only, invalid and duplicate records. |
| FR-06 | Review | Let the user select valid changes individually or in bulk. Nothing is approved by default. |
| FR-07 | Export | Preserve original inventory rows, order and unrelated columns; apply only selected changes. Provide an exceptions report. |
| FR-08 | History | Save run metadata, snapshot rows and review decisions in SQLite. Reopen a finished run. |
| FR-09 | Sample mode | Provide fictional retail data demonstrating the full workflow and edge cases. |

## Business rules

- SKUs are strings. Preserve leading zeros and case, and trim outer spaces. Do not guess matches.
- Price is nonnegative and uses decimal arithmetic. Quantity is a nonnegative integer. Use one currency per run.
- Block updates for SKUs duplicated in either file. Rows with invalid values must never overwrite good inventory data.
- Report new supplier products, inventory products absent from the supplier file, and ambiguous matches. Never add, delete or zero out products automatically.
- The original uploads are not changed. Exports use a separate download. Preserve unrelated cell contents, except neutralize formula-like text for spreadsheet safety.
- Treat uploaded text as data, never code. Keep the public demo on fictional datasets.

## Nonfunctional requirements

- Responsive React interface with a clear before/after view, accessible controls and legible status labels.
- Python/FastAPI backend and a local SQLite database. No paid API or database subscription required.
- Proposed limit: 5 MB and 5,000 data rows per file. Validate the limit and measure normal run performance during testing.
- Show clear messages when a file cannot be parsed, mapped or compared. No silent failures.
- Store only the content required to review and export a run. Use synthetic data in any public demonstration and keep exports out of Git.

## Definition of done

Every FR has a test or documented manual check. The user can complete the workflow on desktop and a narrow screen. The exported inventory matches the expected fixture, and saved runs reopen correctly. The README explains how to run the project, its limits and the actual test results. A short demo shows the application working.

## Scope decision record

27 December 2026: price and quantity updates only, manual approval, report new products without inserting them, save run history in SQLite. These decisions keep v1 focused while retaining a useful business workflow.

The problem was motivated by a public freelance job requesting supplier CSV import, SKU matching, stock and price updates, and failed-import reporting. This is an independent portfolio project, not work completed for that client.
