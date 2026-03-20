"""Tests for exporters."""

import json
import os
import tempfile

import pytest

from trace_agent.tracer import AgentTracer
from trace_agent.models import SpanKind


class TestJsonExporter:
    def test_export_json_creates_file(self):
        tracer = AgentTracer(service_name="json-test")
        with tracer.start_trace("root"):
            with tracer.start_span("child", SpanKind.TOOL):
                pass

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name

        try:
            tracer.export_json(path)
            assert os.path.exists(path)

            with open(path) as fh:
                data = json.load(fh)

            assert data["service_name"] == "json-test"
            assert data["root_operation"] == "root"
            assert len(data["spans"]) >= 1
        finally:
            os.unlink(path)

    def test_export_json_contains_children(self):
        tracer = AgentTracer()
        with tracer.start_trace("root"):
            with tracer.start_span("a", SpanKind.TOOL):
                pass
            with tracer.start_span("b", SpanKind.LLM):
                pass

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name

        try:
            tracer.export_json(path)
            with open(path) as fh:
                data = json.load(fh)

            root_span = data["spans"][0]
            child_names = [c["operation_name"] for c in root_span["children"]]
            assert "a" in child_names
            assert "b" in child_names
        finally:
            os.unlink(path)


class TestOtlpExporter:
    def test_otlp_structure(self):
        tracer = AgentTracer(service_name="otlp-test")
        with tracer.start_trace("root"):
            with tracer.start_span("llm-call", SpanKind.LLM):
                pass

        otlp = tracer.export_otlp()

        assert "resourceSpans" in otlp
        rs = otlp["resourceSpans"][0]
        assert "resource" in rs
        assert "scopeSpans" in rs

        scope_spans = rs["scopeSpans"][0]
        assert scope_spans["scope"]["name"] == "trace-agent"
        spans = scope_spans["spans"]
        assert len(spans) >= 2  # root + child

        # Verify span fields
        for s in spans:
            assert "traceId" in s
            assert "spanId" in s
            assert "name" in s
            assert "startTimeUnixNano" in s
            assert "endTimeUnixNano" in s
            assert "status" in s

    def test_otlp_error_status(self):
        tracer = AgentTracer()
        with pytest.raises(ValueError):
            with tracer.start_trace("root"):
                with tracer.start_span("fail", SpanKind.TOOL):
                    raise ValueError("oops")

        otlp = tracer.export_otlp()
        spans = otlp["resourceSpans"][0]["scopeSpans"][0]["spans"]
        error_spans = [s for s in spans if s["status"]["code"] == 2]
        assert len(error_spans) >= 1


class TestConsoleExporter:
    def test_console_export_does_not_crash(self, capsys):
        tracer = AgentTracer(service_name="console-test")
        with tracer.start_trace("root"):
            with tracer.start_span("tool-call", SpanKind.TOOL):
                pass
            with tracer.start_span("llm-call", SpanKind.LLM):
                pass

        # Should not raise — uses Rich if available, plain text otherwise
        tracer.export_console()
