from __future__ import annotations

from perpdex.adapters.stub import StubAdapter


class EdgeXAdapter(StubAdapter):
    """Phase 1 placeholder using EdgeX SDK integration path."""

    def __init__(self):
        super().__init__("edgex")
