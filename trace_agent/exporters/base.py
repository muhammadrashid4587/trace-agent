"""Abstract base exporter."""

from __future__ import annotations

import abc
from typing import Any

from trace_agent.models import TraceData


class BaseExporter(abc.ABC):
    """Interface that all exporters must implement."""

    @abc.abstractmethod
    def export(self, trace: TraceData) -> Any:
        """Export a single trace.

        The return type depends on the exporter — console exporters return
        None, JSON exporters return the file path, OTLP exporters return
        a dict.
        """
        ...
