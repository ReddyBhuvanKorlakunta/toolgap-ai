"""Typed domain models shared across the ToolGap AI service."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

ProposalStatus = Literal["pending", "approved", "rejected"]
ResultStatus = Literal["completed", "approval_required", "error"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return str(uuid.uuid4())


class ToolResult(BaseModel):
    """The response returned to a caller for any /ask, approve, or retry action."""

    status: ResultStatus
    message: str
    data: Any | None = None
    tool_name: str | None = None
    proposal_id: str | None = None


class ToolInfo(BaseModel):
    """Public description of a registered tool."""

    name: str
    description: str
    input_schema: dict[str, str]
    source: Literal["builtin", "generated"]


class ToolProposal(BaseModel):
    """A candidate tool generated in response to a detected capability gap."""

    id: str = Field(default_factory=_new_id)
    request: str
    tool_name: str
    description: str
    input_schema: dict[str, str]
    output_description: str
    code: str
    tests_code: str
    args: dict[str, Any] = Field(default_factory=dict)
    security_findings: list[str] = Field(default_factory=list)
    test_output: list[str] = Field(default_factory=list)
    status: ProposalStatus = "pending"
    created_at: str = Field(default_factory=_now)

    @property
    def is_safe(self) -> bool:
        return len(self.security_findings) == 0

    @property
    def tests_passed(self) -> bool:
        return len(self.test_output) > 0 and all(
            line.startswith("PASS") for line in self.test_output
        )


class AuditEvent(BaseModel):
    """An immutable record of a lifecycle action, for the audit trail."""

    id: str = Field(default_factory=_new_id)
    event_type: str
    proposal_id: str | None = None
    tool_name: str | None = None
    message: str
    created_at: str = Field(default_factory=_now)
