# trace-agent

Distributed tracing for multi-agent systems. Track tool calls, LLM API hops, agent-to-agent handoffs, and decision paths across agent swarms.

Produces **OpenTelemetry-compatible** trace data and visual waterfall timelines.

## Features

- **Automatic trace propagation** via Python `contextvars` — works across sync code and async tasks
- **Span kinds**: `AGENT`, `TOOL`, `LLM`, `CHAIN` for clear classification of operations
- **Decorators**: `@trace_tool`, `@trace_llm`, `@trace_agent`, `@trace_chain` auto-capture function args, return values, duration, and errors
- **Auto-instrumentation middleware** for OpenAI and Anthropic clients
- **Exporters**:
  - **JSON** — full trace data to file
  - **Console** — Rich waterfall timeline in the terminal
  - **OTLP** — OpenTelemetry-compatible JSON for any OTLP collector
- **Cross-boundary propagation** — inject/extract trace context for agent-to-agent handoffs

## Installation

```bash
pip install trace-agent

# With Rich console support
pip install trace-agent[rich]

# With all extras
pip install trace-agent[all]
```

## Quick Start

```python
from trace_agent import AgentTracer, trace_tool, trace_llm

tracer = AgentTracer(service_name="my-agent")

@trace_tool(tracer)
def search_web(query: str) -> str:
    return "results..."

@trace_llm(tracer)
def call_llm(prompt: str) -> str:
    return "response..."

with tracer.start_trace("user-request") as trace:
    result = search_web("weather tokyo")
    answer = call_llm(f"Based on {result}, answer the user")

tracer.export_console()   # prints waterfall timeline
tracer.export_json("trace.json")
```

## Exporters

### Console Waterfall

```python
tracer.export_console()
```

Outputs a tree-style waterfall with Rich, showing span kind, name, duration, and a proportional bar chart.

### JSON Export

```python
tracer.export_json("output.json")
```

### OTLP Export

```python
otlp_data = tracer.export_otlp()
# Send otlp_data to any OTLP-compatible backend via POST /v1/traces
```

## Auto-Instrumentation Middleware

```python
from trace_agent.middleware import instrument_openai, instrument_anthropic

# OpenAI
from openai import OpenAI
client = OpenAI()
instrument_openai(tracer, client)

# Anthropic
from anthropic import Anthropic
client = Anthropic()
instrument_anthropic(tracer, client)

# All subsequent API calls are automatically traced
with tracer.start_trace("chat"):
    response = client.chat.completions.create(
        model="gpt-4", messages=[{"role": "user", "content": "Hello"}]
    )
```

## Cross-Boundary Propagation

For agent-to-agent handoffs across processes or networks:

```python
from trace_agent.context import TraceContext

# Sending agent — inject context into a carrier
carrier = TraceContext.inject()
# Send carrier dict alongside your request...

# Receiving agent — extract and attach context
trace_id, parent_span_id = TraceContext.extract(carrier)
TraceContext.attach(trace_id)
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest
```

## License

MIT
