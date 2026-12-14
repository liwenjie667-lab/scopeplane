from __future__ import annotations

from typing import Any

from scopeplane.agent import Agent, parse_action
from scopeplane.providers import LLMResponse
from scopeplane.scope import Scope
from scopeplane.storage import SessionStore
from scopeplane.tools import build_default_registry


class BadProvider:
    name = "bad"

    def complete(self, messages: list[dict[str, str]]) -> LLMResponse:
        del messages
        return LLMResponse(text="this is not json")


def test_parse_action_handles_fences_and_noise() -> None:
    action = parse_action('```json\n{"action": "finish", "summary": "ok"}\n```')
    assert action is not None
    assert action.action == "finish"
    assert action.summary == "ok"

    action2 = parse_action('Here you go: {"action": "run_tool", "tool": "nmap", "args": {}}')
    assert action2 is not None
    assert action2.tool == "nmap"

    assert parse_action("no json here") is None
    assert parse_action('{"action": "unknown"}') is None


def test_agent_runs_dry_run_records_finding_and_report(agent_factory: Any) -> None:
    script = [
        {
            "thought": "passive recon",
            "action": "run_tool",
            "tool": "subfinder",
            "args": {"domain": "example.com"},
        },
        {
            "thought": "record the demo observation",
            "action": "record_finding",
            "finding": {
                "title": "Demo finding",
                "severity": "low",
                "confidence": 0.6,
                "target": "example.com",
                "category": "recon",
                "description": "Observed during a dry-run step.",
                "evidence_ids": ["ev-0001"],
                "remediation": "Review manually.",
            },
        },
        {"thought": "done", "action": "finish", "summary": "finished"},
    ]
    agent, store, _ = agent_factory.make(script)
    state = agent.run(name="unit")

    assert state.status == "completed"
    assert state.steps_used == 3
    assert len(state.findings) == 1
    assert state.findings[0].id == "F-001"
    assert state.findings[0].severity.value == "low"

    session_dir = store.session_dir(state.session_id)
    assert (session_dir / "evidence" / "ev-0001.json").exists()
    assert (session_dir / "report.md").exists()
    assert (session_dir / "report.json").exists()
    report = (session_dir / "report.md").read_text(encoding="utf-8")
    assert "Demo finding" in report
    assert "ev-0001" in report

    transcript = store.load_transcript(state.session_id)
    assert [entry["action"] for entry in transcript] == [
        "run_tool",
        "record_finding",
        "finish",
    ]
    assert transcript[0]["status"] == "dry_run"
    assert transcript[0]["evidence_id"] == "ev-0001"


def test_scope_violation_is_blocked_before_execution(agent_factory: Any) -> None:
    script = [
        {
            "action": "run_tool",
            "tool": "nmap",
            "args": {"target": "evil.example.net"},
        },
        {"action": "finish", "summary": "blocked"},
    ]
    agent, store, _ = agent_factory.make(script)
    state = agent.run(name="scope")

    transcript = store.load_transcript(state.session_id)
    assert transcript[0]["status"] == "scope_denied"
    assert "outside the configured allow list" in transcript[0]["message"]
    assert "evidence_id" not in transcript[0]
    assert state.status == "completed"


def test_disabled_tool_is_denied(agent_factory: Any) -> None:
    settings = agent_factory.settings(enabled=["httpx"])
    script = [
        {"action": "run_tool", "tool": "subfinder", "args": {"domain": "example.com"}},
        {"action": "finish"},
    ]
    agent, store, _ = agent_factory.make(script, settings=settings)
    state = agent.run(name="disabled")
    transcript = store.load_transcript(state.session_id)
    assert transcript[0]["status"] == "denied"
    assert "disabled" in transcript[0]["message"]


def test_exploit_tool_requires_approval_when_not_dry_run(agent_factory: Any) -> None:
    settings = agent_factory.settings(dry_run=False)
    script = [
        {
            "action": "run_tool",
            "tool": "sqlmap",
            "args": {"url": "https://app.example.com/item?id=1"},
        },
        {"action": "finish"},
    ]
    agent, store, _ = agent_factory.make(
        script,
        settings=settings,
        approval_callback=lambda _tool, _args, _cmd: False,
    )
    state = agent.run(name="approval")

    transcript = store.load_transcript(state.session_id)
    assert transcript[0]["status"] == "approval_denied"
    assert transcript[0]["approval_required"] is True
    assert not (store.session_dir(state.session_id) / "evidence" / "ev-0001.json").exists()
    assert state.status == "completed"


def test_finding_without_valid_evidence_is_rejected(agent_factory: Any) -> None:
    base = {
        "title": "Unsupported finding",
        "severity": "high",
        "target": "example.com",
        "description": "No evidence.",
    }
    script = [
        {
            "action": "record_finding",
            "finding": {**base, "evidence_ids": []},
        },
        {
            "action": "record_finding",
            "finding": {**base, "evidence_ids": ["ev-9999"]},
        },
        {"action": "finish"},
    ]
    agent, store, _ = agent_factory.make(script)
    state = agent.run(name="evidence")
    transcript = store.load_transcript(state.session_id)
    assert transcript[0]["status"] == "invalid_finding"
    assert transcript[1]["status"] == "invalid_finding"
    assert state.findings == []


def test_ffuf_uses_configured_default_wordlist(agent_factory: Any) -> None:
    settings = agent_factory.settings()
    settings.tools.default_wordlist = "wordlists/common.txt"
    script = [
        {
            "action": "run_tool",
            "tool": "ffuf",
            "args": {"url": "https://app.example.com/FUZZ"},
        },
        {"action": "finish"},
    ]
    agent, store, _ = agent_factory.make(script, settings=settings)
    state = agent.run(name="ffuf")
    transcript = store.load_transcript(state.session_id)
    assert transcript[0]["status"] == "dry_run"
    assert "wordlists/common.txt" in transcript[0]["command"]


def test_invalid_llm_responses_fail_after_three_attempts(agent_factory: Any) -> None:
    settings = agent_factory.settings(max_steps=5)
    store = SessionStore(settings.storage.runs_dir)
    scope = Scope(allow=["example.com"])
    agent = Agent(
        settings=settings,
        scope=scope,
        provider=BadProvider(),
        registry=build_default_registry(),
        store=store,
        console=None,
    )
    state = agent.run(name="bad")
    assert state.status == "failed"
    assert state.steps_used == 3
    transcript = store.load_transcript(state.session_id)
    assert len(transcript) == 3
    assert all(entry["action"] == "invalid_response" for entry in transcript)


def test_resume_continues_a_max_steps_session(agent_factory: Any) -> None:
    settings = agent_factory.settings(max_steps=1)
    first_script = [
        {"action": "run_tool", "tool": "subfinder", "args": {"domain": "example.com"}},
        {"action": "finish"},
    ]
    agent, store, _ = agent_factory.make(first_script, settings=settings)
    first_state = agent.run(name="resume")
    assert first_state.status == "max_steps_reached"
    assert first_state.steps_used == 1

    second_script = [{"action": "finish", "summary": "resumed and done"}]
    agent2, _, _ = agent_factory.make(second_script, settings=settings)
    final_state = agent2.resume(first_state.session_id, max_steps=4)
    assert final_state.status == "completed"
    assert final_state.steps_used == 2
    assert final_state.summary == "resumed and done"
    assert len(store.load_transcript(first_state.session_id)) == 2
