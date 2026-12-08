"""create sales price rule tables, indexes, immutability triggers

Revision ID: 0001
Revises:
Create Date: 2026-12-08

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

RULE_SET_STATUSES = ("draft", "published", "archived")
PRODUCT_TYPES = ("fixed_desk", "flex_desk", "private_office", "suite")
PRICING_UNITS = ("per_seat_month", "per_unit_month")
PAYMENT_CYCLES = ("monthly", "quarterly", "semiannual", "annual")

TRIGGER_TABLES = (
    "sales_price_rule_items",
    "sales_price_term_discounts",
    "sales_price_payment_adjustments",
    "sales_price_volume_discounts",
    "sales_price_free_rent_rules",
)

# published/archived rule sets and their line items prohibit UPDATE/DELETE
# (database triggers, per ticket scope).
TRIGGER_FUNCTIONS_SQL = """
CREATE OR REPLACE FUNCTION sales_price_rule_sets_lock_published() RETURNS trigger AS $$
BEGIN
    IF OLD.status IN ('published', 'archived') THEN
        RAISE EXCEPTION 'sales_price_rule_sets id=% has status=% and is immutable: % prohibited',
            OLD.id, OLD.status, TG_OP;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION sales_price_rule_children_lock_published() RETURNS trigger AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM sales_price_rule_sets p
        WHERE p.id = OLD.rule_set_id AND p.status IN ('published', 'archived')
    ) THEN
        RAISE EXCEPTION 'sales_price_% rule_set_id=% belongs to a published/archived rule set and is immutable: % prohibited',
            TG_TABLE_NAME, OLD.rule_set_id, TG_OP;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
END;
$$ LANGUAGE plpgsql;
"""


def _in_list(values) -> str:
    return ", ".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.create_table(
        "sales_price_rule_sets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("deposit_months", sa.Integer(), nullable=True),
        sa.Column("published_by", sa.Uuid(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.CheckConstraint(
            f"status IN ({_in_list(RULE_SET_STATUSES)})",
            name="ck_sales_price_rule_sets_status_allowed_values",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sales_price_rule_sets"),
        sa.UniqueConstraint(
            "site_id", "version_no", name="uq_sales_price_rule_sets_site_version"
        ),
    )
    op.create_index(
        "uq_sales_price_rule_sets_one_published_per_site",
        "sales_price_rule_sets",
        ["site_id"],
        unique=True,
        postgresql_where=sa.text("status = 'published'"),
    )
    op.create_index(
        "ix_sales_price_rule_sets_status_effective",
        "sales_price_rule_sets",
        ["status", "effective_from"],
    )
    op.create_index(
        "ix_sales_price_rule_sets_deleted_at", "sales_price_rule_sets", ["deleted_at"]
    )

    op.create_table(
        "sales_price_rule_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rule_set_id", sa.Uuid(), nullable=False),
        sa.Column("product_type", sa.String(length=32), nullable=False),
        sa.Column("pricing_unit", sa.String(length=32), nullable=False),
        sa.Column("list_price_cents", sa.BigInteger(), nullable=False),
        sa.Column("floor_price_cents", sa.BigInteger(), nullable=False),
        sa.Column("min_term_months", sa.Integer(), nullable=False),
        sa.Column("max_term_months", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            f"product_type IN ({_in_list(PRODUCT_TYPES)})",
            name="ck_sales_price_rule_items_product_type_allowed_values",
        ),
        sa.CheckConstraint(
            f"pricing_unit IN ({_in_list(PRICING_UNITS)})",
            name="ck_sales_price_rule_items_pricing_unit_allowed_values",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sales_price_rule_items"),
        sa.ForeignKeyConstraint(
            ["rule_set_id"],
            ["sales_price_rule_sets.id"],
            name="fk_sales_price_rule_items_sales_price_rule_sets",
        ),
    )
    op.create_index(
        "ix_sales_price_rule_items_rule_set_id", "sales_price_rule_items", ["rule_set_id"]
    )
    op.create_index(
        "ix_sales_price_rule_items_deleted_at", "sales_price_rule_items", ["deleted_at"]
    )

    op.create_table(
        "sales_price_term_discounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rule_set_id", sa.Uuid(), nullable=False),
        sa.Column("min_term_months", sa.Integer(), nullable=False),
        sa.Column("discount_bps", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_sales_price_term_discounts"),
        sa.ForeignKeyConstraint(
            ["rule_set_id"],
            ["sales_price_rule_sets.id"],
            name="fk_sales_price_term_discounts_sales_price_rule_sets",
        ),
    )
    op.create_index(
        "ix_sales_price_term_discounts_rule_set_id",
        "sales_price_term_discounts",
        ["rule_set_id"],
    )
    op.create_index(
        "ix_sales_price_term_discounts_deleted_at",
        "sales_price_term_discounts",
        ["deleted_at"],
    )

    op.create_table(
        "sales_price_payment_adjustments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rule_set_id", sa.Uuid(), nullable=False),
        sa.Column("payment_cycle", sa.String(length=16), nullable=False),
        sa.Column("adjustment_bps", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            f"payment_cycle IN ({_in_list(PAYMENT_CYCLES)})",
            name="ck_sales_price_payment_adjustments_payment_cycle_allowed_values",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sales_price_payment_adjustments"),
        sa.ForeignKeyConstraint(
            ["rule_set_id"],
            ["sales_price_rule_sets.id"],
            name="fk_sales_price_payment_adjustments_sales_price_rule_sets",
        ),
    )
    op.create_index(
        "ix_sales_price_payment_adjustments_rule_set_id",
        "sales_price_payment_adjustments",
        ["rule_set_id"],
    )
    op.create_index(
        "ix_sales_price_payment_adjustments_deleted_at",
        "sales_price_payment_adjustments",
        ["deleted_at"],
    )

    op.create_table(
        "sales_price_volume_discounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rule_set_id", sa.Uuid(), nullable=False),
        sa.Column("min_seats", sa.Integer(), nullable=False),
        sa.Column("discount_bps", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_sales_price_volume_discounts"),
        sa.ForeignKeyConstraint(
            ["rule_set_id"],
            ["sales_price_rule_sets.id"],
            name="fk_sales_price_volume_discounts_sales_price_rule_sets",
        ),
    )
    op.create_index(
        "ix_sales_price_volume_discounts_rule_set_id",
        "sales_price_volume_discounts",
        ["rule_set_id"],
    )
    op.create_index(
        "ix_sales_price_volume_discounts_deleted_at",
        "sales_price_volume_discounts",
        ["deleted_at"],
    )

    op.create_table(
        "sales_price_free_rent_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rule_set_id", sa.Uuid(), nullable=False),
        sa.Column("per_term_months", sa.Integer(), nullable=False),
        sa.Column("free_days", sa.Integer(), nullable=False),
        sa.Column("max_free_days", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_sales_price_free_rent_rules"),
        sa.ForeignKeyConstraint(
            ["rule_set_id"],
            ["sales_price_rule_sets.id"],
            name="fk_sales_price_free_rent_rules_sales_price_rule_sets",
        ),
    )
    op.create_index(
        "ix_sales_price_free_rent_rules_rule_set_id",
        "sales_price_free_rent_rules",
        ["rule_set_id"],
    )
    op.create_index(
        "ix_sales_price_free_rent_rules_deleted_at",
        "sales_price_free_rent_rules",
        ["deleted_at"],
    )

    # audit-column helper indexes (mirror model index=True declarations)
    op.create_index("ix_sales_price_rule_sets_org_id", "sales_price_rule_sets", ["org_id"])
    op.create_index("ix_sales_price_rule_sets_site_id", "sales_price_rule_sets", ["site_id"])
    for table in ("sales_price_rule_items", "sales_price_term_discounts",
                  "sales_price_payment_adjustments", "sales_price_volume_discounts",
                  "sales_price_free_rent_rules"):
        op.create_index(f"ix_{table}_org_id", table, ["org_id"])
        op.create_index(f"ix_{table}_site_id", table, ["site_id"])

    op.execute(TRIGGER_FUNCTIONS_SQL)
    op.execute(
        "CREATE TRIGGER trg_sales_price_rule_sets_lock_published "
        "BEFORE UPDATE OR DELETE ON sales_price_rule_sets "
        "FOR EACH ROW EXECUTE FUNCTION sales_price_rule_sets_lock_published()"
    )
    for table in TRIGGER_TABLES:
        op.execute(
            f"CREATE TRIGGER trg_{table}_lock_published "
            f"BEFORE UPDATE OR DELETE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION sales_price_rule_children_lock_published()"
        )


def downgrade() -> None:
    for table in TRIGGER_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_lock_published ON {table}")
    op.execute("DROP TRIGGER IF EXISTS trg_sales_price_rule_sets_lock_published ON sales_price_rule_sets")
    op.execute("DROP FUNCTION IF EXISTS sales_price_rule_children_lock_published()")
    op.execute("DROP FUNCTION IF EXISTS sales_price_rule_sets_lock_published()")

    for table in (
        "sales_price_free_rent_rules",
        "sales_price_volume_discounts",
        "sales_price_payment_adjustments",
        "sales_price_term_discounts",
        "sales_price_rule_items",
    ):
        op.drop_table(table)
    op.drop_table("sales_price_rule_sets")
