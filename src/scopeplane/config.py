"""Configuration and scope-file loading."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import Field, ValidationError

from .models import StrictModel
from .scope import Scope, find_rule_problems


class ConfigError(ValueError):
    """Raised when a configuration or scope file is invalid."""


class EngagementSettings(StrictModel):
    name: str = "default"
    goal: str = "Perform a scoped, evidence-driven security assessment."
    scope_file: str | None = None


class ProviderSettings(StrictModel):
    type: str = "openai"
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    api_key_env: str = "OPENAI_API_KEY"
    temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1600, ge=64)
    timeout_seconds: float = Field(default=60.0, gt=0.0)
    json_mode: bool = True
    max_retries: int = Field(default=2, ge=0, le=10)


class AgentSettings(StrictModel):
    max_steps: int = Field(default=24, ge=1, le=500)
    max_runtime_seconds: int = Field(default=3600, ge=1)
    dry_run: bool = False
    history_limit: int = Field(default=16, ge=1, le=200)
    observation_limit: int = Field(default=6000, ge=200, le=100000)


class ApprovalSettings(StrictModel):
    required_for: list[str] = Field(default_factory=lambda: ["intrusive", "exploit"])
    auto_approve: bool = False


class ToolsSettings(StrictModel):
    enabled: list[str] = Field(
        default_factory=lambda: [
            "subfinder",
            "dnsx",
            "httpx",
            "nmap",
            "nuclei",
            "katana",
            "ffuf",
            "sqlmap",
        ]
    )
    command_timeout_seconds: int = Field(default=300, ge=1)
    max_output_chars: int = Field(default=20000, ge=500)
    default_wordlist: str | None = None


class StorageSettings(StrictModel):
    runs_dir: str = "runs"


class ReportSettings(StrictModel):
    title: str = "ScopePlane Security Assessment Report"
    include_scope_table: bool = True
    include_raw_evidence: bool = False


class ScopeSettings(StrictModel):
    allow: list[str] = Field(default_factory=list)
    deny: list[str] = Field(default_factory=list)


class Settings(StrictModel):
    engagement: EngagementSettings = Field(default_factory=EngagementSettings)
    provider: ProviderSettings = Field(default_factory=ProviderSettings)
    agent: AgentSettings = Field(default_factory=AgentSettings)
    approvals: ApprovalSettings = Field(default_factory=ApprovalSettings)
    tools: ToolsSettings = Field(default_factory=ToolsSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    report: ReportSettings = Field(default_factory=ReportSettings)
    scope: ScopeSettings = Field(default_factory=ScopeSettings)


def load_settings(path: str | Path) -> Settings:
    """Load and validate a YAML settings file."""

    config_path = Path(path)
    if not config_path.exists():
        raise ConfigError(f"Configuration file not found: {config_path}")
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {config_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"Configuration root must be a mapping: {config_path}")
    try:
        return Settings.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"Invalid configuration in {config_path}: {exc}") from exc


def _require_string_list(value: Any, field_name: str, source: Path) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"Scope file {source}: '{field_name}' must be a list of strings")
    return value


def _ensure_valid_scope_rules(allow: list[str], deny: list[str], source: str) -> None:
    problems = find_rule_problems(allow, deny)
    if problems:
        raise ConfigError(f"{source}: " + "; ".join(problems))


def load_scope_file(path: str | Path) -> Scope:
    """Load a scope YAML file with ``allow`` and optional ``deny`` lists."""

    scope_path = Path(path)
    if not scope_path.exists():
        raise ConfigError(f"Scope file not found: {scope_path}")
    try:
        raw = yaml.safe_load(scope_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {scope_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"Scope file root must be a mapping: {scope_path}")
    allow = _require_string_list(raw.get("allow"), "allow", scope_path)
    deny = _require_string_list(raw.get("deny"), "deny", scope_path)
    _ensure_valid_scope_rules(allow, deny, f"Scope file {scope_path}")
    return Scope(allow=allow, deny=deny)


def resolve_scope(
    settings: Settings,
    config_dir: str | Path | None = None,
    scope_path: str | Path | None = None,
) -> Scope:
    """Resolve scope from an explicit path, inline settings, or scope_file."""

    if scope_path is not None:
        return load_scope_file(scope_path)
    if settings.scope.allow or settings.scope.deny:
        _ensure_valid_scope_rules(settings.scope.allow, settings.scope.deny, "scope settings")
        return Scope(allow=settings.scope.allow, deny=settings.scope.deny)
    if settings.engagement.scope_file:
        base = Path(config_dir) if config_dir is not None else Path.cwd()
        candidate = Path(settings.engagement.scope_file)
        if not candidate.is_absolute():
            candidate = base / candidate
        return load_scope_file(candidate)
    raise ConfigError(
        "No scope configured: set scope.allow, engagement.scope_file, or pass --scope."
    )
