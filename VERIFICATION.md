# Verification record — real commands and raw outputs

Environment (recorded 2026-12-08, all runs on the day of delivery):

- OS: Windows 10 (10.0.19045, 64-bit), verification commands run in a POSIX shell on the same machine
- Python 3.13.14 (dedicated venv for this repo)
- PostgreSQL 16.9 (compiled by Visual C++ build 1943, 64-bit) at 127.0.0.1:5433
- SQLAlchemy 2.0.59, Alembic 1.20.1, psycopg 3.3.10, pytest 9.2.0
- Configuration via environment variables only (DATABASE_URL / TEST_DATABASE_URL)

The schema was never created with create_all; every database used below was
built by `alembic upgrade head`.

Note on output provenance: the blocks below are copied verbatim from the
evidence/pytest_output.txt and evidence/alembic_roundtrip.txt files in this
repository. The only edits applied to the raw terminal output were two
machine-specific path substitutions for privacy — the absolute venv path was
replaced with `<venv>` and the absolute repository path printed as
`rootdir:` was replaced with `<repo-root>`. Every test result line, every
number, and every Alembic log line is unchanged from the real run.

## 1. Full test suite on a freshly created PostgreSQL 16 database

Command:

```
set DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/sales_price_2392_test
set TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/sales_price_2392_test
python -m pytest tests/ -v
```

The test database was dropped and recreated immediately before this run, so
the session fixture's `alembic upgrade head` migrated an empty database.
Raw output (identical to evidence/pytest_output.txt):

```
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.2.0, pluggy-1.7.0 -- <venv>\Scripts\python.exe
cachedir: .pytest_cache
rootdir: <repo-root>
configfile: pytest.ini
collecting ... collected 17 items

tests/test_ac1_second_published_rejected.py::test_ac1_second_published_rule_set_rejected_by_database PASSED [  5%]
tests/test_ac1_second_published_rejected.py::test_ac1_other_sites_and_drafts_are_not_blocked PASSED [ 11%]
tests/test_ac2_published_immutable.py::test_ac2_update_published_rule_set_intercepted PASSED [ 17%]
tests/test_ac2_published_immutable.py::test_ac2_delete_published_rule_set_intercepted PASSED [ 23%]
tests/test_ac2_published_immutable.py::test_ac2_archived_rule_set_is_immutable_too PASSED [ 29%]
tests/test_ac2_published_immutable.py::test_ac2_soft_delete_of_published_rule_set_is_intercepted_too PASSED [ 35%]
tests/test_ac2_published_immutable.py::test_ac2_line_items_of_published_set_are_locked PASSED [ 41%]
tests/test_ac2_published_immutable.py::test_ac2_draft_rows_remain_writable PASSED [ 47%]
tests/test_ac2_published_immutable.py::test_ac2_items_of_draft_set_remain_writable_but_published_sibling_locked PASSED [ 52%]
tests/test_ac3_get_active_rule_set.py::test_ac3_returns_version_effective_on_specified_date PASSED [ 58%]
tests/test_ac3_get_active_rule_set.py::test_ac3_published_version_not_active_before_its_effective_from PASSED [ 64%]
tests/test_ac3_get_active_rule_set.py::test_ac3_sites_are_isolated PASSED [ 70%]
tests/test_ac3_get_active_rule_set.py::test_ac3_empty_site_returns_none PASSED [ 76%]
tests/test_ac3_get_active_rule_set.py::test_ac3_archived_version_cannot_even_be_soft_deleted PASSED [ 82%]
tests/test_get_rule_set.py::test_get_rule_set_returns_rule_set_and_all_detail_lists PASSED [ 88%]
tests/test_get_rule_set.py::test_get_rule_set_unknown_id_returns_none PASSED [ 94%]
tests/test_get_rule_set.py::test_get_rule_set_excludes_soft_deleted_rows PASSED [100%]

============================= 17 passed in 21.94s =============================
```

## 2. AC4 — alembic upgrade / downgrade round-trip + alembic check

A dedicated scratch database was dropped and recreated, then:

```
alembic -c alembic.ini upgrade head
alembic -c alembic.ini downgrade base
alembic -c alembic.ini upgrade head
alembic -c alembic.ini check
```

Raw output (identical to evidence/alembic_roundtrip.txt):

```
$ alembic -c alembic.ini upgrade head
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, create sales price rule tables, indexes, immutability triggers
exit=0
$ alembic -c alembic.ini downgrade base
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running downgrade 0001 -> , create sales price rule tables, indexes, immutability triggers
exit=0
$ alembic -c alembic.ini upgrade head
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, create sales price rule tables, indexes, immutability triggers
exit=0
$ alembic -c alembic.ini check
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.schemas
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.tables
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.types
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.constraints
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.defaults
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments
No new upgrade operations detected.
exit=0
```

## 3. Seed script (fictional demo data), twice (re-run behaviour)

```
alembic -c alembic.ini upgrade head
python -m seed.seed_demo     # first run
python -m seed.seed_demo     # second run (no-op)
```

Raw output:

```
== seed run 1 ==
seeded 3 fictional rule sets (v1 archived / v2 published / v3 draft)

get_active_rule_set(at=2025-12-31) -> None
get_active_rule_set(at=2026-03-15) -> v1 (archived, effective_from=2026-01-01)
get_active_rule_set(at=2026-08-01) -> v2 (published, effective_from=2026-06-01)
get_active_rule_set(at=2027-03-01) -> v2 (published, effective_from=2026-06-01)

get_rule_set(v2) -> items=4, term_discounts=3, payment_adjustments=4, volume_discounts=2, free_rent_rules=1
== seed run 2 (re-run) ==
demo rule sets already seeded; nothing to do

get_active_rule_set(at=2025-12-31) -> None
get_active_rule_set(at=2026-03-15) -> v1 (archived, effective_from=2026-01-01)
get_active_rule_set(at=2026-08-01) -> v2 (published, effective_from=2026-06-01)
get_active_rule_set(at=2027-03-01) -> v2 (published, effective_from=2026-06-01)

get_rule_set(v2) -> items=4, term_discounts=3, payment_adjustments=4, volume_discounts=2, free_rent_rules=1
```
