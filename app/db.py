"""Declarative base with stable constraint naming + session factory helper.

Configuration (database URL) is read from environment variables only,
per the unified technical conventions; no credentials live in code.
"""
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    # short form: column is omitted so names stay within PostgreSQL's 63-char
    # identifier limit for long table names like sales_price_payment_adjustments
    "fk": "fk_%(table_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def make_session_factory(database_url: str) -> sessionmaker:
    """Build a session factory bound to *database_url* (e.g. from DATABASE_URL)."""
    engine = create_engine(database_url, future=True)
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)
