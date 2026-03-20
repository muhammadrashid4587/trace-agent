"""trace-agent: Distributed tracing for multi-agent systems."""

__version__ = "0.1.0"

from trace_agent.tracer import AgentTracer
from trace_agent.span import Span
from trace_agent.context import TraceContext
from trace_agent.models import SpanKind, TraceData, SpanData
from trace_agent.decorators import trace_tool, trace_llm, trace_agent, trace_chain

__all__ = [
    "AgentTracer",
    "Span",
    "TraceContext",
    "SpanKind",
    "TraceData",
    "SpanData",
    "trace_tool",
    "trace_llm",
    "trace_agent",
    "trace_chain",
]
