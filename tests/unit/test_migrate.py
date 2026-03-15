from __future__ import annotations

from pathlib import Path

import pytest

from perpdex.db import migrate


class FakeConnection:
    def __init__(self):
        self.statements: list[str] = []

    async def execute(self, statement):
        self.statements.append(str(statement))


class FakeBeginContext:
    def __init__(self, conn: FakeConnection):
        self.conn = conn

    async def __aenter__(self) -> FakeConnection:
        return self.conn

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None


class FakeEngine:
    def __init__(self):
        self.conn = FakeConnection()

    def begin(self) -> FakeBeginContext:
        return FakeBeginContext(self.conn)


def test__split_sql_statements__strips_empty_chunks():
    raw_sql = "SELECT 1; \n\n ; SELECT 2 ;"

    assert migrate._split_sql_statements(raw_sql) == ["SELECT 1", "SELECT 2"]


@pytest.mark.asyncio
async def test__run_migrations__executes_sorted_sql_files(monkeypatch, tmp_path: Path):
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    (migrations_dir / "002_second.sql").write_text("SELECT 2; SELECT 3;", encoding="utf-8")
    (migrations_dir / "001_first.sql").write_text("SELECT 1;", encoding="utf-8")
    engine = FakeEngine()
    monkeypatch.setattr(migrate, "get_engine", lambda: engine)

    await migrate.run_migrations(str(migrations_dir))

    assert engine.conn.statements == ["SELECT 1", "SELECT 2", "SELECT 3"]


@pytest.mark.asyncio
async def test__run_migrations__returns_when_directory_missing(monkeypatch, tmp_path: Path):
    class UnexpectedBegin:
        def begin(self):
            raise AssertionError("begin should not be called when migrations directory is missing")

    engine = UnexpectedBegin()
    monkeypatch.setattr(migrate, "get_engine", lambda: engine)

    await migrate.run_migrations(str(tmp_path / "missing"))

    assert engine is not None
