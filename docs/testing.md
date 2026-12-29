# Local verification

Use Docker Compose v2, Node 22 and Python 3.11 for the application. The launcher uses only the Python standard library. Create a fresh Python 3.11 virtual environment if an existing installation uses 3.10. Keep private environment files out of test checkouts.

## Backend checks

From the repository root with Docker Desktop running on Windows or local Linux Docker, run `python backend/run_tests.py`. The first build downloads the pinned dependencies and service images. Each run creates a separate internal network with no published ports. It discards the temporary containers at exit. No application environment file is needed.

For fast tests with dependencies installed, run `python -m pytest -m "not integration" -q` from `backend/`. A normal host pytest process blocks network access and fails any database fixture. Install requirements-test.txt for the fast path. Use a fresh process for each run because Python audit hooks last for the life of the interpreter.

## How isolation works

- `tests/bootstrap.py` checks exact database and Redis URLs before resolving the two private service addresses. The runner generates new credentials. Application URLs cannot act as fallbacks.
- `tests/init.sql` installs pgvector before Alembic runs. `tests/provision.py` checks the server marker, database, non-superuser role, empty public schema and extension on the connection handed to Alembic. It verifies the revision and vector column afterward.
- `tests/providers.py` supplies dummy settings and installs provider doubles before importing the app. Mock the expected SDK operation explicitly. Unexpected calls fail even if ordinary provider exceptions would be handled.
- Use `client` and `db` for rollback tests. Savepoints let endpoints call commit while the outer transaction remains open. Use `independent_sessions` for real commits and row locking. Keep data unique and clean up only rows the test owns. Enter the app lifespan explicitly for Redis and limiter tests.

## Migration boundaries

The regular Alembic path keeps TLS required and reads only database configuration. A fresh installation needs pgvector provisioned by an authorized database owner before revision `e161ba8fe8cd`. Both historical empty revisions remain.

Fresh provisioning does not verify an upgrade of a populated legacy database. Before crossing `86ad70b632af` with users or `2c0cd92a8ace` with bookings, plan a reviewed staged backfill for email verification and total amount respectively. Those historical non-null additions have no defaults. Do not assume accounts were verified or infer amounts from today's prices. A revision after head cannot repair an earlier failing upgrade.

## Authentication checks

Run `npm test` in `frontend/` to compile and run mocked HTTP tests using Node. Run `npx next typegen` to generate the route types before checking the application with `npx tsc --noEmit`. Neither check establishes browser behavior.

- The browser starts at `/api/auth/google` on Next.js. Configure the exact registered FastAPI callback URL in `GOOGLE_REDIRECT_URI` and the frontend origin in `FRONTEND_URL`. Use HTTPS in deployment. The handoff requires Redis 6.2 or newer. A missing configuration or Redis failure prevents Google sign-in.
- Only enable `TRUSTED_CLIENT_IP_HEADER` on the Next.js server if the ingress overwrites that header with a single client address and clients cannot bypass ingress. Set the same strong `PROXY_SHARED_SECRET` on both servers over TLS. Neither setting is public. Without both, the backend limits by peer address and users behind a proxy may share a window. Never trust all forwarded sources. For direct NGINX traffic, restrict Uvicorn's `FORWARDED_ALLOW_IPS` to the verified proxy address.
- Account rate limits allow requests through during a Redis outage and emit warnings. Chat fails closed when the Redis budget guard is unavailable. OTP attempt limits persist in PostgreSQL. A password reset increments the session version and invalidates prior access tokens, refresh tokens and reset links. Logout revokes the submitted refresh token and clears browser cookies. Existing access tokens can remain valid until expiry.

## Offline frontend checks

Use Node 22 with the locked dependencies. In a clean frontend checkout set NEXT_PUBLIC_API_URL to http://127.0.0.1:18765 **before building**. Next embeds this public value at build time. Never run these journeys against an existing bundle pointed at a deployed API.

```powershell
Set-Location frontend
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:18765'
$env:APP_ORIGIN = 'http://127.0.0.1:18766'
$env:TREKKARO_OFFLINE_TEST = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd ci
npm.cmd exec -- playwright install chromium
npm.cmd run lint
npx.cmd next typegen
node node_modules/typescript/bin/tsc --noEmit --incremental false
npm.cmd test
npm.cmd run build
npm.cmd run test:e2e
Set-Location ..
python backend/run_tests.py --browser
```

Playwright starts the mock server and the production bundle on loopback ports 18765 and 18766. Browser requests outside the app origin are blocked. Tests inject a fake checkout, use dummy sessions and save captures under frontend/.test-build. For an existing Chromium installation set PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH. A successful run exercises the real Next.js routes against synthetic responses. The separate `--browser` run uses the same frontend build against FastAPI. It creates a new Compose project, migrates a fresh database and inserts synthetic data. Only the guarded test API joins an additional bridge for a loopback listener on port 18765. PostgreSQL and Redis stay on the private network. Never expose that API publicly. The browser verifies customer and administrator journeys with simulated email, gateway and model behavior. Neither run verifies live delivery, settlement or Google OAuth.

Use a separate shell for offline checks. Discard the loopback build and clear `TREKKARO_OFFLINE_TEST` when leaving the test environment. Build again with the intended origins before any release.
