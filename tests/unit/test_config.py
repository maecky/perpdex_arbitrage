from __future__ import annotations

from perpdex.config import Settings, get_settings


def test__enabled_exchanges__normalizes_and_filters_empty_values():
    settings = Settings(EXCHANGES=" HyperLiquid, , EXTENDED, paradex  ")

    assert settings.enabled_exchanges == ["hyperliquid", "extended", "paradex"]


def test__get_settings__returns_cached_instance():
    get_settings.cache_clear()

    first = get_settings()
    second = get_settings()

    assert first is second

    get_settings.cache_clear()
