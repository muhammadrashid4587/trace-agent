"""Rich console waterfall timeline exporter."""

from __future__ import annotations

from typing import Any

from trace_agent.exporters.base import BaseExporter
from trace_agent.models import SpanData, TraceData

# Colour mapping for span kinds
_KIND_COLOURS = {
    "AGENT": "bold magenta",
    "TOOL": "bold cyan",
    "LLM": "bold yellow",
    "CHAIN": "bold green",
}

_KIND_ICONS = {
    "AGENT": "[A]",
    "TOOL": "[T]",
    "LLM": "[L]",
    "CHAIN": "[C]",
}


class ConsoleExporter(BaseExporter):
    """Prints a waterfall timeline to the terminal using Rich."""

    def export(self, trace: TraceData) -> None:
        try:
            from rich.console import Console
            from rich.panel import Panel
            from rich.text import Text
            from rich.tree import Tree
        except ImportError:
            # Fallback to plain-text if Rich is not installed
            self._export_plain(trace)
            return

        console = Console()
        total_ms = trace.duration_ms or 0.0

        header = Text()
        header.append(f"Trace ", style="bold")
        header.append(f"{trace.trace_id[:12]}...", style="dim")
        header.append(f"  service={trace.service_name}", style="italic")
        header.append(f"  total={total_ms:.1f}ms", style="bold green")

        tree = Tree(header)

        if trace.spans:
            for span_data in trace.spans:
                self._add_span_to_tree(tree, span_data, total_ms)

        console.print(Panel(tree, title="[bold]Waterfall Timeline[/bold]", border_style="blue"))

    def _add_span_to_tree(self, parent_tree: Any, span: SpanData, total_ms: float) -> None:
        from rich.text import Text

        kind_str = span.kind if isinstance(span.kind, str) else span.kind.value
        colour = _KIND_COLOURS.get(kind_str, "white")
        icon = _KIND_ICONS.get(kind_str, "[?]")

        dur = span.duration_ms or 0.0
        pct = (dur / total_ms * 100) if total_ms > 0 else 0.0

        # Build a visual bar proportional to the span duration
        bar_width = max(1, int(pct / 2))  # scale 100% -> 50 chars
        bar = "\u2588" * bar_width

        label = Text()
        label.append(f"{icon} ", style=colour)
        label.append(f"{span.operation_name}", style=colour)
        label.append(f"  {dur:.1f}ms ", style="bold")
        label.append(f"({pct:.0f}%) ", style="dim")
        label.append(bar, style=colour)

        if span.status == "ERROR":
            label.append("  ERROR", style="bold red")

        branch = parent_tree.add(label)

        # Recurse into children
        for child in span.children:
            self._add_span_to_tree(branch, child, total_ms)

    # -- plain text fallback -------------------------------------------------

    def _export_plain(self, trace: TraceData) -> None:
        total_ms = trace.duration_ms or 0.0
        print(f"=== Trace {trace.trace_id[:12]}...  service={trace.service_name}  total={total_ms:.1f}ms ===")
        if trace.spans:
            for span_data in trace.spans:
                self._print_span_plain(span_data, total_ms, depth=0)
        print("=" * 60)

    def _print_span_plain(self, span: SpanData, total_ms: float, depth: int) -> None:
        kind_str = span.kind if isinstance(span.kind, str) else span.kind.value
        icon = _KIND_ICONS.get(kind_str, "[?]")
        dur = span.duration_ms or 0.0
        pct = (dur / total_ms * 100) if total_ms > 0 else 0.0
        indent = "  " * depth
        status = "  ERROR" if span.status == "ERROR" else ""
        print(f"{indent}{icon} {span.operation_name}  {dur:.1f}ms ({pct:.0f}%){status}")
        for child in span.children:
            self._print_span_plain(child, total_ms, depth + 1)
