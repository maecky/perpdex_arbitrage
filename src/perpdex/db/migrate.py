from __future__ import annotations

from pathlib import Path

from sqlalchemy import text

from perpdex.db.session import get_engine


def _split_sql_statements(raw_sql: str) -> list[str]:
    statements: list[str] = []
    for chunk in raw_sql.split(";"):
        stmt = chunk.strip()
        if stmt:
            statements.append(stmt)
    return statements


async def run_migrations(migrations_dir: str = "migrations") -> None:
    engine = get_engine()
    base = Path(migrations_dir)
    if not base.exists():
        return

    files = sorted(base.glob("*.sql"))
    async with engine.begin() as conn:
        for file in files:
            raw_sql = file.read_text(encoding="utf-8")
            for statement in _split_sql_statements(raw_sql):
                await conn.execute(text(statement))
