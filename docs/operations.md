# Release and recovery checklist

Confirm the target environment and obtain release approval before changing cloud resources. Verify the serving revision independently of health probes.

## Before publishing

1. Review source changes, tests, migrations and [evaluation methodology](evaluation.md). Verify the two environment examples contain placeholders only. Inspect prior published images privately for accidental configuration inclusion and rotate any exposed credentials. Historical exposure is unknown.
2. Run [isolated checks](testing.md) and review CI on the intended commit. Include untracked source, migrations, fixtures and lockfiles when a commit is authorized. Configure required reviews on GitHub environments `release` and `production`. The repository alone cannot enforce those settings.
3. Use a separate staging database with PostgreSQL, pgvector and TLS, a separate Redis and sandbox provider credentials. Confirm backups, restoration and migration rehearsal on authorized data. Review non-null legacy columns, duplicate source plans, negative inventory and incompatible payment states. Stop on conflicts. Preserve genuine values.
4. Set `APP_ENV=production`, remove `TREKKARO_OFFLINE_TEST` and set `APP_ORIGIN` to match `FRONTEND_URL`. Use exact HTTPS origins without trailing slashes, including `NEXT_PUBLIC_API_URL`. Configure the registered Google callback, sender domain, OAuth state and payment webhook secrets. Restrict inbound hosts, configure TLS and verify ingress overwrites the trusted client header. Rate-limit at ingress too. Do not log full URLs, bodies or authorization headers. Disable verbose exceptions at the ingress and restrict access to application logs. Verify proxy redirects, secure cookies, invalid signatures and replay handling.
5. Configure Razorpay test events for payment.captured, payment.failed, order.paid, refund.created, refund.processed and refund.failed at `/api/v1/webhooks/razorpay`. Use a distinct signing secret. Verify duplicate, delayed, out-of-order and missing events before accepting money. Verify INR amounts, signed event timestamps, capture settings and refund receipts against the test dashboard. Assign an operator to review uncertain orders and refunds before enabling checkout.
6. Test model access and budget separately. The index starts pending after migration. Only after explicit authorization, run a bounded `python -m app.ml.rag.seed --allow-provider --limit 1` from backend against the intended database. Inspect admin status and use `--retry` for failures. No scheduler is installed. Confirm model IDs and price before any calls.
7. Verify customer support channels, business identity, booking terms, privacy notice and cancellation information with the owner. Test sign-in, email delivery, payment recovery, notifications and rollback on the intended domains.
8. Check every branch integration before pushing. The manual release workflow governs this repository only. Hosting integrations may also watch branches or images.

## Approved release

- The manual `publish` action checks main through reusable CI, builds the backend runtime target and publishes a Git SHA tag. Record the returned digest. Only the digest is immutable. Do not deploy the loopback frontend CI bundle.
- Capture previous backend digest, frontend build, database revision and configuration. Run `alembic upgrade head` once as an approved migration job in the target backend environment after rehearsal. Do not run it at each replica startup.
- Verify the Railway service uses the intended digest. The separate manual redeploy job asks for the full SHA and requires `RAILWAY_TOKEN`, a pinned `RAILWAY_CLI_VERSION` and an HTTPS `RAILWAY_READY_URL` ending in /ready. It redeploys the service's configured revision. It cannot bind or prove that revision itself. Verify service metadata and deployment completion independently. A healthy old replica can also answer a probe.
- Rebuild Next.js with its intended API URL. Verify the hosting provider's branch, environment, rollback settings and any automatic deployment triggers before any push. No frontend release was triggered here.
- Confirm public discovery, account access, protected admin routes and payment recovery in staging. Obtain approval separately for production. Monitor error categories, latency, rate-limit warnings, pending checkouts, refund states and stale embedding jobs.

## Health and rollback

`/health` checks process liveness. `/ready` checks database connectivity with SELECT 1 and returns 503 on failure. A Redis outage reports degraded cache and leaves database-backed browsing available. Google handoff and the chat budget guard need Redis. Optional providers are never called by probes. Verify the migration head separately. Request logs include an internal request ID, route template, method, status category and elapsed milliseconds. The response exposes X-Request-ID. No full query or submitted fields are needed to trace a request.

If a rollout fails, stop new checkouts if necessary, retain webhook deliveries and payment records, and restore the previous compatible image and frontend build. Check readiness and verify pending payments against provider receipts. Never replay a refund based only on a timeout. An unknown order or multiple captures require operator investigation. Do not blindly downgrade a populated schema. Prefer a compatible forward correction. Restore a backup only after explicit approval and reconciliation of events since the snapshot.
