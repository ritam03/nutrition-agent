"""M3 exit check: migrations run cleanly both ways and match the models."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from nutrition_api.models import Base
from sqlalchemy import create_engine, inspect, text

from .conftest import TEST_DB_URL, alembic_config


def test_upgrade_downgrade_upgrade_and_no_drift(db_engine) -> None:
    cfg = alembic_config(TEST_DB_URL)
    command.downgrade(cfg, "base")
    engine = create_engine(TEST_DB_URL)
    with engine.connect() as conn:
        assert set(inspect(conn).get_table_names()) <= {"alembic_version"}
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
        assert diff == []
        no_rls = conn.scalars(text(
            "select relname from pg_class c join pg_namespace n on n.oid = c.relnamespace "
            "where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity "
            "and relname <> 'alembic_version'")).all()
        assert no_rls == []  # every table protected from Supabase's public REST API
    engine.dispose()
