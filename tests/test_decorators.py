"""Tests for tracing decorators."""

import pytest

from trace_agent.tracer import AgentTracer
from trace_agent.decorators import trace_tool, trace_llm, trace_agent, trace_chain
from trace_agent.models import SpanKind


class TestTraceDecorators:
    def test_trace_tool_captures_call(self):
        tracer = AgentTracer()

        @trace_tool(tracer)
        def search(query: str) -> str:
            return f"results for {query}"

        with tracer.start_trace("root") as root:
            result = search("hello")

        assert result == "results for hello"
        assert len(root.children) == 1

        child = root.children[0]
        assert child.kind == SpanKind.TOOL
        assert child.attributes["input.query"] == "'hello'"
        assert "results for hello" in child.attributes["output.result"]
        assert child.status == "OK"

    def test_trace_llm_captures_call(self):
        tracer = AgentTracer()

        @trace_llm(tracer)
        def call_model(prompt: str, temperature: float = 0.7) -> str:
            return "model output"

        with tracer.start_trace("root") as root:
            result = call_model("test prompt")

        assert result == "model output"
        child = root.children[0]
        assert child.kind == SpanKind.LLM
        assert child.attributes["input.prompt"] == "'test prompt'"
        assert child.attributes["input.temperature"] == "0.7"

    def test_trace_agent_decorator(self):
        tracer = AgentTracer()

        @trace_agent(tracer)
        def sub_agent(task: str) -> str:
            return f"done: {task}"

        with tracer.start_trace("root") as root:
            sub_agent("classify")

        assert root.children[0].kind == SpanKind.AGENT

    def test_trace_chain_decorator(self):
        tracer = AgentTracer()

        @trace_chain(tracer)
        def pipeline(data: list) -> list:
            return [x * 2 for x in data]

        with tracer.start_trace("root") as root:
            pipeline([1, 2, 3])

        assert root.children[0].kind == SpanKind.CHAIN

    def test_decorator_captures_error(self):
        tracer = AgentTracer()

        @trace_tool(tracer)
        def broken(x: int) -> int:
            raise RuntimeError("kaboom")

        with pytest.raises(RuntimeError, match="kaboom"):
            with tracer.start_trace("root") as root:
                broken(42)

        child = root.children[0]
        assert child.status == "ERROR"
        assert child.attributes["error.type"] == "RuntimeError"

    def test_custom_name(self):
        tracer = AgentTracer()

        @trace_tool(tracer, name="custom-search")
        def search(q: str) -> str:
            return "ok"

        with tracer.start_trace("root") as root:
            search("test")

        assert root.children[0].operation_name == "custom-search"

    def test_no_capture_args(self):
        tracer = AgentTracer()

        @trace_tool(tracer, capture_args=False)
        def secret_func(password: str) -> str:
            return "done"

        with tracer.start_trace("root") as root:
            secret_func("s3cret")

        child = root.children[0]
        assert "input.password" not in child.attributes

    def test_no_capture_result(self):
        tracer = AgentTracer()

        @trace_tool(tracer, capture_result=False)
        def func() -> str:
            return "sensitive"

        with tracer.start_trace("root") as root:
            func()

        child = root.children[0]
        assert "output.result" not in child.attributes

    def test_nested_decorated_functions(self):
        tracer = AgentTracer()

        @trace_tool(tracer)
        def tool_a() -> str:
            return "a"

        @trace_llm(tracer)
        def llm_call(prompt: str) -> str:
            return "response"

        with tracer.start_trace("root") as root:
            r1 = tool_a()
            r2 = llm_call(f"based on {r1}")

        assert len(root.children) == 2
        assert root.children[0].kind == SpanKind.TOOL
        assert root.children[1].kind == SpanKind.LLM
