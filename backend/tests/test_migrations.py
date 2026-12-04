"""Real SQLite migration smoke test, isolated from developer data."""
import os
from pathlib import Path
import subprocess
import sys
from sqlalchemy import create_engine, inspect


def test_migrations_upgrade_twice(tmp_path):
    database = tmp_path / "migration.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{database.as_posix()}"}
    for _ in range(2):
        result = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                                cwd=Path(__file__).resolve().parents[1], env=env,
                                capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, "Isolated migration failed"
    engine = create_engine(env["DATABASE_URL"])
    assert {"users", "projects", "services", "health_results", "incidents", "integrations", "deployments",
            "notification_preferences", "notification_recipients", "notification_events", "notification_deliveries",
            "notification_attempts", "notification_counters"} <= set(inspect(engine).get_table_names())
    engine.dispose()


def test_notification_upgrade_preserves_existing_records(tmp_path):
    from app.database import Base
    from app.models import User
    from sqlalchemy.orm import Session
    database = tmp_path / "existing-schema.db"
    url = f"sqlite:///{database.as_posix()}"
    engine = create_engine(url)
    Base.metadata.create_all(engine, tables=[t for t in Base.metadata.sorted_tables if not t.name.startswith("notification_")])
    with Session(engine) as db:
        db.add(User(email="preserved@example.com", full_name="Preserved", password_hash="unchanged-hash"))
        db.commit()
    env = {**os.environ, "DATABASE_URL":url}
    for args in [("stamp", "0003_deployments"), ("upgrade", "head")]:
        result = subprocess.run([sys.executable, "-m", "alembic", *args],
            cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, "Isolated additive migration failed"
    with Session(engine) as db:
        assert db.query(User).one().password_hash == "unchanged-hash"
    assert "notification_deliveries" in inspect(engine).get_table_names()
    engine.dispose()


def test_notification_migration_postgresql_sql_compiles():
    env = {**os.environ, "DATABASE_URL":"postgresql+psycopg://unused:unused@localhost/unused"}
    result = subprocess.run([sys.executable,"-m","alembic","upgrade","0003_deployments:head","--sql"],
        cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, "Offline PostgreSQL notification migration failed"
    assert "CREATE TABLE notification_deliveries" in result.stdout
