from __future__ import annotations

import pytest

from perpdex.ingestor import main as ingestor_main


@pytest.mark.asyncio
async def test__main__runs_migrations_and_service(monkeypatch):
    calls: list[str] = []
    settings = object()

    class FakeService:
        def __init__(self, configured_settings):
            assert configured_settings is settings
            calls.append("service_init")

        async def run_forever(self):
            calls.append("run_forever")

    async def fake_run_migrations():
        calls.append("migrate")

    monkeypatch.setattr(ingestor_main, "get_settings", lambda: settings)
    monkeypatch.setattr(ingestor_main, "run_migrations", fake_run_migrations)
    monkeypatch.setattr(ingestor_main, "IngestionService", FakeService)

    await ingestor_main._main()

    assert calls == ["migrate", "service_init", "run_forever"]
