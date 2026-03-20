"""Tests for Span."""

import time

from trace_agent.span import Span
from trace_agent.models import SpanKind


class TestSpan:
    def test_span_creation(self):
        span = Span("test-op", SpanKind.TOOL, trace_id="abc123")
        assert span.operation_name == "test-op"
        assert span.kind == SpanKind.TOOL
        assert span.trace_id == "abc123"
        assert span.parent_span_id is None
        assert span.status == "OK"
        assert span.end_time is None

    def test_span_finish(self):
        span = Span("op", SpanKind.LLM, trace_id="t1")
        time.sleep(0.01)
        span.finish()

        assert span.end_time is not None
        assert span.duration_ms is not None
        assert span.duration_ms >= 10  # at least 10ms

    def test_span_finish_idempotent(self):
        span = Span("op", SpanKind.LLM, trace_id="t1")
        span.finish()
        first_end = span.end_time
        first_dur = span.duration_ms
        span.finish()  # should be a no-op
        assert span.end_time == first_end
        assert span.duration_ms == first_dur

    def test_set_error(self):
        span = Span("op", SpanKind.TOOL, trace_id="t1")
        span.set_error(ValueError("bad input"))

        assert span.status == "ERROR"
        assert span.attributes["error.type"] == "ValueError"
        assert span.attributes["error.message"] == "bad input"
        assert len(span.events) == 1
        assert span.events[0]["name"] == "exception"

    def test_add_event(self):
        span = Span("op", SpanKind.AGENT, trace_id="t1")
        span.add_event("checkpoint", {"step": 1})

        assert len(span.events) == 1
        assert span.events[0]["name"] == "checkpoint"
        assert span.events[0]["attributes"]["step"] == 1
        assert "timestamp" in span.events[0]

    def test_parent_child(self):
        parent = Span("parent", SpanKind.CHAIN, trace_id="t1")
        child = Span("child", SpanKind.TOOL, trace_id="t1", parent_span_id=parent.span_id)
        parent.add_child(child)

        assert len(parent.children) == 1
        assert parent.children[0] is child
        assert child.parent_span_id == parent.span_id

    def test_to_data(self):
        span = Span("op", SpanKind.LLM, trace_id="t1")
        span.set_attribute("model", "gpt-4")
        span.finish()

        data = span.to_data()
        assert data.operation_name == "op"
        assert data.kind == "LLM"
        assert data.attributes["model"] == "gpt-4"
        assert data.duration_ms is not None

    def test_repr(self):
        span = Span("my-op", SpanKind.TOOL, trace_id="t1")
        r = repr(span)
        assert "my-op" in r
        assert "running" in r

        span.finish()
        r = repr(span)
        assert "ms" in r
