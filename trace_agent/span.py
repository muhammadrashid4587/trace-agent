"""Span — tracks a single operation within a trace."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from trace_agent.models import SpanData, SpanKind


class Span:
    """Represents a single timed operation inside a trace.

    Spans can be nested to form a tree of operations via parent/child
    relationships.
    """

    def __init__(
        self,
        operation_name: str,
        kind: SpanKind,
        trace_id: str,
        parent_span_id: Optional[str] = None,
    ) -> None:
        self.span_id: str = uuid.uuid4().hex[:16]
        self.trace_id: str = trace_id
        self.parent_span_id: Optional[str] = parent_span_id
        self.operation_name: str = operation_name
        self.kind: SpanKind = kind

        self.start_time: datetime = datetime.now(timezone.utc)
        self.end_time: Optional[datetime] = None
        self._start_mono: float = time.monotonic()
        self._end_mono: Optional[float] = None

        self.duration_ms: Optional[float] = None
        self.status: str = "OK"
        self.attributes: dict[str, Any] = {}
        self.events: list[dict[str, Any]] = []
        self.children: list[Span] = []

    # -- lifecycle -----------------------------------------------------------

    def finish(self) -> None:
        """Mark the span as finished and compute duration."""
        if self.end_time is not None:
            return  # already finished
        self._end_mono = time.monotonic()
        self.end_time = datetime.now(timezone.utc)
        self.duration_ms = round((self._end_mono - self._start_mono) * 1000, 3)

    def set_error(self, error: BaseException) -> None:
        """Record an error on this span."""
        self.status = "ERROR"
        self.attributes["error.type"] = type(error).__name__
        self.attributes["error.message"] = str(error)
        self.add_event("exception", {"exception.type": type(error).__name__, "exception.message": str(error)})

    # -- attributes & events -------------------------------------------------

    def set_attribute(self, key: str, value: Any) -> None:
        self.attributes[key] = value

    def add_event(self, name: str, attributes: Optional[dict[str, Any]] = None) -> None:
        self.events.append(
            {
                "name": name,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "attributes": attributes or {},
            }
        )

    # -- child management ----------------------------------------------------

    def add_child(self, child: Span) -> None:
        self.children.append(child)

    # -- serialisation -------------------------------------------------------

    def to_data(self) -> SpanData:
        """Convert to a serialisable Pydantic model (recursively)."""
        return SpanData(
            trace_id=self.trace_id,
            span_id=self.span_id,
            parent_span_id=self.parent_span_id,
            operation_name=self.operation_name,
            kind=self.kind,
            start_time=self.start_time,
            end_time=self.end_time,
            duration_ms=self.duration_ms,
            status=self.status,
            attributes=self.attributes,
            events=self.events,
            children=[c.to_data() for c in self.children],
        )

    def __repr__(self) -> str:
        dur = f"{self.duration_ms:.1f}ms" if self.duration_ms is not None else "running"
        return f"<Span {self.operation_name!r} kind={self.kind.value} {dur}>"
