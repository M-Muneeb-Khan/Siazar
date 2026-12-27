# PostgreSQL storage for the fictional-data demo

SQLite remains the local default. Set a PostgreSQL connection URI on the
FastAPI server to switch storage. The same API, CSV fixtures, reconciliation
engine, and React client work with either adapter.

## Prepare a Supabase project

1. Use a separate Supabase project for Siazar's fictional demo data. In its
   dashboard, open **Connect** and copy the database URI. Choose the direct
   connection if your host supports IPv6 or the shared **Session pooler** on
   port 5432 for IPv4. Use either of these modes for the adapter and migrations.
   See [Supabase's PostgreSQL connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres).
2. Download the database CA certificate if needed for your connection. Set
   `sslmode=verify-full` and `sslrootcert` in the URI to verify the server
   hostname and certificate. URL-encode the password and query values as
   needed. See [Supabase's SSL configuration guide](https://supabase.com/docs/guides/database/connecting-to-postgres#connecting-with-ssl).
3. Copy `Code/.env.example` to `Code/.env` and fill in
   `SIAZAR_DATABASE_URL`. This is a backend PostgreSQL credential. Keep it
   in the ignored local file or the backend host's secret settings. If using
   separate credentials for schema changes, set `SIAZAR_MIGRATION_DATABASE_URL`
   to the owner's URI for the migration command only.

## Install and apply the schema

From the project root:

```sh
cd Code
.venv/bin/python -m pip install -r requirements.txt
set -a
source .env
set +a
.venv/bin/python -m backend.postgres_storage
.venv/bin/python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

The migration creates the private `siazar` schema and its six tables in a
transaction. The initial migration can be rerun. Runtime startup checks
schema access without running DDL. Keep `siazar` out of Supabase's Data API
exposed schemas. For hosted runtime credentials, use a dedicated PostgreSQL
login with schema usage and CRUD grants limited to these tables. The schema
owner can grant those privileges after creating the login and setting its
password securely:

```sql
GRANT USAGE ON SCHEMA siazar TO siazar_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA siazar TO siazar_app;
```

Use the corresponding role in the backend URI. See
[Supabase's access control guide](https://supabase.com/docs/guides/database/postgres/roles)
for database roles.

## Verify and roll back

- Try **Try sample data**, approve SKU `00124`, compare the inventory export
  with the expected fixture, and reopen the finalized run after restarting the API.
- Run the API suite against a disposable PostgreSQL database by setting
  `SIAZAR_TEST_POSTGRES_URL` in the environment, then running
  `.venv/bin/python -m unittest discover -s tests -v` from `Code/`.
  The same command also runs the independent SQLite suite. With the test URL
  still set, run `npm --prefix frontend run test:e2e` from `Code/` to exercise
  both browser flows on PostgreSQL. Each PostgreSQL API case and browser-suite
  server uses a fresh, uniquely named test schema and removes it afterward.
  The test login needs permission to create schemas.
- The migration creates a fresh schema for fictional data. Recreate sample
  runs through the API. No row copy from the SQLite file is part of the cutover.
- To switch back, unset `SIAZAR_DATABASE_URL` and restart FastAPI. The existing
  SQLite file is selected again. Data written to PostgreSQL remains there.
- Public deployment and visitor isolation are separate from this storage
  change. Keep the demo backend local until those requirements are reviewed.

## Local verification

The full Python suite passed 32 checks, including 10 API cases on SQLite
and the same 10 on disposable PostgreSQL 17.12. The desktop and narrow
Chromium workflows passed on both adapters. The environment-selected
PostgreSQL adapter loaded the fixture after the initial migration was
applied twice. These checks used fictional data.

## Stage 7 Supabase verification

On 27 December 2026, the dedicated Siazar project connected through the
Supabase shared pooler to PostgreSQL 17.12. The configured trust settings
and the system CA bundle failed certificate verification. Supabase's
published CA certificate passed with `sslmode=verify-full`. The migration
applied successfully and the runtime role could read the six application tables.

A local FastAPI process created a bundled sample run against Supabase.
The two files contained six inventory rows and seven supplier rows.
Comparison produced two changed SKUs and one item in each remaining
classification. Only SKU `00124` was approved. The inventory export matched
the fixture byte for byte after setting that SKU's price to 21.49 and stock
to 8. The exceptions report covered the four expected SKUs and included
supplier lines 6 and 7 for the duplicate.

A fresh FastAPI process reopened the finalized run from history. A database
read confirmed its finalized status and revision, and both exports were
byte-identical before and after restart. The finalized fictional run was
left in history. The local SQLite test suite also passed all 22 checks.

For this verification the CA was saved under the ignored
`Code/.venv/supabase-ca.crt` path. To reuse it, set `sslmode=verify-full`
and point `sslrootcert` in the backend URI to that certificate's absolute
path. Supabase publishes the CA for the shared pooler.
[Official Supabase CA and connection guidance](https://supabase.com/docs/guides/integrations/build-a-supabase-oauth-integration/database-token-access-for-trusted-partners#step-4-connect)
