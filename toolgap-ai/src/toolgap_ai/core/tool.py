"""The runtime Tool wrapper: validated inputs around a plain Python callable."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

_TYPE_MAP: dict[str, type] = {
    "str": str,
    "int": int,
    "float": (int, float),  # type: ignore[dict-item]
    "bool": bool,
    "dict": dict,
    "list": list,
}


class ToolValidationError(ValueError):
    """Raised when arguments do not satisfy a tool's input schema."""


@dataclass
class Tool:
    """A named, schema-validated capability the agent can invoke."""

    name: str
    description: str
    input_schema: dict[str, str]
    func: Callable[..., Any]
    source: Literal["builtin", "generated"] = "builtin"

    def validate(self, args: dict[str, Any]) -> dict[str, Any]:
        cleaned: dict[str, Any] = {}
        for field, type_name in self.input_schema.items():
            if field not in args:
                raise ToolValidationError(f"Missing required argument '{field}' for tool '{self.name}'")
            expected = _TYPE_MAP.get(type_name, object)
            value = args[field]
            if not isinstance(value, expected):
                raise ToolValidationError(
                    f"Argument '{field}' for tool '{self.name}' must be of type {type_name}, "
                    f"got {type(value).__name__}"
                )
            cleaned[field] = value
        return cleaned

    def run(self, args: dict[str, Any]) -> Any:
        cleaned = self.validate(args)
        return self.func(**cleaned)
