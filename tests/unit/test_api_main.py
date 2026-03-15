from __future__ import annotations

import pytest

from perpdex.api import main as api_main


@pytest.mark.asyncio
async def test__startup__runs_migrations(monkeypatch):
    called = {"count": 0}

    async def fake_run_migrations():
        called["count"] += 1

    monkeypatch.setattr(api_main, "run_migrations", fake_run_migrations)

    await api_main._startup()

    assert called["count"] == 1
