from __future__ import annotations

from perpdex.adapters.stub import StubAdapter


class ParadexAdapter(StubAdapter):
    """Phase 1 placeholder using Paradex SDK integration path."""

    def __init__(self):
        super().__init__("paradex")
