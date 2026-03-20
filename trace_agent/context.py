"""TraceContext — propagates trace IDs across agent boundaries using contextvars."""

from __future__ import annotations

import contextvars
import uuid
from typing import Optional

from trace_agent.span import Span

# Module-level context variables — these propagate automatically through async
# code and threads that copy context.
_current_trace_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "trace_id", default=None
)
_current_span: contextvars.ContextVar[Optional[Span]] = contextvars.ContextVar(
    "current_span", default=None
)


class TraceContext:
    """Manages the ambient trace/span context for automatic propagation.

    Supports serialisation to/from a carrier dict so trace context can be
    sent across process or network boundaries (agent-to-agent handoff).
    """

    @staticmethod
    def get_current_trace_id() -> Optional[str]:
        return _current_trace_id.get()

    @staticmethod
    def set_current_trace_id(trace_id: str) -> contextvars.Token[Optional[str]]:
        return _current_trace_id.set(trace_id)

    @staticmethod
    def get_current_span() -> Optional[Span]:
        return _current_span.get()

    @staticmethod
    def set_current_span(span: Optional[Span]) -> contextvars.Token[Optional[Span]]:
        return _current_span.set(span)

    @staticmethod
    def new_trace_id() -> str:
        return uuid.uuid4().hex

    # -- cross-boundary propagation ------------------------------------------

    @staticmethod
    def inject(carrier: Optional[dict] = None) -> dict:
        """Inject the current trace context into a carrier dict.

        Use this when making agent-to-agent calls to propagate the trace.
        """
        carrier = carrier if carrier is not None else {}
        trace_id = _current_trace_id.get()
        span = _current_span.get()
        if trace_id:
            carrier["trace_id"] = trace_id
        if span:
            carrier["parent_span_id"] = span.span_id
        return carrier

    @staticmethod
    def extract(carrier: dict) -> tuple[Optional[str], Optional[str]]:
        """Extract trace context from a carrier dict.

        Returns (trace_id, parent_span_id).
        """
        return carrier.get("trace_id"), carrier.get("parent_span_id")

    @staticmethod
    def attach(trace_id: str, parent_span_id: Optional[str] = None) -> None:
        """Attach an extracted trace context to the current context.

        Call this at the receiving end of an agent-to-agent handoff.
        """
        _current_trace_id.set(trace_id)
        # parent_span_id is handled by the tracer when creating the next span
