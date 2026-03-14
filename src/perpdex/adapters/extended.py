from __future__ import annotations

from perpdex.adapters.stub import StubAdapter


class ExtendedAdapter(StubAdapter):
    """Phase 1 placeholder using Extended SDK integration path."""

    def __init__(self):
        super().__init__("extended")
