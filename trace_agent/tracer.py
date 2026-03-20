"""AgentTracer — the primary entry-point for creating and managing traces."""

from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator, Optional

from trace_agent.context import TraceContext
from trace_agent.models import SpanKind, TraceData
from trace_agent.span import Span


class AgentTracer:
    """Creates and manages traces for a service.

    Usage::

        tracer = AgentTracer(service_name="my-agent")

        with tracer.start_trace("handle-request") as trace:
            with tracer.start_span("lookup", SpanKind.TOOL):
                ...

        tracer.export_console()
    """

    def __init__(self, service_name: str = "default") -> None:
        self.service_name = service_name
        self.traces: list[TraceData] = []
        self._active_spans: list[Span] = []
        self._current_root: Optional[Span] = None
        self._current_trace_id: Optional[str] = None

    # -- trace lifecycle -----------------------------------------------------

    @contextmanager
    def start_trace(self, operation_name: str) -> Generator[Span, None, None]:
        """Begin a new root trace.  Use as a context manager."""
        trace_id = TraceContext.new_trace_id()
        self._current_trace_id = trace_id
        token_tid = TraceContext.set_current_trace_id(trace_id)

        root_span = Span(
            operation_name=operation_name,
            kind=SpanKind.CHAIN,
            trace_id=trace_id,
        )
        self._current_root = root_span
        token_span = TraceContext.set_current_span(root_span)
        self._active_spans.append(root_span)

        try:
            yield root_span
        except BaseException as exc:
            root_span.set_error(exc)
            raise
        finally:
            root_span.finish()
            try:
                self._active_spans.remove(root_span)
            except ValueError:
                pass  # already removed

            trace_data = TraceData(
                trace_id=trace_id,
                service_name=self.service_name,
                root_operation=operation_name,
                start_time=root_span.start_time,
                end_time=root_span.end_time,
                duration_ms=root_span.duration_ms,
                spans=self._collect_spans(root_span),
            )
            self.traces.append(trace_data)

            # restore context
            TraceContext.set_current_span(token_span.old_value if hasattr(token_span, "old_value") else None)
            TraceContext.set_current_trace_id(token_tid.old_value if hasattr(token_tid, "old_value") else None)
            self._current_root = None
            self._current_trace_id = None

    # -- span lifecycle ------------------------------------------------------

    @contextmanager
    def start_span(
        self,
        operation_name: str,
        kind: SpanKind = SpanKind.CHAIN,
        attributes: Optional[dict[str, Any]] = None,
    ) -> Generator[Span, None, None]:
        """Start a child span under the current active span."""
        trace_id = TraceContext.get_current_trace_id()
        if trace_id is None:
            raise RuntimeError("start_span called outside of an active trace")

        parent = TraceContext.get_current_span()
        parent_id = parent.span_id if parent else None

        span = Span(
            operation_name=operation_name,
            kind=kind,
            trace_id=trace_id,
            parent_span_id=parent_id,
        )
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, v)

        if parent:
            parent.add_child(span)

        token = TraceContext.set_current_span(span)
        self._active_spans.append(span)

        try:
            yield span
        except BaseException as exc:
            span.set_error(exc)
            raise
        finally:
            span.finish()
            try:
                self._active_spans.remove(span)
            except ValueError:
                pass  # already removed
            TraceContext.set_current_span(parent)

    # -- helpers -------------------------------------------------------------

    def _collect_spans(self, root: Span) -> list:
        """Flatten the span tree into a list of SpanData, recursively collecting children."""
        result = [root.to_data()]
        for child in root.children:
            result.extend(self._collect_spans(child))
        return result

    # -- export shortcuts ----------------------------------------------------

    def export_console(self, trace_index: int = -1) -> None:
        """Print waterfall timeline to the console using Rich."""
        from trace_agent.exporters.console_exporter import ConsoleExporter

        if not self.traces:
            return
        exporter = ConsoleExporter()
        exporter.export(self.traces[trace_index])

    def export_json(self, path: str, trace_index: int = -1) -> None:
        """Export a trace to a JSON file."""
        from trace_agent.exporters.json_exporter import JsonExporter

        if not self.traces:
            return
        exporter = JsonExporter(path=path)
        exporter.export(self.traces[trace_index])

    def export_otlp(self, trace_index: int = -1) -> dict:
        """Export a trace as an OTLP-compatible dict."""
        from trace_agent.exporters.otlp_exporter import OtlpExporter

        if not self.traces:
            return {}
        exporter = OtlpExporter(service_name=self.service_name)
        return exporter.export(self.traces[trace_index])
