from __future__ import annotations

from perpdex.adapters.stub import StubAdapter


class VariationalAdapter(StubAdapter):
    """Phase 1 placeholder using Variational API-doc implementation path."""

    def __init__(self):
        super().__init__("variational")
