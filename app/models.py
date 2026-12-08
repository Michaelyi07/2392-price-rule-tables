"""ORM models for the six versioned sales price rule tables.

Business tables all carry the unified audit columns
id(UUID) / org_id / site_id / created_at / created_by / updated_at /
deleted_at (soft delete), and monetary amounts are integer cents,
per the platform's unified technical conventions.

Status / enum words are kept verbatim from the ticket scope:
- rule set status: draft / published / archived
- product_type:    fixed_desk / flex_desk / private_office / suite
- pricing_unit:    per_seat_month / per_unit_month
- payment_cycle:   monthly / quarterly / semiannual / annual

Immutability of published/archived rule sets and their line items is enforced
by database triggers created in the Alembic migration (see
migrations/versions/0001_create_sales_price_tables.py).
"""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

RULE_SET_STATUSES = ("draft", "published", "archived")
PRODUCT_TYPES = ("fixed_desk", "flex_desk", "private_office", "suite")
PRICING_UNITS = ("per_seat_month", "per_unit_month")
PAYMENT_CYCLES = ("monthly", "quarterly", "semiannual", "annual")


class AuditMixin:
    """Unified convention columns shared by every business table."""

    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid(), nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid(), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )


class SalesPriceRuleSet(AuditMixin, Base):
    """Versioned price rule set. Only one ``published`` per site at any time
    (partial unique index); version_no increments within a site."""

    __tablename__ = "sales_price_rule_sets"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'published', 'archived')",
            name="status_allowed_values",
        ),
        UniqueConstraint("site_id", "version_no", name="uq_sales_price_rule_sets_site_version"),
        Index(
            "uq_sales_price_rule_sets_one_published_per_site",
            "site_id",
            unique=True,
            postgresql_where=text("status = 'published'"),
        ),
        Index("ix_sales_price_rule_sets_status_effective", "status", "effective_from"),
    )

    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    deposit_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    published_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)


class _RuleSetChildMixin(AuditMixin):
    """Common FK for the five detail tables hanging off a rule set."""

    rule_set_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(),
        ForeignKey("sales_price_rule_sets.id"),
        nullable=False,
        index=True,
    )


class SalesPriceRuleItem(_RuleSetChildMixin, Base):
    """Per-product-type pricing line of a rule set."""

    __tablename__ = "sales_price_rule_items"
    __table_args__ = (
        CheckConstraint(
            "product_type IN ('fixed_desk', 'flex_desk', 'private_office', 'suite')",
            name="product_type_allowed_values",
        ),
        CheckConstraint(
            "pricing_unit IN ('per_seat_month', 'per_unit_month')",
            name="pricing_unit_allowed_values",
        ),
    )

    product_type: Mapped[str] = mapped_column(String(32), nullable=False)
    pricing_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    list_price_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    floor_price_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    min_term_months: Mapped[int] = mapped_column(Integer, nullable=False)
    # NULL = no upper bound on term length
    max_term_months: Mapped[int | None] = mapped_column(Integer, nullable=True)


class SalesPriceTermDiscount(_RuleSetChildMixin, Base):
    """Long-term discount by minimum term length; discount_bps is basis points
    (300 = 3%)."""

    __tablename__ = "sales_price_term_discounts"

    min_term_months: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_bps: Mapped[int] = mapped_column(Integer, nullable=False)


class SalesPricePaymentAdjustment(_RuleSetChildMixin, Base):
    """Payment-cycle adjustment; adjustment_bps positive = discount,
    negative = surcharge."""

    __tablename__ = "sales_price_payment_adjustments"
    __table_args__ = (
        CheckConstraint(
            "payment_cycle IN ('monthly', 'quarterly', 'semiannual', 'annual')",
            name="payment_cycle_allowed_values",
        ),
    )

    payment_cycle: Mapped[str] = mapped_column(String(16), nullable=False)
    adjustment_bps: Mapped[int] = mapped_column(Integer, nullable=False)


class SalesPriceVolumeDiscount(_RuleSetChildMixin, Base):
    """Volume discount by seat count threshold."""

    __tablename__ = "sales_price_volume_discounts"

    min_seats: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_bps: Mapped[int] = mapped_column(Integer, nullable=False)


class SalesPriceFreeRentRule(_RuleSetChildMixin, Base):
    """Rent-free days granted per full term months; NULL max_free_days = no cap."""

    __tablename__ = "sales_price_free_rent_rules"

    per_term_months: Mapped[int] = mapped_column(Integer, nullable=False)
    free_days: Mapped[int] = mapped_column(Integer, nullable=False)
    max_free_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
