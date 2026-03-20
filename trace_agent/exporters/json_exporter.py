"""Export traces as JSON files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from trace_agent.exporters.base import BaseExporter
from trace_agent.models import TraceData


class JsonExporter(BaseExporter):
    """Writes a trace to a JSON file."""

    def __init__(self, path: str = "trace.json", indent: int = 2) -> None:
        self.path = path
        self.indent = indent

    def export(self, trace: TraceData) -> str:
        """Write *trace* to ``self.path`` and return the absolute path."""
        data = trace.model_dump(mode="json")
        out = Path(self.path)
        out.write_text(json.dumps(data, indent=self.indent, default=str), encoding="utf-8")
        return str(out.resolve())
