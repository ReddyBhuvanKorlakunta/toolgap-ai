"""In-memory registry of tools the agent currently knows how to use."""

from __future__ import annotations

from toolgap_ai.core.tool import Tool
from toolgap_ai.models.domain import ToolInfo


class ToolRegistry:
    """Holds the set of tools available for planning and execution."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def has(self, name: str) -> bool:
        return name in self._tools

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered")
        return self._tools[name]

    def list_tools(self) -> list[ToolInfo]:
        return [
            ToolInfo(
                name=t.name,
                description=t.description,
                input_schema=t.input_schema,
                source=t.source,
            )
            for t in sorted(self._tools.values(), key=lambda t: t.name)
        ]

    def names(self) -> list[str]:
        return sorted(self._tools.keys())
