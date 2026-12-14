from scopeplane.models import Finding, SessionState
from scopeplane.report import build_json_report, render_report


def _state() -> SessionState:
    return SessionState(
        session_id="20261215-000000-demo",
        name="demo",
        engagement_name="unit-test",
        goal="Test reporting",
        provider_type="mock",
        model="mock-planner",
        dry_run=True,
        status="completed",
        steps_used=3,
        max_steps=8,
        scope_allow=["example.com", "*.example.com"],
        scope_deny=["admin.example.com"],
        summary="Finished the test session.",
        findings=[
            Finding(
                id="F-001",
                title="High severity example",
                severity="high",
                confidence=0.8,
                target="https://app.example.com",
                category="web",
                cwe="CWE-79",
                description="Example description.",
                evidence_ids=["ev-0001"],
                remediation="Fix it.",
            ),
            Finding(
                id="F-002",
                title="Low severity example",
                severity="low",
                confidence=0.4,
                target="example.com",
                category="recon",
                description="Example low finding.",
                evidence_ids=["ev-0002"],
            ),
        ],
    )


def test_json_report_counts_and_timeline() -> None:
    state = _state()
    transcript = [
        {
            "step": 1,
            "action": "run_tool",
            "tool": "subfinder",
            "status": "dry_run",
            "targets": ["example.com"],
        },
        {"step": 2, "action": "finish", "status": "ok", "summary": "done"},
    ]
    data = build_json_report(state, transcript)
    assert data["summary"]["findings_total"] == 2
    assert data["summary"]["by_severity"]["high"] == 1
    assert data["summary"]["by_severity"]["low"] == 1
    assert data["summary"]["by_severity"]["critical"] == 0
    assert len(data["timeline"]) == 2
    assert data["scope"]["deny"] == ["admin.example.com"]
    assert data["findings"][0]["cwe"] == "CWE-79"


def test_markdown_report_contains_findings_scope_and_limitations() -> None:
    state = _state()
    transcript = [
        {
            "step": 1,
            "action": "run_tool",
            "tool": "subfinder",
            "status": "dry_run",
            "targets": ["example.com"],
            "observation": "[dry-run] subfinder -d example.com -silent",
        }
    ]
    markdown, data = render_report(state, transcript)
    assert "ScopePlane Security Assessment Report" in markdown
    assert "- Findings recorded: **2**" in markdown
    assert "High severity example" in markdown
    assert "CWE-79" in markdown
    assert "admin.example.com" in markdown
    assert "Methodology and limitations" in markdown
    assert "| Step | Action | Tool | Status | Target | Detail |" in markdown
    assert data["summary"]["findings_total"] == 2


def test_markdown_report_with_no_findings() -> None:
    state = _state()
    state.findings = []
    state.status = "max_steps_reached"
    markdown, _ = render_report(state, [])
    assert "No findings were recorded in this session." in markdown
    assert "No actions recorded." in markdown
