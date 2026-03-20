"""Pydantic models for trace data."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class SpanKind(str, enum.Enum):
    """Classification of span operations."""

    AGENT = "AGENT"
    TOOL = "TOOL"
    LLM = "LLM"
    CHAIN = "CHAIN"


class SpanData(BaseModel):
    """Serialisable representation of a single span."""

    trace_id: str
    span_id: str
    parent_span_id: Optional[str] = None
    operation_name: str
    kind: SpanKind
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    status: str = "OK"
    attributes: dict[str, Any] = Field(default_factory=dict)
    events: list[dict[str, Any]] = Field(default_factory=list)
    children: list[SpanData] = Field(default_factory=list)

    model_config = {"use_enum_values": True}


class TraceData(BaseModel):
    """Serialisable representation of a complete trace."""

    trace_id: str
    service_name: str
    root_operation: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    spans: list[SpanData] = Field(default_factory=list)

    model_config = {"use_enum_values": True}
