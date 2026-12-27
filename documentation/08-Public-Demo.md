# Public demonstration deployment

The public service uses a separate app entry point, not the private
Supabase-connected API. It accepts only the existing fictional fixtures.
File uploads are disabled both in the interface and before the public API
parses an upload. A random secure, HttpOnly, SameSite=Strict cookie identifies
a visitor's temporary SQLite store. History, mutation and exports are
scoped to that store. No Supabase secrets or database are needed.

Session access expires after one hour; expired stores are deleted on
subsequent requests or shutdown. A single process supports up to 64 active
visitor sessions, five runs per visitor and 120 requests per minute per
session. Request bodies are capped at 32 KiB, cached responses are prevented,
and cross-origin requests are rejected. The free demo is not intended for
real inventory or a service-level guarantee. Restarting the service clears
all demo history. Use the normal private app for actual CSV imports.

## Verify locally

From the repository root:

```sh
cd Code
.venv/bin/python -m unittest discover -s tests -v
cd frontend
VITE_SIAZAR_PUBLIC_DEMO=true npm run build
PLAYWRIGHT_BROWSERS_PATH=0 npx playwright test --config playwright.public.config.js -g 'fictional sample'
```

On December 27, 2026 all 25 Python checks passed, including three public-demo
tests covering cross-session list, read, update/delete/export denial,
upload rejection, expiration, run cap, capacity/rate/body limits and same-origin
checks; the production frontend build and existing real Chromium
sample-to-export-and-reopen workflow also passed. Tests use fictional data
and temporary SQLite only.

## Deploy

Use the included Dockerfile from the repository root, or Render's Blueprint
from `render.yaml` (free Docker web service). Build and serve React and
FastAPI from the same HTTPS origin. The health check is `/health`.
The container runs with one worker as a non-root user and no database
credentials. Do not add SIAZAR_DATABASE_URL, a real dataset or a persistent
database to this public demo.

Verify the hosted HTTPS URL in two independent browser profiles: the
sample import, mapping, comparison, selected approval, download and reopen
must work for each and no run ID or export from one visitor may be accessible
to the other. Real uploads must fail. Check a cold visit after inactivity;
free hosting can sleep. Deployed on Render's Free plan (Singapore) at [siazar.onrender.com](https://siazar.onrender.com).
On December 27, 2026, the hosted HTTPS health endpoint returned 200, the
public-mode frontend assets loaded, and two independent anonymous cookie
sessions passed API isolation checks. The hosted fictional sample mapping,
compare, approval, finalize, exact CSV export, exceptions report, and
reopen passed; arbitrary uploads and blank runs were rejected. The test
run was deleted afterwards. The actual Chromium UI workflow passed locally
against the production build; a cold-start duration has not been measured.
Render warns requests can be delayed 50 seconds or more after inactivity.
No private database credentials were configured.
