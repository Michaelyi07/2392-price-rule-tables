"""Fictional row builders shared by the acceptance tests (no real data)."""
import uuid
from datetime import date, datetime, timezone

from app.models import (
    SalesPriceFreeRentRule,
    SalesPricePaymentAdjustment,
    SalesPriceRuleItem,
    SalesPriceRuleSet,
    SalesPriceTermDiscount,
    SalesPriceVolumeDiscount,
)

ORG_ID = uuid.uuid5(uuid.NAMESPACE_URL, "test:org:fictional")
OTHER_ORG_ID = uuid.uuid5(uuid.NAMESPACE_URL, "test:org:other-fictional")


def site(name: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"test:site:{name}")


def rule_set(site_id, version_no, status, effective_from, published_at=None, **kw):
    return SalesPriceRuleSet(
        org_id=kw.pop("org_id", ORG_ID),
        site_id=site_id,
        version_no=version_no,
        status=status,
        effective_from=effective_from,
        deposit_months=kw.pop("deposit_months", 2),
        published_by=kw.pop("published_by", None) or (
            uuid.uuid5(uuid.NAMESPACE_URL, "test:user:ops-fictional")
            if published_at
            else None
        ),
        published_at=published_at,
        remark=kw.pop("remark", None),
        **kw,
    )


def item(rule_set_id, product_type="fixed_desk", pricing_unit="per_seat_month", **kw):
    return SalesPriceRuleItem(
        org_id=kw.pop("org_id", ORG_ID),
        site_id=kw.pop("site_id", None) or uuid.uuid5(uuid.NAMESPACE_URL, "test:site:shared"),
        rule_set_id=rule_set_id,
        product_type=product_type,
        pricing_unit=pricing_unit,
        list_price_cents=kw.pop("list_price_cents", 120000),
        floor_price_cents=kw.pop("floor_price_cents", 100000),
        min_term_months=kw.pop("min_term_months", 6),
        max_term_months=kw.pop("max_term_months", 36),
        **kw,
    )


def term_discount(rule_set_id, min_term_months=12, discount_bps=300):
    return SalesPriceTermDiscount(
        org_id=ORG_ID,
        site_id=site("shared"),
        rule_set_id=rule_set_id,
        min_term_months=min_term_months,
        discount_bps=discount_bps,
    )


def payment_adjustment(rule_set_id, payment_cycle="annual", adjustment_bps=300):
    return SalesPricePaymentAdjustment(
        org_id=ORG_ID,
        site_id=site("shared"),
        rule_set_id=rule_set_id,
        payment_cycle=payment_cycle,
        adjustment_bps=adjustment_bps,
    )


def volume_discount(rule_set_id, min_seats=10, discount_bps=200):
    return SalesPriceVolumeDiscount(
        org_id=ORG_ID,
        site_id=site("shared"),
        rule_set_id=rule_set_id,
        min_seats=min_seats,
        discount_bps=discount_bps,
    )


def free_rent_rule(rule_set_id, per_term_months=12, free_days=7, max_free_days=30):
    return SalesPriceFreeRentRule(
        org_id=ORG_ID,
        site_id=site("shared"),
        rule_set_id=rule_set_id,
        per_term_months=per_term_months,
        free_days=free_days,
        max_free_days=max_free_days,
    )


PUBLISHED_AT = datetime(2026, 5, 20, 9, 0, tzinfo=timezone.utc)
V1_EFF = date(2026, 1, 1)
V2_EFF = date(2026, 6, 1)
V3_EFF = date(2026, 11, 1)
