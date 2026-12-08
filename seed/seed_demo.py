"""Seed fictional demo rule sets (no real personal or company information).

Creates one fictional organisation/site with three price rule versions and
prints what ``get_active_rule_set`` returns for a few sample dates.

Usage (DATABASE_URL required, env-only configuration):

    set DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/sales_price_demo
    python -m seed.seed_demo

Re-runnable: uses fixed fictional UUIDs; existing rows are detected and the
run becomes a no-op (published/archived rows cannot be updated or deleted,
so the seed never rewrites them — it inserts once).
"""
import os
import sys
import uuid
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import make_session_factory  # noqa: E402
from app.models import (  # noqa: E402
    SalesPriceFreeRentRule,
    SalesPricePaymentAdjustment,
    SalesPriceRuleItem,
    SalesPriceRuleSet,
    SalesPriceTermDiscount,
    SalesPriceVolumeDiscount,
)
from app.service import get_active_rule_set, get_rule_set  # noqa: E402

# deterministic fictional ids (uuid5 -> stable across runs, clearly not real data)
ORG_ID = uuid.uuid5(uuid.NAMESPACE_URL, "demo:org:aurora-workspace-fictional")
SITE_ID = uuid.uuid5(uuid.NAMESPACE_URL, "demo:site:aurora-riverside-fictional")
DEMO_USER = uuid.uuid5(uuid.NAMESPACE_URL, "demo:user:ops-admin-fictional")

V1_ID = uuid.uuid5(uuid.NAMESPACE_URL, "demo:rule_set:v1-2026q1-fictional")
V2_ID = uuid.uuid5(uuid.NAMESPACE_URL, "demo:rule_set:v2-2026h2-fictional")
V3_ID = uuid.uuid5(uuid.NAMESPACE_URL, "demo:rule_set:v3-2027draft-fictional")


def _mk_set(rid, version_no, status, effective_from, published_at=None, remark=None):
    return SalesPriceRuleSet(
        id=rid,
        org_id=ORG_ID,
        site_id=SITE_ID,
        created_by=DEMO_USER,
        version_no=version_no,
        status=status,
        effective_from=effective_from,
        deposit_months=2,
        published_by=DEMO_USER if published_at else None,
        published_at=published_at,
        remark=remark,
    )


def _mk_items(rid):
    base = dict(org_id=ORG_ID, site_id=SITE_ID, created_by=DEMO_USER, rule_set_id=rid)
    return [
        SalesPriceRuleItem(**base, product_type="fixed_desk", pricing_unit="per_seat_month",
                           list_price_cents=120000, floor_price_cents=100000,
                           min_term_months=6, max_term_months=36),
        SalesPriceRuleItem(**base, product_type="flex_desk", pricing_unit="per_seat_month",
                           list_price_cents=90000, floor_price_cents=75000,
                           min_term_months=1, max_term_months=12),
        SalesPriceRuleItem(**base, product_type="private_office", pricing_unit="per_unit_month",
                           list_price_cents=480000, floor_price_cents=420000,
                           min_term_months=6, max_term_months=None),
        SalesPriceRuleItem(**base, product_type="suite", pricing_unit="per_unit_month",
                           list_price_cents=900000, floor_price_cents=800000,
                           min_term_months=12, max_term_months=None),
    ]


def _mk_details(rid):
    base = dict(org_id=ORG_ID, site_id=SITE_ID, created_by=DEMO_USER, rule_set_id=rid)
    return [
        SalesPriceTermDiscount(**base, min_term_months=12, discount_bps=300),
        SalesPriceTermDiscount(**base, min_term_months=24, discount_bps=500),
        SalesPriceTermDiscount(**base, min_term_months=36, discount_bps=800),
        SalesPricePaymentAdjustment(**base, payment_cycle="monthly", adjustment_bps=0),
        SalesPricePaymentAdjustment(**base, payment_cycle="quarterly", adjustment_bps=100),
        SalesPricePaymentAdjustment(**base, payment_cycle="semiannual", adjustment_bps=200),
        SalesPricePaymentAdjustment(**base, payment_cycle="annual", adjustment_bps=300),
        SalesPriceVolumeDiscount(**base, min_seats=10, discount_bps=200),
        SalesPriceVolumeDiscount(**base, min_seats=30, discount_bps=400),
        SalesPriceFreeRentRule(**base, per_term_months=12, free_days=7, max_free_days=30),
    ]


def main() -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        sys.exit("DATABASE_URL environment variable is required")
    factory = make_session_factory(database_url)

    with factory() as session:
        existing = session.get(SalesPriceRuleSet, V2_ID)
        if existing is not None:
            print("demo rule sets already seeded; nothing to do")
        else:
            # INSERT-only: published/archived rows are immutable, so seeding
            # writes final states directly (INSERT is not restricted by scope).
            session.add_all([
                _mk_set(V1_ID, 1, "archived", date(2026, 1, 1),
                        datetime(2025, 12, 20, 9, 0, tzinfo=timezone.utc),
                        "Fictional 2026 H1 price book (superseded)"),
                _mk_set(V2_ID, 2, "published", date(2026, 6, 1),
                        datetime(2026, 5, 20, 9, 0, tzinfo=timezone.utc),
                        "Fictional 2026 H2 price book (current)"),
                _mk_set(V3_ID, 3, "draft", date(2027, 1, 1),
                        None, "Fictional 2027 draft price book (not yet published)"),
            ])
            # flush parents first: no ORM relationships are declared, so the
            # unit of work would otherwise order inserts by table name and hit
            # the FK from detail tables to sales_price_rule_sets
            session.flush()
            for rid in (V1_ID, V2_ID, V3_ID):
                session.add_all(_mk_items(rid))
                session.add_all(_mk_details(rid))
            session.commit()
            print("seeded 3 fictional rule sets (v1 archived / v2 published / v3 draft)")

        print()
        for at in (date(2025, 12, 31), date(2026, 3, 15), date(2026, 8, 1), date(2027, 3, 1)):
            active = get_active_rule_set(session, SITE_ID, at)
            if active is None:
                print(f"get_active_rule_set(at={at}) -> None")
            else:
                print(f"get_active_rule_set(at={at}) -> v{active.version_no} ({active.status}, "
                      f"effective_from={active.effective_from})")

        snapshot = get_rule_set(session, V2_ID)
        print()
        print(f"get_rule_set(v2) -> items={len(snapshot['items'])}, "
              f"term_discounts={len(snapshot['term_discounts'])}, "
              f"payment_adjustments={len(snapshot['payment_adjustments'])}, "
              f"volume_discounts={len(snapshot['volume_discounts'])}, "
              f"free_rent_rules={len(snapshot['free_rent_rules'])}")


if __name__ == "__main__":
    main()
