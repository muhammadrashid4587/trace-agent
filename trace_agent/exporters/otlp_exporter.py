"""OpenTelemetry-compatible OTLP JSON exporter.

Produces a dict following the OTLP/JSON Trace data model so the output
can be sent directly to any OTLP-compatible collector.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from trace_agent.exporters.base import BaseExporter
from trace_agent.models import SpanData, TraceData

# Mapping from our SpanKind to the OTLP SpanKind int values
_OTLP_SPAN_KIND = {
    "AGENT": 1,   # SPAN_KIND_INTERNAL
    "TOOL": 1,    # SPAN_KIND_INTERNAL
    "LLM": 3,     # SPAN_KIND_CLIENT
    "CHAIN": 1,   # SPAN_KIND_INTERNAL
}

_OTLP_STATUS_CODE = {
    "OK": 1,      # STATUS_CODE_OK
    "ERROR": 2,   # STATUS_CODE_ERROR
}


def _dt_to_nanos(dt: Optional[datetime]) -> int:
    """Convert a datetime to epoch nanoseconds (OTLP time format)."""
    if dt is None:
        return 0
    return int(dt.timestamp() * 1_000_000_000)


def _to_otlp_attributes(attrs: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert a flat dict to the OTLP KeyValue list format."""
    result = []
    for key, value in attrs.items():
        if isinstance(value, bool):
            result.append({"key": key, "value": {"boolValue": value}})
        elif isinstance(value, int):
            result.append({"key": key, "value": {"intValue": str(value)}})
        elif isinstance(value, float):
            result.append({"key": key, "value": {"intValue": str(int(value))}})
        else:
            result.append({"key": key, "value": {"stringValue": str(value)}})
    return result


class OtlpExporter(BaseExporter):
    """Exports traces in the OTLP/JSON format.

    The output dict follows the ``ExportTraceServiceRequest`` structure
    and can be POSTed to ``/v1/traces`` on any OTLP-compatible backend.
    """

    def __init__(self, service_name: str = "default") -> None:
        self.service_name = service_name

    def export(self, trace: TraceData) -> dict[str, Any]:
        """Convert *trace* to an OTLP-compatible dict."""
        otlp_spans: list[dict[str, Any]] = []
        for span_data in trace.spans:
            self._flatten_spans(span_data, otlp_spans)

        resource = {
            "attributes": _to_otlp_attributes(
                {
                    "service.name": self.service_name,
                    "telemetry.sdk.name": "trace-agent",
                    "telemetry.sdk.version": "0.1.0",
                }
            )
        }

        scope_spans = {
            "scope": {
                "name": "trace-agent",
                "version": "0.1.0",
            },
            "spans": otlp_spans,
        }

        return {
            "resourceSpans": [
                {
                    "resource": resource,
                    "scopeSpans": [scope_spans],
                }
            ]
        }

    def export_to_file(self, trace: TraceData, path: str) -> str:
        """Export to OTLP JSON and write to a file."""
        data = self.export(trace)
        out = Path(path)
        out.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return str(out.resolve())

    # -- internal helpers ----------------------------------------------------

    def _flatten_spans(self, span: SpanData, result: list[dict[str, Any]]) -> None:
        """Recursively flatten the span tree into a list of OTLP spans."""
        kind_str = span.kind if isinstance(span.kind, str) else span.kind.value

        otlp_events = []
        for event in span.events:
            otlp_events.append(
                {
                    "timeUnixNano": str(
                        int(
                            datetime.fromisoformat(event["timestamp"]).timestamp()
                            * 1_000_000_000
                        )
                    ),
                    "name": event["name"],
                    "attributes": _to_otlp_attributes(event.get("attributes", {})),
                }
            )

        otlp_span: dict[str, Any] = {
            "traceId": span.trace_id,
            "spanId": span.span_id,
            "name": span.operation_name,
            "kind": _OTLP_SPAN_KIND.get(kind_str, 1),
            "startTimeUnixNano": str(_dt_to_nanos(span.start_time)),
            "endTimeUnixNano": str(_dt_to_nanos(span.end_time)),
            "attributes": _to_otlp_attributes(
                {**span.attributes, "span.kind.label": kind_str}
            ),
            "status": {
                "code": _OTLP_STATUS_CODE.get(span.status, 0),
                "message": "" if span.status == "OK" else span.status,
            },
            "events": otlp_events,
        }
        if span.parent_span_id:
            otlp_span["parentSpanId"] = span.parent_span_id

        result.append(otlp_span)

        for child in span.children:
            self._flatten_spans(child, result)
