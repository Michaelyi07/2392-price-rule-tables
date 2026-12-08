"""AC3: get_active_rule_set(site_id, at_date) returns the version effective
on the specified date, based on effective_from."""
import datetime

import pytest

from sqlalchemy import select

from app.models import SalesPriceRuleSet
from app.service import get_active_rule_set
from tests.factories import PUBLISHED_AT, V1_EFF, V2_EFF, V3_EFF, rule_set, site


def _seed_three_versions(session, s_id):
    """One site, three versions across dates:
    v1 archived (effective 2026-01-01), v2 published (effective 2026-06-01),
    v3 draft (effective 2026-11-01). Only one published per site is allowed,
    so the history is v1 superseded by v2; v3 has never taken effect."""
    session.add(rule_set(s_id, 1, "archived", V1_EFF, published_at=PUBLISHED_AT,
                         remark="fictional 2026 H1 price book"))
    session.add(rule_set(s_id, 2, "published", V2_EFF, published_at=PUBLISHED_AT,
                         remark="fictional 2026 H2 price book"))
    session.add(rule_set(s_id, 3, "draft", V3_EFF,
                         remark="fictional 2027 draft price book"))
    session.commit()


def test_ac3_returns_version_effective_on_specified_date(session_factory):
    factory = session_factory
    s_id = site("ac3-history")
    with factory() as session:
        _seed_three_versions(session, s_id)

        # before the first version took effect -> no active version
        assert get_active_rule_set(session, s_id, datetime.date(2025, 12, 31)) is None
        # effective_from is inclusive: on 2026-01-01 v1 is the active version
        v = get_active_rule_set(session, s_id, V1_EFF)
        assert v is not None and v.version_no == 1 and v.status == "archived"
        # between v1 and v2 effective dates -> v1 (the version in effect then)
        v = get_active_rule_set(session, s_id, datetime.date(2026, 3, 15))
        assert v is not None and v.version_no == 1
        # on v2's effective_from the newer version takes over (inclusive)
        v = get_active_rule_set(session, s_id, V2_EFF)
        assert v is not None and v.version_no == 2 and v.status == "published"
        # after both dates -> v2 remains the version effective on that date
        v = get_active_rule_set(session, s_id, datetime.date(2026, 8, 1))
        assert v is not None and v.version_no == 2
        # a draft (v3) never becomes active, even past its effective_from
        v = get_active_rule_set(session, s_id, datetime.date(2027, 3, 1))
        assert v is not None and v.version_no == 2


def test_ac3_published_version_not_active_before_its_effective_from(session_factory):
    factory = session_factory
    s_id = site("ac3-future")
    with factory() as session:
        session.add(rule_set(s_id, 1, "published", datetime.date(2027, 1, 1),
                             published_at=PUBLISHED_AT))
        session.commit()
        assert get_active_rule_set(session, s_id, datetime.date(2026, 12, 31)) is None
        v = get_active_rule_set(session, s_id, datetime.date(2027, 1, 1))
        assert v is not None and v.version_no == 1


def test_ac3_sites_are_isolated(session_factory):
    factory = session_factory
    s_a = site("ac3-iso-a")
    s_b = site("ac3-iso-b")
    with factory() as session:
        _seed_three_versions(session, s_a)
        session.add(rule_set(s_b, 1, "published", datetime.date(2026, 2, 1),
                             published_at=PUBLISHED_AT))
        session.commit()

        v = get_active_rule_set(session, s_b, datetime.date(2026, 3, 15))
        assert v is not None and v.version_no == 1  # v2 belongs to site A only


def test_ac3_empty_site_returns_none(session_factory):
    factory = session_factory
    with factory() as session:
        assert get_active_rule_set(session, site("ac3-empty"),
                                   datetime.date(2026, 6, 1)) is None


def test_ac3_archived_version_cannot_even_be_soft_deleted(session_factory):
    """Edge consistency: archived rows are immutable, so a soft delete (an
    UPDATE) is intercepted too — the as-of history cannot be tampered with."""
    from sqlalchemy import exc

    factory = session_factory
    s_id = site("ac3-nosoftdel")
    with factory() as session:
        _seed_three_versions(session, s_id)
        v1 = session.execute(
            select(SalesPriceRuleSet).where(
                SalesPriceRuleSet.site_id == s_id,
                SalesPriceRuleSet.version_no == 1,
            )
        ).scalar_one()
        v1.deleted_at = datetime.datetime(2026, 7, 1, tzinfo=datetime.timezone.utc)
        with pytest.raises(exc.DBAPIError) as err:
            session.commit()
        assert "immutable" in str(err.value)
        session.rollback()
        # history intact: v1 still answers for March
        v = get_active_rule_set(session, s_id, datetime.date(2026, 3, 15))
        assert v is not None and v.version_no == 1
