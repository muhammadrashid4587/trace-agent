"""Tests for AgentTracer."""

import pytest

from trace_agent.tracer import AgentTracer
from trace_agent.models import SpanKind


class TestAgentTracer:
    def test_start_trace_creates_trace_data(self):
        tracer = AgentTracer(service_name="test-svc")
        with tracer.start_trace("root-op") as root:
            pass

        assert len(tracer.traces) == 1
        td = tracer.traces[0]
        assert td.service_name == "test-svc"
        assert td.root_operation == "root-op"
        assert td.duration_ms is not None
        assert td.duration_ms >= 0

    def test_nested_spans(self):
        tracer = AgentTracer()
        with tracer.start_trace("root") as root:
            with tracer.start_span("child-1", SpanKind.TOOL) as c1:
                with tracer.start_span("grandchild", SpanKind.LLM) as gc:
                    pass
            with tracer.start_span("child-2", SpanKind.AGENT) as c2:
                pass

        # root should have two children
        assert len(root.children) == 2
        assert root.children[0].operation_name == "child-1"
        assert root.children[1].operation_name == "child-2"
        # child-1 should have one grandchild
        assert len(root.children[0].children) == 1
        assert root.children[0].children[0].operation_name == "grandchild"

    def test_span_attributes(self):
        tracer = AgentTracer()
        with tracer.start_trace("root"):
            with tracer.start_span("op", attributes={"key": "value"}) as span:
                span.set_attribute("extra", 42)

        assert span.attributes["key"] == "value"
        assert span.attributes["extra"] == 42

    def test_error_captured_on_span(self):
        tracer = AgentTracer()
        with pytest.raises(ValueError, match="boom"):
            with tracer.start_trace("root") as root:
                with tracer.start_span("fail", SpanKind.TOOL) as span:
                    raise ValueError("boom")

        assert span.status == "ERROR"
        assert span.attributes["error.type"] == "ValueError"
        assert span.attributes["error.message"] == "boom"

    def test_error_captured_on_root(self):
        tracer = AgentTracer()
        with pytest.raises(RuntimeError):
            with tracer.start_trace("root") as root:
                raise RuntimeError("crash")

        assert root.status == "ERROR"
        # trace should still be recorded
        assert len(tracer.traces) == 1

    def test_start_span_outside_trace_raises(self):
        tracer = AgentTracer()
        with pytest.raises(RuntimeError, match="outside of an active trace"):
            with tracer.start_span("orphan"):
                pass

    def test_multiple_traces(self):
        tracer = AgentTracer()
        with tracer.start_trace("t1"):
            pass
        with tracer.start_trace("t2"):
            pass

        assert len(tracer.traces) == 2
        assert tracer.traces[0].root_operation == "t1"
        assert tracer.traces[1].root_operation == "t2"
