"""Core data models used across ScopePlane."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utc_now() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class APIModel(BaseModel):
    """Base model that tolerates extra keys from LLM output."""

    model_config = ConfigDict(extra="ignore")


class StrictModel(BaseModel):
    """Base model for configuration files (unknown keys are rejected)."""

    model_config = ConfigDict(extra="forbid")


class Severity(str, Enum):
    info = "info"
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class ToolCategory(str, Enum):
    passive = "passive"
    active = "active"
    intrusive = "intrusive"
    exploit = "exploit"


class ScopeDecision(APIModel):
    allowed: bool
    target: str
    reason: str
    matched: str | None = None


class Finding(APIModel):
    id: str
    title: str
    severity: Severity = Severity.info
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    target: str
    category: str = "general"
    cve: str | None = None
    cwe: str | None = None
    description: str
    evidence_ids: list[str] = Field(default_factory=list)
    remediation: str | None = None
    created_at: str = Field(default_factory=utc_now)

    @field_validator("severity", mode="before")
    @classmethod
    def _normalise_severity(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class Observation(APIModel):
    id: str
    tool: str
    command: list[str] = Field(default_factory=list)
    status: Literal["ok", "error", "timeout", "dry_run", "denied", "approval_denied"] = "ok"
    exit_code: int | None = None
    stdout_excerpt: str = ""
    stderr_excerpt: str = ""
    parsed: Any = None
    duration_ms: int = 0
    started_at: str = Field(default_factory=utc_now)
    evidence_file: str | None = None


class Action(APIModel):
    action: Literal["run_tool", "record_finding", "finish"]
    thought: str = ""
    tool: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    finding: dict[str, Any] | None = None
    summary: str | None = None


class SessionState(APIModel):
    session_id: str
    name: str
    engagement_name: str
    goal: str
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)
    provider_type: str
    model: str
    dry_run: bool
    status: str = "running"
    steps_used: int = 0
    max_steps: int = 24
    prompt_tokens: int = 0
    completion_tokens: int = 0
    scope_allow: list[str] = Field(default_factory=list)
    scope_deny: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    summary: str | None = None
