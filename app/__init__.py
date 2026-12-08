"""sales_price — versioned sales price rule tables (models, migrations, read-only services).

This package covers ticket scope: data model, Alembic migrations, and the
read-only query services ``get_active_rule_set(site_id, at_date)`` and
``get_rule_set(version_id)``. Maintenance/publish interfaces are a separate
ticket; the quotation computation engine consumes these tables read-only.
"""
