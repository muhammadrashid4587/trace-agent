"""Decorators for automatic tracing of functions."""

from __future__ import annotations

import functools
import inspect
from typing import Any, Callable, Optional, TypeVar, overload

from trace_agent.models import SpanKind

F = TypeVar("F", bound=Callable[..., Any])


def _make_decorator(
    tracer: Any,
    kind: SpanKind,
    name: Optional[str] = None,
    capture_args: bool = True,
    capture_result: bool = True,
) -> Callable[[F], F]:
    """Internal factory that builds tracing decorators."""

    def decorator(fn: F) -> F:
        op_name = name or fn.__qualname__

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            attrs: dict[str, Any] = {}
            if capture_args:
                sig = inspect.signature(fn)
                bound = sig.bind(*args, **kwargs)
                bound.apply_defaults()
                for param_name, value in bound.arguments.items():
                    attrs[f"input.{param_name}"] = _safe_repr(value)

            with tracer.start_span(op_name, kind=kind, attributes=attrs) as span:
                result = fn(*args, **kwargs)
                if capture_result:
                    span.set_attribute("output.result", _safe_repr(result))
                return result

        @functools.wraps(fn)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            attrs: dict[str, Any] = {}
            if capture_args:
                sig = inspect.signature(fn)
                bound = sig.bind(*args, **kwargs)
                bound.apply_defaults()
                for param_name, value in bound.arguments.items():
                    attrs[f"input.{param_name}"] = _safe_repr(value)

            with tracer.start_span(op_name, kind=kind, attributes=attrs) as span:
                result = await fn(*args, **kwargs)
                if capture_result:
                    span.set_attribute("output.result", _safe_repr(result))
                return result

        if inspect.iscoroutinefunction(fn):
            return async_wrapper  # type: ignore[return-value]
        return wrapper  # type: ignore[return-value]

    return decorator


def _safe_repr(value: Any, max_len: int = 500) -> str:
    """Create a safe string representation, truncating if necessary."""
    try:
        r = repr(value)
    except Exception:
        r = "<unrepresentable>"
    if len(r) > max_len:
        r = r[: max_len - 3] + "..."
    return r


# -- public decorator factories ----------------------------------------------


def trace_tool(
    tracer: Any,
    name: Optional[str] = None,
    capture_args: bool = True,
    capture_result: bool = True,
) -> Callable[[F], F]:
    """Decorator that wraps a function as a TOOL span.

    Usage::

        @trace_tool(tracer)
        def search_web(query: str) -> str:
            ...
    """
    return _make_decorator(tracer, SpanKind.TOOL, name, capture_args, capture_result)


def trace_llm(
    tracer: Any,
    name: Optional[str] = None,
    capture_args: bool = True,
    capture_result: bool = True,
) -> Callable[[F], F]:
    """Decorator that wraps a function as an LLM span."""
    return _make_decorator(tracer, SpanKind.LLM, name, capture_args, capture_result)


def trace_agent(
    tracer: Any,
    name: Optional[str] = None,
    capture_args: bool = True,
    capture_result: bool = True,
) -> Callable[[F], F]:
    """Decorator that wraps a function as an AGENT span."""
    return _make_decorator(tracer, SpanKind.AGENT, name, capture_args, capture_result)


def trace_chain(
    tracer: Any,
    name: Optional[str] = None,
    capture_args: bool = True,
    capture_result: bool = True,
) -> Callable[[F], F]:
    """Decorator that wraps a function as a CHAIN span."""
    return _make_decorator(tracer, SpanKind.CHAIN, name, capture_args, capture_result)
