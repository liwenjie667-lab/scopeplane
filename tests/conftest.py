from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from scopeplane.agent import Agent, ApprovalCallback
from scopeplane.config import (
    AgentSettings,
    ApprovalSettings,
    EngagementSettings,
    ProviderSettings,
    Settings,
    StorageSettings,
)
from scopeplane.providers import MockProvider
from scopeplane.scope import Scope
from scopeplane.storage import SessionStore
from scopeplane.tools import build_default_registry


def default_scope() -> Scope:
    return Scope(
        allow=["example.com", "*.example.com", "192.0.2.0/24"],
        deny=["admin.example.com"],
    )


class AgentFactory:
    def __init__(self, root: Path) -> None:
        self.root = root

    def settings(
        self,
        *,
        dry_run: bool = True,
        auto_approve: bool = False,
        max_steps: int = 8,
        enabled: list[str] | None = None,
    ) -> Settings:
        settings = Settings(
            engagement=EngagementSettings(name="test-engagement", goal="Test goal"),
            provider=ProviderSettings(type="mock", model="mock-planner"),
            agent=AgentSettings(max_steps=max_steps, dry_run=dry_run),
            approvals=ApprovalSettings(auto_approve=auto_approve),
            storage=StorageSettings(runs_dir=str(self.root / "runs")),
        )
        if enabled is not None:
            settings.tools.enabled = enabled
        return settings

    def make(
        self,
        script: list[dict[str, Any]],
        *,
        scope: Scope | None = None,
        settings: Settings | None = None,
        approval_callback: ApprovalCallback | None = None,
    ) -> tuple[Agent, SessionStore, Settings]:
        chosen_settings = settings or self.settings()
        chosen_scope = scope or default_scope()
        store = SessionStore(chosen_settings.storage.runs_dir)
        agent = Agent(
            settings=chosen_settings,
            scope=chosen_scope,
            provider=MockProvider(script),
            registry=build_default_registry(),
            store=store,
            approval_callback=approval_callback,
            console=None,
        )
        return agent, store, chosen_settings


@pytest.fixture
def agent_factory(tmp_path: Path) -> AgentFactory:
    return AgentFactory(tmp_path)
