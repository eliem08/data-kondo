<!-- sell-kit:start -->
# Data Kondo

[![CI](https://github.com/eliem08/data-kondo/actions/workflows/ci.yml/badge.svg)](https://github.com/eliem08/data-kondo/actions/workflows/ci.yml)

> **Clean messy company data so AI agents can actually use it.**

**Who it's for:** Ops and data teams preparing spreadsheets and exports for AI projects.

**The problem:** Agents choke on inconsistent spreadsheets and exports: mixed dates, duplicate rows, junk columns and broken encodings.

**What you get:** Profile any CSV, TSV, JSON or Excel file, get an agent-readiness score, and run a deterministic cleaner that logs every change it makes.

## Quickstart

Customers receive a release archive with the wheel and the examples. Python 3.10+ and no other dependencies.

```bash
pip install data_kondo-0.1.0-py3-none-any.whl
data-kondo profile examples/customers.csv
data-kondo clean examples/customers.csv clean.csv --key e_mail
```

## Web app and API

Every command is also a JSON API endpoint and a browser form, served by the built-in web app.

```bash
data-kondo-web --port 8000          # then open http://127.0.0.1:8000
data-kondo-web keys create --label "first customer"   # prints an API key (stored hashed)
docker build -t data-kondo . && docker run -p 8000:8000 -e API_KEYS=sk_... -v data-kondo-data:/data data-kondo
```

Every API call needs `Authorization: Bearer <key>` once any key exists; a server on a public address refuses to start without one. Calls are rate-limited per key (60/min, `--rate`) and metered: `data-kondo-web usage` prints calls per key for billing.

Endpoints: `POST /api/profile`, `POST /api/clean`, plus `GET /healthz` and `GET /api/spec` (machine-readable field list).
Files are sent as `{"name": ..., "content": ...}`, folders as `{"files": [...]}` or a base64 zip.

## Deploy and sell

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/eliem08/data-kondo)

`render.yaml` (one click, above) and `fly.toml` (`fly launch --copy-config`) both run the Dockerfile with a persistent `/data` volume and a `/healthz` check.
To sell self-serve, set four variables and point a Stripe webhook at `https://<your-host>/billing/webhook` (events `checkout.session.completed` and `customer.subscription.deleted`):

| Variable | Example |
|---|---|
| `STRIPE_SECRET_KEY` | `sk_live_...` |
| `STRIPE_WEBHOOK_SECRET` | `whsec_...` |
| `STRIPE_PRICES` | `team=price_123,business=price_456` |
| `PUBLIC_URL` | `https://data-kondo.example.com` |
| `PLAN_QUOTAS` (optional) | `team=10000,business=250000` successful calls per key per month |

Buyers pick a plan on `/pricing`, pay on Stripe Checkout and see their API key once on the success page. Cancelling the subscription revokes the key. A selling server always requires a key.

## Pricing

Monthly plans start with a 14-day free trial. Prices in USD, billed monthly unless noted.

| Plan | Price | Includes |
|---|---|---|
| **Starter** | $19 per month | Unlimited profiling; Readiness score; CSV, TSV, JSON and Excel cleaning |
| **Pro** | $79 per month | Everything in Starter; Hosted API and web app; JSON profile export |
| **Team** | $249 per month | 5 seats; Priority support |

To start a trial or buy a plan, [request access](https://github.com/eliem08/data-kondo/issues/new?title=Data%20Kondo%20trial&labels=sales).

Plan note: every plan runs the same software, and every API key unlocks all of it. Monthly call volumes are
enforced when `PLAN_QUOTAS` is set (see Deploy and sell); seat and agent limits are licence terms the code does
not enforce. Support, SLA and done-for-you items are services.

## Licence

Proprietary. Copyright (c) 2026 eliem08. All rights reserved. Use requires a paid plan or an active trial; see [LICENSE](LICENSE).
<!-- sell-kit:end -->

## What it does

- **Profile**: per-column type inference (int, float, date, email, phone, bool,
  text), null rate, distinct count, whitespace and mixed-format issues
- **Agent-readiness score** (0–100) with the issues that cost points
- **Clean**:
  - `snake_case` headers, dedupe header names
  - unify null tokens (`N/A`, `null`, `-`, `none`, `?`) → empty
  - trim / collapse whitespace
  - ISO-8601 dates from 8 common formats
  - lowercase emails, digits-only phones, `true/false` booleans
  - drop fully empty columns, drop exact-duplicate rows (or by `--key`)
- **Reads** CSV (comma, semicolon, tab or pipe, detected automatically), TSV, JSON (a list of objects, or one
  wrapped in `{"data": [...]}`), JSONL and Excel `.xlsx` (first sheet, or `--sheet NAME`; date cells come out as
  ISO dates). No extra libraries are needed.
- **Writes** the cleaned table as CSV, TSV, JSON or JSONL, chosen by the output file name, plus a change log
  ("sparks joy" report)

## Quickstart

```bash
pip install -e .
data-kondo profile customers.csv
data-kondo clean customers.csv customers.clean.csv --key e_mail
data-kondo profile examples/customers.xlsx --sheet Customers
data-kondo clean export.jsonl clean.json            # JSON lines in, a JSON array out
```

## Straight from a link

```bash
data-kondo profile --url "https://docs.google.com/spreadsheets/d/<id>/edit#gid=0"
data-kondo clean --url https://example.com/exports/customers.xlsx clean.json --key e_mail
```

- **What it reads:**
  - A Google Sheets link is read as that tab's CSV export; the sheet must be shared as "Anyone with the link
    can view".
  - A sheet published to the web works the same way.
  - Any other https link to a CSV, TSV, JSON, JSONL or Excel file works too; its format comes from the file
    name or the server's Content-Type.
- **Safety:** links are fetched on the server when you use the hosted API, so only https links to public
  addresses are read, every redirect is checked the same way, and downloads stop at 20 MB.
- **Tested live:** reading a public dataset over https (249 rows, 56 columns). It has not been run against a
  private Google Sheet.

## Roadmap

- Excel / Parquet / database table inputs
- Entity resolution across files (same customer, different spellings)
- Auto-generated data dictionary + `schema.json` agents can read
- Scheduled tidy jobs on Google Drive / SharePoint

## Development

Zero runtime dependencies; Python 3.10+.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m unittest discover -s tests -t .           # unit + CLI smoke tests
ruff check . && ruff format --check .               # lint + format
```

```
data_kondo/core.py       domain logic (pure, importable, fully tested)
data_kondo/__main__.py   CLI (`data-kondo ...` / `python -m data_kondo ...`)
tests/                unit tests + generated CLI smoke tests
examples/             sample inputs used by the docs and smoke tests
```

CI runs lint and tests on Ubuntu and Windows across Python 3.10, 3.12 and 3.13.
Design, data model, trade-offs and production path: **[ARCHITECTURE.md](ARCHITECTURE.md)**.

Part of the [agent-economy](https://github.com/eliem08/agent-economy) portfolio (idea #5).
