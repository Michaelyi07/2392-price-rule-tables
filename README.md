# Sales Price Rule Tables: Data Model, Migration, and Version Read-Only Service

Versioned sales price rule tables (6 tables) with a one-published-per-site
partial unique index, database-trigger immutability for published/archived
rule sets and their line items, Alembic migrations (with downgrade), and the
read-only services `get_active_rule_set(site_id, at_date)` and
`get_rule_set(version_id)`.

All data in this repository is fictional; no real personal or enterprise
information; no client name appears anywhere.

## Repository layout

| Path | Content |
|---|---|
| app/models.py | SQLAlchemy 2 ORM models for the six tables |
| app/service.py | Read-only services get_active_rule_set / get_rule_set |
| app/db.py | Declarative base (stable constraint naming) + session factory |
| alembic.ini | Alembic configuration (URL comes from DATABASE_URL) |
| migrations/env.py | Alembic environment (DATABASE_URL env-only) |
| migrations/versions/0001_create_sales_price_tables.py | Schema migration incl. indexes, triggers, downgrade |
| seed/seed_demo.py | Fictional sample rule set seed data (3 versions, re-runnable) |
| tests/conftest.py | Real-PostgreSQL fixtures: alembic upgrade head per session, truncate per test |
| tests/factories.py | Fictional row builders |
| tests/test_ac1_second_published_rejected.py | AC1 test cases |
| tests/test_ac2_published_immutable.py | AC2 test cases |
| tests/test_ac3_get_active_rule_set.py | AC3 test cases |
| tests/test_get_rule_set.py | get_rule_set tests |
| VERIFICATION.md | Real commands and raw outputs recorded on the verification environment |
| evidence/pytest_output.txt, evidence/alembic_roundtrip.txt | Raw verification output |

## Requirements

- Python 3.11+
- PostgreSQL 16
- Dependencies: see requirements.txt (SQLAlchemy>=2.0,<2.1, alembic>=1.13,
  psycopg[binary]>=3.1, pytest>=8). Verified with SQLAlchemy 2.0.59,
  Alembic 1.20.1, psycopg 3.3.10, pytest 9.2.0 on Python 3.13.14.

Configuration is read from environment variables only; no credentials live in
the code. The single required variable is DATABASE_URL, e.g.
`postgresql+psycopg://postgres@127.0.0.1:5433/sales_price_demo`.

## Run

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Linux/macOS: .venv/bin/python
set DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/sales_price_demo
alembic -c alembic.ini upgrade head
python -m seed.seed_demo
```

The seed script is INSERT-only and re-runnable (published/archived rows are
immutable, so it never rewrites them; a second run is a no-op plus a demo of
both services).

## Test

```bash
set DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/sales_price_2392_test
set TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/sales_price_2392_test
python -m pytest tests/ -v
```

Tests run against a real PostgreSQL 16 database migrated by
`alembic upgrade head` (schema is never created with create_all); each test
starts from truncated tables.

## Acceptance criteria mapping

1. **A second published rule set for the same site is rejected by the
   database** — partial unique index
   `uq_sales_price_rule_sets_one_published_per_site` on
   `(site_id) WHERE status = 'published'`, created by the migration.
   Tests: tests/test_ac1_second_published_rejected.py (asserts the
   IntegrityError carries that constraint name, proving the database — not an
   application check — did the rejection; also verifies other sites and draft
   rows are not blocked).
2. **UPDATE on a published rule set is intercepted and raises a clear error**
   — BEFORE UPDATE OR DELETE row triggers on all six tables raise
   `... is immutable: UPDATE prohibited` / `... DELETE prohibited` when the
   parent rule set status is published or archived. Tests:
   tests/test_ac2_published_immutable.py (UPDATE and DELETE on published and
   archived sets, UPDATE/DELETE on every detail table of a published set,
   data-unchanged assertions, plus draft-rows-stay-writable three-state
   checks so the lock does not over-block).
3. **get_active_rule_set returns the version effective on the specified date
   based on effective_from** — app/service.py get_active_rule_set.
   Tests: tests/test_ac3_get_active_rule_set.py (three seeded versions across
   dates: v1 archived effective 2026-01-01, v2 published effective
   2026-06-01, v3 draft effective 2026-11-01; asserts the right version per
   date, inclusive effective_from boundary, None before the first version,
   draft never active, site isolation, empty site, and that archived history
   cannot be soft-deleted).
4. **alembic upgrade and downgrade round-trip succeeds, alembic check shows
   no drift** — recorded raw output in VERIFICATION.md and
   evidence/alembic_roundtrip.txt: upgrade head → downgrade base → upgrade
   head → alembic check = "No new upgrade operations detected."

## Design notes (scope items ordered by the ticket's table list)

- One `published` rule set per site is enforced by the partial unique index
  (database-level, not application-level).
- version_no increments within a site; uniqueness of (site_id, version_no) is
  enforced by a unique constraint. Assigning the next version_no is a
  write-path concern of the maintenance ticket.
- The status values draft / published / archived are enforced by a CHECK
  constraint (`ck_sales_price_rule_sets_status_allowed_values`) and kept
  verbatim in models and tests.
- Immutability of published/archived sets and their line items is implemented
  with database triggers (chosen over ORM events so no write path can bypass
  it, including raw SQL and other processes). INSERT is not restricted — the
  ticket prohibits UPDATE/DELETE only; a draft version remains fully writable
  (three-state tests lock this in).
- get_active_rule_set uses point-in-time ("as of") semantics: among the
  site's non-draft versions (published + archived), the version with the
  greatest effective_from <= at_date is the one that was in effect on that
  date; drafts never took effect and are never returned; effective_from is
  inclusive. This makes historical quotation audits ("which price version
  applied on 2026-03-15") resolvable, which one-published-per-site +
  published-only filtering could not answer.
- get_rule_set(version_id) returns the rule set row plus its five detail
  lists (items, term_discounts, payment_adjustments, volume_discounts,
  free_rent_rules), each filtered on deleted_at IS NULL. Soft-deleted rule
  sets resolve to None.
- Monetary amounts (list_price_cents, floor_price_cents) are integer cents
  (BigInt). discount_bps / adjustment_bps are integer basis points
  (300 = 3%; positive adjustment = discount, negative = surcharge) — this
  ticket stores them; applying them is the quotation engine's job.

## Integration points (per ticket conventions)

> **Note for the maintenance ticket:** `published` / `archived` rows reject
> UPDATE and DELETE at the **database level** (triggers), so a status
> transition out of those states cannot be a plain UPDATE. Design the publish
> flow around INSERT-based state creation or an explicit owner-level
> transition procedure.

Both read-only services take an SQLAlchemy `Session` as their first argument
(function names match the ticket verbatim: `get_active_rule_set(session,
site_id, at_date)` and `get_rule_set(session, version_id)`); bind a session
from `app.db.make_session_factory(DATABASE_URL)`.

| Dependency | Ticket | Integration point |
|---|---|---|
| Maintenance / publish interfaces | separate ticket | Write path must insert draft rows, then manage status transitions; note that published/archived rows reject UPDATE/DELETE at the database level (triggers trg_sales_price_rule_sets_lock_published, trg_<detail>_lock_published), so publishing flows should design around INSERT-based state creation or explicit owner-level transition procedures. |
| Quotation computation engine | separate ticket | Consume get_active_rule_set(site_id, at_date) + get_rule_set(version_id) (app/service.py) or read the six tables directly; discount application logic (bps math, free rent caps) belongs there, not here. |

## Field description

Common convention columns on all six tables:
- id — UUID, primary key
- org_id — UUID, owning organisation (tenant), not null, indexed
- site_id — UUID, site within the organisation, not null, indexed
- created_at — timestamptz, server default now()
- created_by — UUID, nullable (user domain is a separate ticket)
- updated_at — timestamptz, server default now(), client-side onupdate
- deleted_at — timestamptz, NULL = active row (soft delete), indexed

### sales_price_rule_sets

| Column | Type | Notes |
|---|---|---|
| version_no | integer, NOT NULL | increments within a site; unique per (site_id, version_no) |
| status | varchar(16), NOT NULL | draft / published / archived (CHECK constraint) |
| effective_from | date, NOT NULL | date from which the version takes effect (inclusive) |
| deposit_months | integer, NULL | deposit in months (e.g. 2) |
| published_by | UUID, NULL | user who published (fictional/test domain) |
| published_at | timestamptz, NULL | publication timestamp |
| remark | text, NULL | free remark |

Indexes: uq_sales_price_rule_sets_one_published_per_site (partial unique,
site_id WHERE status='published'); uq_sales_price_rule_sets_site_version
(site_id, version_no); ix_sales_price_rule_sets_status_effective.

### sales_price_rule_items

| Column | Type | Notes |
|---|---|---|
| rule_set_id | UUID FK -> sales_price_rule_sets.id, NOT NULL, indexed | owning version |
| product_type | varchar(32), NOT NULL | fixed_desk / flex_desk / private_office / suite (CHECK) |
| pricing_unit | varchar(32), NOT NULL | per_seat_month / per_unit_month (CHECK) |
| list_price_cents | bigint, NOT NULL | standard monthly unit price, integer cents |
| floor_price_cents | bigint, NOT NULL | negotiated floor, integer cents |
| min_term_months | integer, NOT NULL | minimum contract term |
| max_term_months | integer, NULL | maximum term; NULL = no upper bound |

### sales_price_term_discounts

| Column | Type | Notes |
|---|---|---|
| rule_set_id | UUID FK, NOT NULL, indexed | owning version |
| min_term_months | integer, NOT NULL | e.g. 12 / 24 / 36 |
| discount_bps | integer, NOT NULL | basis points, 300 = 3% |

### sales_price_payment_adjustments

| Column | Type | Notes |
|---|---|---|
| rule_set_id | UUID FK, NOT NULL, indexed | owning version |
| payment_cycle | varchar(16), NOT NULL | monthly / quarterly / semiannual / annual (CHECK) |
| adjustment_bps | integer, NOT NULL | positive = discount, negative = surcharge |

### sales_price_volume_discounts

| Column | Type | Notes |
|---|---|---|
| rule_set_id | UUID FK, NOT NULL, indexed | owning version |
| min_seats | integer, NOT NULL | seat-count threshold |
| discount_bps | integer, NOT NULL | basis points |

### sales_price_free_rent_rules

| Column | Type | Notes |
|---|---|---|
| rule_set_id | UUID FK, NOT NULL, indexed | owning version |
| per_term_months | integer, NOT NULL | grant per this many full term months |
| free_days | integer, NOT NULL | rent-free days per grant |
| max_free_days | integer, NULL | cap; NULL = no cap |

## Data & confidentiality

Only fictional test data (seed/seed_demo.py and tests/factories.py). No real
personal or company information; no client name in any deliverable.
