"""Auto-instrumentation middleware for popular LLM client libraries.

Wraps OpenAI and Anthropic client methods so that every API call is
automatically captured as an LLM span in the active trace.
"""

from __future__ import annotations

import functools
import time
from typing import Any, Optional

from trace_agent.context import TraceContext
from trace_agent.models import SpanKind


def instrument_openai(tracer: Any, client: Any) -> Any:
    """Patch an OpenAI client instance to auto-trace chat completions.

    Usage::

        from openai import OpenAI
        client = OpenAI()
        instrument_openai(tracer, client)
        # Now every client.chat.completions.create(...) call is traced.
    """
    if not hasattr(client, "chat") or not hasattr(client.chat, "completions"):
        return client

    original_create = client.chat.completions.create

    @functools.wraps(original_create)
    def traced_create(*args: Any, **kwargs: Any) -> Any:
        model = kwargs.get("model", "unknown")
        op_name = f"openai.chat.completions.create[{model}]"
        attrs = {
            "llm.provider": "openai",
            "llm.model": model,
        }

        messages = kwargs.get("messages")
        if messages:
            attrs["llm.message_count"] = len(messages)

        # If there is no active trace, just call through
        if TraceContext.get_current_trace_id() is None:
            return original_create(*args, **kwargs)

        with tracer.start_span(op_name, kind=SpanKind.LLM, attributes=attrs) as span:
            try:
                result = original_create(*args, **kwargs)
                # Record token usage if available
                if hasattr(result, "usage") and result.usage:
                    span.set_attribute("llm.usage.prompt_tokens", result.usage.prompt_tokens)
                    span.set_attribute("llm.usage.completion_tokens", result.usage.completion_tokens)
                    span.set_attribute("llm.usage.total_tokens", result.usage.total_tokens)
                return result
            except Exception as exc:
                span.set_error(exc)
                raise

    client.chat.completions.create = traced_create
    return client


def instrument_anthropic(tracer: Any, client: Any) -> Any:
    """Patch an Anthropic client instance to auto-trace message creation.

    Usage::

        from anthropic import Anthropic
        client = Anthropic()
        instrument_anthropic(tracer, client)
        # Now every client.messages.create(...) call is traced.
    """
    if not hasattr(client, "messages"):
        return client

    original_create = client.messages.create

    @functools.wraps(original_create)
    def traced_create(*args: Any, **kwargs: Any) -> Any:
        model = kwargs.get("model", "unknown")
        op_name = f"anthropic.messages.create[{model}]"
        attrs = {
            "llm.provider": "anthropic",
            "llm.model": model,
        }

        messages = kwargs.get("messages")
        if messages:
            attrs["llm.message_count"] = len(messages)

        if TraceContext.get_current_trace_id() is None:
            return original_create(*args, **kwargs)

        with tracer.start_span(op_name, kind=SpanKind.LLM, attributes=attrs) as span:
            try:
                result = original_create(*args, **kwargs)
                if hasattr(result, "usage") and result.usage:
                    span.set_attribute("llm.usage.input_tokens", result.usage.input_tokens)
                    span.set_attribute("llm.usage.output_tokens", result.usage.output_tokens)
                return result
            except Exception as exc:
                span.set_error(exc)
                raise

    client.messages.create = traced_create
    return client
