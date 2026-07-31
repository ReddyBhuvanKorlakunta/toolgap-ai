"""Provider abstraction for (eventually) swapping in a real LLM for planning
and code generation. The default deterministic planner/recipes do not use
this at all -- it exists as the documented seam for Step 15 of the build
guide (wiring up Ollama) without requiring any external accounts or network
access for the core lifecycle to work today.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Minimal interface a model provider must implement."""

    @abstractmethod
    def generate(self, prompt: str) -> str:
        """Return a text completion for `prompt`."""


class DeterministicProvider(LLMProvider):
    """No-op provider used when TOOLGAP_PROVIDER=deterministic (the default)."""

    def generate(self, prompt: str) -> str:
        raise NotImplementedError(
            "DeterministicProvider does not call a model; ToolGap AI uses "
            "core.planner.Planner and core.recipes for deterministic behavior."
        )
