# Trekkaro

Trekkaro helps trekking groups in India find a departure, compare availability and book together. Organizers can draft an itinerary, keep participant details private and submit a route for admin review. Admins maintain the catalogue, manage capacity, moderate reviews and investigate payments.

[Testing](docs/testing.md) · [Offline evaluation](docs/evaluation.md) · [Release checklist](docs/operations.md)

The homepage features [Roopkund Hiking Path by Shubhamrathod15](https://commons.wikimedia.org/wiki/File:Roopkund_Hiking_Path.jpg). Responsive crops of the photograph are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## How it works

```mermaid
flowchart LR
  B[Browser] --> N[Next.js and React]
  N -->|Public server rendering| A[FastAPI]
  N -->|Cookie-backed server routes| A
  A -->|SQLAlchemy and asyncpg| P[(PostgreSQL and pgvector)]
  A --> R[(Redis)]
  A --> O[Google OAuth and Resend]
  A --> X[Razorpay]
  X -->|Signed events| A
  A --> G[Gemini]
  J[Bounded indexing job] --> G
  J --> P
```

- **Discovery** uses URL filters and SQL pagination. Redis caches trek metadata for up to five minutes. Seats come from PostgreSQL. A cached description cannot authorize a sale.
- **Accounts** support email verification, sign-in, recovery and Google OAuth. Next.js holds tokens in HTTP-only cookies. Refresh consumes a single stored token atomically. Google sign-in uses a one-time exchange bound to the initiating browser. The backend checks role and ownership.
- **Bookings** begin with a checkout key. A browser success event triggers server verification. The booking row is locked and a conditional SQL update claims seats. Concurrent losers, verified late captures and captured INR amount mismatches enter full-refund recovery. Unknown payment outcomes require reconciliation. Refund submission and completion are separate states. Customers must review changed prices, dates or cancellation quotes. Once a batch has booking history, date changes require a separate departure. Direct admin batches cost at least ₹1. A user proposal can be free with explicit admin approval.
- **Cancellations** use a 06:00 Asia/Kolkata departure. Before departure, the existing refund is 90% at least 12 hours ahead and 80% closer to departure. Free bookings release seats without a payment provider.
- **Recommendations** rank unseen, bookable treks using available metadata, including region, difficulty and duration. Ratings override previous intent. A controlled synthetic evaluation gave warm NDCG@5 of 0.5655 versus 0.3250 for the original cosine ranker. Cold-start rankings tied.
- **Questions** use the selected trek and an optional named comparison. Structured facts come from SQL. Open-ended description requests can use pgvector and a model-selected catalogue excerpt. Retrieval and answer selection are evaluated separately. Synthetic Recall@3 was 12/12, with two wrong top results. These fixtures cannot establish live model quality.

## Run locally

For a first look without real credentials, use [offline checks](docs/testing.md). From the repository root, `python backend/run_tests.py` starts disposable PostgreSQL with pgvector and Redis through Docker Compose. It verifies fresh migrations, runs targeted lint checks, pytest and coverage, then removes that run's containers. It does not require an application database. To reproduce ranking metrics from backend use `python -m evaluation.recommend`.

For interactive development use Python 3.11, Node 22, PostgreSQL with TLS and the vector extension, and Redis 7. Use a dedicated development database. The Compose application stack provides Redis and NGINX but expects an external application database. The isolated test stack is separate.

1. In backend create a virtual environment, activate it and run `python -m pip install -r requirements-test.txt`. Use `requirements.txt` for runtime only. Create a private local environment based on `backend/.env.example`. Set DATABASE_URL, SECRET_KEY, FRONTEND_URL and REDIS_URL. The session factory enforces TLS. Supply the required provider fields using development-only values. Configure Resend, Google, Razorpay and Gemini only for authorized integration work.
2. Verify the database target before running `alembic upgrade head` from backend. Existing databases require the [migration preflight](docs/testing.md). Start the API with `python -m uvicorn app.main:app --no-access-log` on port 8000. Check /health and /ready.
3. In frontend create a private .env.local using .env.example. Set `APP_ORIGIN` to the frontend origin and `NEXT_PUBLIC_API_URL` to the API origin. Run `npm ci` and `npm run dev`. Open http://localhost:3000. A new database has no seeded departures. The [browser fixtures](frontend/tests/mock-api.mjs) are for offline demonstrations.
4. Review [operations](docs/operations.md) before enabling external integrations. Commands for the real API can send email, move money or consume credits. Never use a real account or payment key in the test suite.

## Staging and release

Use separate Razorpay test credentials and a webhook signing secret. Configure signed events at `/api/v1/webhooks/razorpay` on the staging API. Verify order amounts, capture, recovery and refund settlement in test mode. Configure `GOOGLE_API_KEY` and `GEMINI_MODEL` only in the backend. The [operations checklist](docs/operations.md) covers bounded indexing, model budgets, OAuth, sender verification and rollback.

CI runs on pushes and pull requests. Backend publication and redeployment use separate manual operations after checks. Rehearse migrations against a restored copy with permission. Record the image digest, build the frontend with the intended HTTPS origins, and confirm both deployed revisions. The application Compose file is for local use behind appropriate network controls.

## Boundaries

Local verification covers Docker and Chromium with synthetic data. Deployment, delivery, provider contracts and populated migration upgrades need separate verification. Some secondary lists still need pagination at scale. Index recovery is operator-run. Unknown capture times can require investigation. The question parser supports a limited vocabulary. Priorities include wider device testing, human-reviewed retrieval labels, controlled budget preference collection and provider sandbox rehearsals.
