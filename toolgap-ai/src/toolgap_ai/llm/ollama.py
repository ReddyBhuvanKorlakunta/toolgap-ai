"""Optional local Ollama provider.

Not wired into the planner by default. Requires `ollama serve` running
locally (see docs/BUILD_FROM_SCRATCH.md Step 15) -- no external accounts or
cloud API keys are needed, everything runs on localhost.
"""

from __future__ import annotations

import httpx

from toolgap_ai.llm.base import LLMProvider


class OllamaProvider(LLMProvider):
    """Talks to a local Ollama server's /api/generate endpoint."""

    def __init__(self, model: str, base_url: str = "http://127.0.0.1:11434", timeout: float = 30.0) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(self, prompt: str) -> str:
        response = httpx.post(
            f"{self.base_url}/api/generate",
            json={"model": self.model, "prompt": prompt, "stream": False},
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload = response.json()
        return str(payload.get("response", ""))
