"""get_rule_set(version_id) returns the rule set with all detail rows."""
import datetime
import uuid

from app.service import get_rule_set
from tests.factories import (
    PUBLISHED_AT,
    V1_EFF,
    free_rent_rule,
    item,
    payment_adjustment,
    rule_set,
    site,
    term_discount,
    volume_discount,
)


def _seed_full_set(session, s_id):
    rs = rule_set(s_id, 1, "published", V1_EFF, published_at=PUBLISHED_AT)
    session.add(rs)
    session.flush()
    session.add(item(rs.id, product_type="fixed_desk"))
    session.add(item(rs.id, product_type="private_office", pricing_unit="per_unit_month",
                     list_price_cents=480000, floor_price_cents=420000))
    session.add(term_discount(rs.id, min_term_months=12, discount_bps=300))
    session.add(payment_adjustment(rs.id, payment_cycle="annual", adjustment_bps=300))
    session.add(volume_discount(rs.id, min_seats=30, discount_bps=400))
    session.add(free_rent_rule(rs.id, per_term_months=12, free_days=7, max_free_days=30))
    session.commit()
    return rs.id


def test_get_rule_set_returns_rule_set_and_all_detail_lists(session_factory):
    factory = session_factory
    s_id = site("grs-full")
    with factory() as session:
        rs_id = _seed_full_set(session, s_id)

        snapshot = get_rule_set(session, rs_id)
        assert snapshot is not None
        assert snapshot["rule_set"].id == rs_id
        assert snapshot["rule_set"].status == "published"

        items = {i.product_type for i in snapshot["items"]}
        assert items == {"fixed_desk", "private_office"}
        assert len(snapshot["term_discounts"]) == 1
        assert snapshot["term_discounts"][0].discount_bps == 300
        assert len(snapshot["payment_adjustments"]) == 1
        assert snapshot["payment_adjustments"][0].payment_cycle == "annual"
        assert snapshot["payment_adjustments"][0].adjustment_bps == 300
        assert snapshot["volume_discounts"][0].min_seats == 30
        assert snapshot["free_rent_rules"][0].free_days == 7


def test_get_rule_set_unknown_id_returns_none(session_factory):
    factory = session_factory
    with factory() as session:
        assert get_rule_set(session, uuid.uuid4()) is None


def test_get_rule_set_excludes_soft_deleted_rows(session_factory):
    """Soft delete (deleted_at) rows are excluded from the read model; a draft
    set is used because published rows are immutable (no UPDATE, incl. soft
    delete, once published)."""
    factory = session_factory
    s_id = site("grs-softdel")
    with factory() as session:
        rs = rule_set(s_id, 1, "draft", V1_EFF)
        session.add(rs)
        session.flush()
        session.add(item(rs.id))
        session.add(term_discount(rs.id))
        session.commit()

        target = get_rule_set(session, rs.id)["term_discounts"][0]
        target.deleted_at = datetime.datetime(2026, 7, 1, tzinfo=datetime.timezone.utc)
        session.commit()

        snap = get_rule_set(session, rs.id)
        assert len(snap["term_discounts"]) == 0
        assert len(snap["items"]) == 1  # other details untouched
