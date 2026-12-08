"""AC2: UPDATE (and DELETE) on published/archived rule sets and their line
items is intercepted by the database triggers and raises a clear error."""
import datetime

import pytest
from sqlalchemy import exc, select

from app.models import (
    SalesPriceFreeRentRule,
    SalesPricePaymentAdjustment,
    SalesPriceRuleItem,
    SalesPriceRuleSet,
    SalesPriceTermDiscount,
    SalesPriceVolumeDiscount,
)
from tests.factories import PUBLISHED_AT, V1_EFF, V2_EFF, free_rent_rule, item, payment_adjustment, rule_set, site, term_discount, volume_discount


def _seed_published(session, s_id):
    rs = rule_set(s_id, 1, "published", V1_EFF, published_at=PUBLISHED_AT,
                  remark="original remark")
    session.add(rs)
    session.flush()
    session.add(item(rs.id))
    session.add(term_discount(rs.id))
    session.add(payment_adjustment(rs.id))
    session.add(volume_discount(rs.id))
    session.add(free_rent_rule(rs.id))
    session.commit()
    return rs.id


def test_ac2_update_published_rule_set_intercepted(session_factory):
    factory = session_factory
    s_id = site("ac2-update")
    with factory() as session:
        rs_id = _seed_published(session, s_id)

        row = session.get(SalesPriceRuleSet, rs_id)
        row.remark = "tampered"
        with pytest.raises(exc.DBAPIError) as err:
            session.commit()
        # clear, explicit error raised by the database trigger
        assert "immutable" in str(err.value)
        assert "UPDATE" in str(err.value)

        session.rollback()
        untouched = session.get(SalesPriceRuleSet, rs_id)
        assert untouched.remark == "original remark"  # data unchanged
        assert untouched.status == "published"


def test_ac2_delete_published_rule_set_intercepted(session_factory):
    factory = session_factory
    s_id = site("ac2-delete")
    with factory() as session:
        rs_id = _seed_published(session, s_id)

        row = session.get(SalesPriceRuleSet, rs_id)
        session.delete(row)
        with pytest.raises(exc.DBAPIError) as err:
            session.commit()
        assert "immutable" in str(err.value)
        assert "DELETE" in str(err.value)

        session.rollback()
        assert session.get(SalesPriceRuleSet, rs_id) is not None


def test_ac2_archived_rule_set_is_immutable_too(session_factory):
    factory = session_factory
    s_id = site("ac2-archived")
    with factory() as session:
        rs = rule_set(s_id, 1, "archived", V1_EFF, published_at=PUBLISHED_AT,
                      remark="archived remark")
        session.add(rs)
        session.commit()
        rs_id = rs.id

        row = session.get(SalesPriceRuleSet, rs_id)
        row.remark = "tampered"
        with pytest.raises(exc.DBAPIError) as err:
            session.commit()
        assert "immutable" in str(err.value)
        session.rollback()
        assert session.get(SalesPriceRuleSet, rs_id).remark == "archived remark"

        session.delete(session.get(SalesPriceRuleSet, rs_id))
        with pytest.raises(exc.DBAPIError) as err:
            session.commit()
        assert "immutable" in str(err.value)
        session.rollback()
        assert session.get(SalesPriceRuleSet, rs_id) is not None


def test_ac2_soft_delete_of_published_rule_set_is_intercepted_too(session_factory):
    """A soft delete is an UPDATE (deleted_at) — the trigger blocks it on
    published rows as well, so history cannot be removed even softly."""
    factory = session_factory
    s_id = site("ac2-softdel")
    with factory() as session:
        rs_id = _seed_published(session, s_id)

        row = session.get(SalesPriceRuleSet, rs_id)
        row.deleted_at = datetime.datetime(2026, 7, 1, tzinfo=datetime.timezone.utc)
        with pytest.raises(exc.DBAPIError) as err:
            session.commit()
        assert "immutable" in str(err.value)

        session.rollback()
        untouched = session.get(SalesPriceRuleSet, rs_id)
        assert untouched.deleted_at is None
        assert untouched.status == "published"


def test_ac2_line_items_of_published_set_are_locked(session_factory):
    factory = session_factory
    s_id = site("ac2-items")
    with factory() as session:
        rs_id = _seed_published(session, s_id)

        # UPDATE on an item
        entry = session.execute(
            select(SalesPriceRuleItem).where(SalesPriceRuleItem.rule_set_id == rs_id)
        ).scalar_one()
        entry.list_price_cents = 999999
        with pytest.raises(exc.DBAPIError) as err:
            session.commit()
        assert "immutable" in str(err.value)
        session.rollback()
        assert session.execute(
            select(SalesPriceRuleItem.list_price_cents).where(
                SalesPriceRuleItem.id == entry.id
            )
        ).scalar_one() == 120000

        # DELETE on each detail table of the published set
        for model in (
            SalesPriceRuleItem,
            SalesPriceTermDiscount,
            SalesPricePaymentAdjustment,
            SalesPriceVolumeDiscount,
            SalesPriceFreeRentRule,
        ):
            child = session.execute(
                select(model).where(model.rule_set_id == rs_id)
            ).scalars().first()
            session.delete(child)
            with pytest.raises(exc.DBAPIError) as err:
                session.commit()
            assert "immutable" in str(err.value)
            session.rollback()


def test_ac2_draft_rows_remain_writable(session_factory):
    """Three-state check: the lock must not over-block draft rows."""
    factory = session_factory
    s_id = site("ac2-draft")
    with factory() as session:
        rs = rule_set(s_id, 1, "draft", V2_EFF, remark="draft remark")
        session.add(rs)
        session.flush()
        entry = item(rs.id)
        session.add(entry)
        session.commit()

        rs.remark = "edited draft remark"
        entry.list_price_cents = 130000
        session.commit()  # draft stays writable

        session.delete(entry)
        session.delete(rs)
        session.commit()  # draft deletable too
        assert session.get(SalesPriceRuleSet, rs.id) is None


def test_ac2_items_of_draft_set_remain_writable_but_published_sibling_locked(session_factory):
    """A draft version of the same site is editable while the published one
    (and its items) stays locked."""
    factory = session_factory
    s_id = site("ac2-mixed")
    with factory() as session:
        pub_id = _seed_published(session, s_id)
        draft = rule_set(s_id, 2, "draft", datetime.date(2027, 1, 1))
        session.add(draft)
        session.flush()
        draft_item = item(draft.id)
        session.add(draft_item)
        session.commit()

        draft_item.list_price_cents = 150000
        session.commit()  # draft item editable

        pub_item = session.execute(
            select(SalesPriceRuleItem).where(SalesPriceRuleItem.rule_set_id == pub_id)
        ).scalar_one()
        pub_item.list_price_cents = 1
        with pytest.raises(exc.DBAPIError):
            session.commit()
        session.rollback()
