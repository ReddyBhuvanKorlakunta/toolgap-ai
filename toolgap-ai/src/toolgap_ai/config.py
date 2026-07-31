"""Environment-based configuration for ToolGap AI."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Runtime configuration, sourced from environment variables."""

    provider: str = "deterministic"
    ollama_model: str = "llama3.2:3b"
    ollama_url: str = "http://127.0.0.1:11434"
    data_dir: str = ".toolgap"
    db_filename: str = "toolgap.db"
    tools_dirname: str = "tools"

    @property
    def db_path(self) -> str:
        return os.path.join(self.data_dir, self.db_filename)

    @property
    def tools_dir(self) -> str:
        return os.path.join(self.data_dir, self.tools_dirname)


def get_settings() -> Settings:
    """Read current environment variables into a fresh Settings instance."""
    return Settings(
        provider=os.environ.get("TOOLGAP_PROVIDER", "deterministic"),
        ollama_model=os.environ.get("TOOLGAP_OLLAMA_MODEL", "llama3.2:3b"),
        ollama_url=os.environ.get("TOOLGAP_OLLAMA_URL", "http://127.0.0.1:11434"),
        data_dir=os.environ.get("TOOLGAP_DATA_DIR", ".toolgap"),
        db_filename=os.environ.get("TOOLGAP_DB_FILENAME", "toolgap.db"),
        tools_dirname=os.environ.get("TOOLGAP_TOOLS_DIRNAME", "tools"),
    )
