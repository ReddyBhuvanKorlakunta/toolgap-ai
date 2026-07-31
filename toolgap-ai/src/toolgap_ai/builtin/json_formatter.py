"""A builtin tool that pretty-prints a JSON string."""

from __future__ import annotations

import json


def json_formatter(text: str) -> str:
    """Parse `text` as JSON and return it re-serialized with 2-space indentation."""
    parsed = json.loads(text)
    return json.dumps(parsed, indent=2, sort_keys=True)
