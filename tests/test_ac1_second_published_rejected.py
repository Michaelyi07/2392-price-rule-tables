"""AC1: a second published rule set for the same site is rejected by the
database (partial unique index uq_sales_price_rule_sets_one_published_per_site)."""
import datetime

import pytest
from sqlalchemy import exc, select

from app.models import SalesPriceRuleSet
from tests.factories import PUBLISHED_AT, rule_set, site


def test_ac1_second_published_rule_set_rejected_by_database(session_factory):
    factory = session_factory
    s_id = site("ac1")
    with factory() as session:
        session.add(
            rule_set(s_id, 1, "published", datetime.date(2026, 1, 1),
                     published_at=PUBLISHED_AT)
        )
        session.commit()

        # a second published version for the SAME site must be refused by the DB
        session.add(
            rule_set(s_id, 2, "published", datetime.date(2026, 6, 1),
                     published_at=PUBLISHED_AT)
        )
        with pytest.raises(exc.IntegrityError) as err:
            session.commit()
        # mechanism-level proof: the rejection comes from the database
        # constraint, not an application-side check
        assert "uq_sales_price_rule_sets_one_published_per_site" in str(err.value)

        session.rollback()
        published = session.execute(
            select(SalesPriceRuleSet).where(
                SalesPriceRuleSet.site_id == s_id,
                SalesPriceRuleSet.status == "published",
            )
        ).scalars().all()
        assert len(published) == 1
        assert published[0].version_no == 1


def test_ac1_other_sites_and_drafts_are_not_blocked(session_factory):
    """The guard is per-site and only targets status='published'."""
    factory = session_factory
    s_a = site("ac1-a")
    s_b = site("ac1-b")
    with factory() as session:
        session.add(rule_set(s_a, 1, "published", datetime.date(2026, 1, 1),
                             published_at=PUBLISHED_AT))
        # another site publishing its own first version is fine
        session.add(rule_set(s_b, 1, "published", datetime.date(2026, 1, 1),
                             published_at=PUBLISHED_AT))
        # same site may hold a draft alongside the published version
        session.add(rule_set(s_a, 2, "draft", datetime.date(2026, 6, 1)))
        session.commit()

        published_sites = session.execute(
            select(SalesPriceRuleSet.site_id).where(
                SalesPriceRuleSet.status == "published"
            )
        ).scalars().all()
        assert set(published_sites) == {s_a, s_b}
