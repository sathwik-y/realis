"""Guards the Python models against the Flyway schema: every mapped table and column must
exist in a database built from the canonical V1__init.sql. If they ever drift, this fails.
"""

import pathlib

import pytest
from sqlalchemy import create_engine, inspect
from testcontainers.postgres import PostgresContainer

import vic.db.models  # noqa: F401 — registers all models on Base.metadata
from vic.db.base import Base

_MIGRATIONS = pathlib.Path(__file__).parents[3] / "app-api/src/main/resources/db/migration"


def migration_statements() -> list[str]:
    """All Flyway migrations (V1, V2, ...) flattened into ordered SQL statements."""
    stmts: list[str] = []
    for sql_file in sorted(_MIGRATIONS.glob("V*.sql")):
        lines = [ln for ln in sql_file.read_text().splitlines() if not ln.strip().startswith("--")]
        stmts.extend(s.strip() for s in "\n".join(lines).split(";") if s.strip())
    return stmts


@pytest.fixture(scope="module")
def schema_engine():
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as pg:
        engine = create_engine(pg.get_connection_url())
        with engine.begin() as conn:
            for stmt in migration_statements():
                conn.exec_driver_sql(stmt)
        yield engine
        engine.dispose()


def test_every_model_table_and_column_exists(schema_engine):
    insp = inspect(schema_engine)
    db_tables = set(insp.get_table_names())
    problems: list[str] = []
    for table_name, table in Base.metadata.tables.items():
        if table_name not in db_tables:
            problems.append(f"missing table: {table_name}")
            continue
        db_cols = {c["name"] for c in insp.get_columns(table_name)}
        missing = {c.name for c in table.columns} - db_cols
        if missing:
            problems.append(f"{table_name}: columns missing in DB: {sorted(missing)}")
    assert not problems, "model/schema drift:\n" + "\n".join(problems)


def test_all_17_tables_present(schema_engine):
    assert len(inspect(schema_engine).get_table_names()) == 17
