from __future__ import annotations

from perpdex.adapters.stub import StubAdapter


class NadoAdapter(StubAdapter):
    """Phase 1 placeholder using Nado SDK integration path (prefer API v2)."""

    def __init__(self):
        super().__init__("nado")
