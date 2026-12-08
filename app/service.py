"""Read-only query services for the versioned sales price rule tables.

Scope note: this ticket ships only the read side. Creation, publishing and
archiving flows belong to a separate maintenance ticket; published/archived
rows are immutable at the database level (triggers), so these services are
safe to expose to any reader (e.g. the quotation engine).
"""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    SalesPriceFreeRentRule,
    SalesPricePaymentAdjustment,
    SalesPriceRuleItem,
    SalesPriceRuleSet,
    SalesPriceTermDiscount,
    SalesPriceVolumeDiscount,
)

# Statuses a rule set can be "active in" on a past or present date.
# draft versions never took effect; published/archived versions did.
_ACTIVE_STATUSES = ("published", "archived")


def get_active_rule_set(
    session: Session, site_id: uuid.UUID, at_date: date
) -> SalesPriceRuleSet | None:
    """Return the rule set version effective for *site_id* on *at_date*.

    Point-in-time ("as of") semantics based on ``effective_from``:

    - draft versions never took effect and are never returned;
    - a published/archived version is effective from its ``effective_from``
      until the next version's ``effective_from`` supersedes it (versions
      never overlap within a site, so the greatest ``effective_from`` that is
      ``<= at_date`` is the version that was in effect);
    - before the first version's ``effective_from`` the function returns
      ``None``;
    - soft-deleted rows are excluded;
    - ties on ``effective_from`` resolve to the greater ``version_no``.
    """
    stmt = (
        select(SalesPriceRuleSet)
        .where(
            SalesPriceRuleSet.site_id == site_id,
            SalesPriceRuleSet.deleted_at.is_(None),
            SalesPriceRuleSet.status.in_(_ACTIVE_STATUSES),
            SalesPriceRuleSet.effective_from <= at_date,
        )
        .order_by(
            SalesPriceRuleSet.effective_from.desc(),
            SalesPriceRuleSet.version_no.desc(),
        )
        .limit(1)
    )
    return session.execute(stmt).scalar_one_or_none()


def get_rule_set(session: Session, version_id: uuid.UUID) -> dict[str, Any] | None:
    """Return a rule set version with all of its detail rows (read-only).

    Returns ``None`` when *version_id* does not exist or is soft-deleted.
    The returned mapping carries the rule set row plus its five detail lists,
    each filtered on ``deleted_at IS NULL``:

    - ``rule_set``: SalesPriceRuleSet
    - ``items``: list[SalesPriceRuleItem]
    - ``term_discounts``: list[SalesPriceTermDiscount]
    - ``payment_adjustments``: list[SalesPricePaymentAdjustment]
    - ``volume_discounts``: list[SalesPriceVolumeDiscount]
    - ``free_rent_rules``: list[SalesPriceFreeRentRule]
    """
    rule_set = session.execute(
        select(SalesPriceRuleSet).where(
            SalesPriceRuleSet.id == version_id,
            SalesPriceRuleSet.deleted_at.is_(None),
        )
    ).scalar_one_or_none()
    if rule_set is None:
        return None

    def _children(model):
        return list(
            session.execute(
                select(model)
                .where(model.rule_set_id == version_id, model.deleted_at.is_(None))
                .order_by(model.id)
            ).scalars().all()
        )

    return {
        "rule_set": rule_set,
        "items": _children(SalesPriceRuleItem),
        "term_discounts": _children(SalesPriceTermDiscount),
        "payment_adjustments": _children(SalesPricePaymentAdjustment),
        "volume_discounts": _children(SalesPriceVolumeDiscount),
        "free_rent_rules": _children(SalesPriceFreeRentRule),
    }
