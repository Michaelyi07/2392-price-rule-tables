"""Test fixtures: real PostgreSQL 16 database + Alembic-migrated schema.

The schema is created by `alembic upgrade head` (never create_all) against a
dedicated test database; every test starts from truncated tables.
DATABASE_URL is set for the app code (env-only configuration).
"""
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]

PG_HOST = os.environ.get("PGHOST", "127.0.0.1")
PG_PORT = os.environ.get("PGPORT", "5433")
TEST_DB = "sales_price_2392_test"
TEST_URL = os.environ.get(
    "TEST_DATABASE_URL",
    f"postgresql+psycopg://postgres@{PG_HOST}:{PG_PORT}/{TEST_DB}",
)
ADMIN_URL = f"postgresql+psycopg://postgres@{PG_HOST}:{PG_PORT}/postgres"

TABLES = (
    "sales_price_free_rent_rules, sales_price_volume_discounts, "
    "sales_price_payment_adjustments, sales_price_term_discounts, "
    "sales_price_rule_items, sales_price_rule_sets"
)

os.environ["DATABASE_URL"] = TEST_URL


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    """Create the test database if needed and migrate it with alembic."""
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :d"), {"d": TEST_DB}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{TEST_DB}"'))
    admin.dispose()

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", TEST_URL)
    command.upgrade(cfg, "head")
    yield TEST_URL


@pytest.fixture()
def session_factory(migrated_database):
    from app.db import make_session_factory

    factory = make_session_factory(TEST_URL)
    # clean slate per test (alembic_version preserved; TRUNCATE does not fire
    # row triggers, so immutability triggers stay intact)
    engine = factory.kw["bind"]
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} CASCADE"))
    yield factory
