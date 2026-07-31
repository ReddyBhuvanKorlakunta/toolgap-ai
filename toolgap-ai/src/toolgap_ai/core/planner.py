"""Deterministic intent planner.

Maps a natural-language request to either (a) a known tool + extracted
arguments, or (b) a detected capability gap that has a matching recipe.
Being deterministic (rather than an LLM call) keeps the whole lifecycle
testable offline with zero external accounts; `llm.ollama.OllamaProvider`
is the seam for swapping in real model-based planning later.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from toolgap_ai.core.registry import ToolRegistry

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MATH_RE = re.compile(r"[0-9()+\-*/%.\s]*[+\-*/%][0-9()+\-*/%.\s]*")


@dataclass
class Plan:
    """A request that maps to a tool already present in the registry."""

    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class CapabilityGap:
    """A request that maps to a capability with no registered tool yet."""

    capability: str
    args: dict[str, Any] = field(default_factory=dict)


class UnknownRequest(Exception):
    """Raised when the planner cannot map a request to any known capability."""


class Planner:
    """Deterministic keyword/pattern based planner."""

    def plan(self, request: str, registry: ToolRegistry) -> Plan | CapabilityGap:
        capability, args = self._detect(request)
        if registry.has(capability):
            return Plan(tool_name=capability, args=args)
        return CapabilityGap(capability=capability, args=args)

    def _detect(self, request: str) -> tuple[str, dict[str, Any]]:
        dates = _DATE_RE.findall(request)
        if len(dates) >= 2:
            return "date_difference", {"start_date": dates[0], "end_date": dates[1]}

        lowered = request.lower()
        if "count words" in lowered or "word count" in lowered:
            text = self._after_colon_or_prefix(request, ["count words", "word count"])
            return "text_stats", {"text": text}

        if "format json" in lowered or "pretty print json" in lowered or self._looks_like_json(request):
            text = self._extract_json_blob(request)
            return "json_formatter", {"text": text}

        if any(op in request for op in ("+", "-", "*", "/", "%")) and any(c.isdigit() for c in request):
            match = _MATH_RE.search(request)
            expression = match.group(0).strip() if match else request.strip()
            return "calculator", {"expression": expression}

        raise UnknownRequest(f"No known capability matches request: {request!r}")

    @staticmethod
    def _after_colon_or_prefix(request: str, prefixes: list[str]) -> str:
        if ":" in request:
            return request.split(":", 1)[1].strip()
        lowered = request.lower()
        for prefix in prefixes:
            idx = lowered.find(prefix)
            if idx != -1:
                return request[idx + len(prefix) :].strip()
        return request.strip()

    @staticmethod
    def _looks_like_json(request: str) -> bool:
        stripped = request.strip()
        return stripped.startswith("{") or stripped.startswith("[")

    @staticmethod
    def _extract_json_blob(request: str) -> str:
        start = None
        for i, ch in enumerate(request):
            if ch in "{[":
                start = i
                break
        if start is None:
            return request.strip()
        end = max(request.rfind("}"), request.rfind("]"))
        if end == -1 or end < start:
            return request[start:].strip()
        return request[start : end + 1].strip()
