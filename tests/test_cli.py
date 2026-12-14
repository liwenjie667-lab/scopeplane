from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from scopeplane.cli import app

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "scopeplane 0.1.0" in result.output


def test_tools_list() -> None:
    result = runner.invoke(app, ["tools", "list"])
    assert result.exit_code == 0
    for name in ("subfinder", "httpx", "nmap", "nuclei", "ffuf", "sqlmap"):
        assert name in result.output


def test_init_creates_and_skips_templates(tmp_path: Path) -> None:
    result = runner.invoke(app, ["init", "--dir", str(tmp_path)])
    assert result.exit_code == 0
    assert (tmp_path / "scopeplane.yaml").exists()
    assert (tmp_path / "scope.yaml").exists()

    second = runner.invoke(app, ["init", "--dir", str(tmp_path)])
    assert second.exit_code == 0
    assert "skip" in second.output

    forced = runner.invoke(app, ["init", "--dir", str(tmp_path), "--force"])
    assert forced.exit_code == 0
    assert "wrote" in forced.output


def test_validate_scope_allow_and_deny(tmp_path: Path) -> None:
    scope_file = tmp_path / "scope.yaml"
    scope_file.write_text(
        'allow:\n  - "example.com"\n  - "*.example.com"\ndeny:\n  - "admin.example.com"\n',
        encoding="utf-8",
    )
    allowed = runner.invoke(
        app, ["validate-scope", "https://api.example.com", "--scope", str(scope_file)]
    )
    assert allowed.exit_code == 0
    assert "ALLOW" in allowed.output

    denied = runner.invoke(
        app, ["validate-scope", "https://admin.example.com", "--scope", str(scope_file)]
    )
    assert denied.exit_code == 1
    assert "DENY" in denied.output


def test_doctor_accepts_generated_config(tmp_path: Path) -> None:
    runner.invoke(app, ["init", "--dir", str(tmp_path)])
    result = runner.invoke(app, ["doctor", "--config", str(tmp_path / "scopeplane.yaml")])
    assert result.exit_code == 0
    assert "Configuration OK" in result.output
    assert "subfinder" in result.output


def test_demo_generates_dry_run_report(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    result = runner.invoke(app, ["demo", "--runs-dir", str(runs)])
    assert result.exit_code == 0
    assert "Status" in result.output
    reports = list(runs.glob("*/report.md"))
    assert len(reports) == 1
    content = reports[0].read_text(encoding="utf-8")
    assert "Dry-run demo completed" in content
    assert "subfinder" in content


def test_sessions_list_reports_stored_sessions(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    runner.invoke(app, ["demo", "--runs-dir", str(runs)])

    listed = runner.invoke(app, ["sessions", "list", "--runs-dir", str(runs)])
    assert listed.exit_code == 0
    assert "demo" in listed.output
    assert "completed" in listed.output

    as_json = runner.invoke(app, ["sessions", "list", "--runs-dir", str(runs), "--json"])
    assert as_json.exit_code == 0
    payload = json.loads(as_json.output)
    assert len(payload) == 1
    assert payload[0]["status"] == "completed"
    assert payload[0]["findings"] == 0


def test_sessions_list_handles_empty_runs_dir(tmp_path: Path) -> None:
    result = runner.invoke(app, ["sessions", "list", "--runs-dir", str(tmp_path / "missing")])
    assert result.exit_code == 0
    assert "No sessions found" in result.output


def test_run_and_report_with_mock_config(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    scope_file = tmp_path / "scope.yaml"
    scope_file.write_text('allow:\n  - "example.com"\n', encoding="utf-8")
    config = tmp_path / "scopeplane.yaml"
    config.write_text(
        "\n".join(
            [
                "engagement:",
                "  name: cli-test",
                "  goal: test goal",
                '  scope_file: "scope.yaml"',
                "provider:",
                "  type: mock",
                "  model: mock-planner",
                "agent:",
                "  dry_run: true",
                "  max_steps: 3",
                "storage:",
                f'  runs_dir: "{runs.as_posix()}"',
            ]
        ),
        encoding="utf-8",
    )
    result = runner.invoke(app, ["run", "--config", str(config), "--session-name", "cli"])
    assert result.exit_code == 0
    sessions = [path for path in runs.iterdir() if path.is_dir()]
    assert len(sessions) == 1
    session_id = sessions[0].name

    report_result = runner.invoke(
        app, ["report", session_id, "--runs-dir", str(runs), "--format", "json"]
    )
    assert report_result.exit_code == 0
    assert '"findings_total": 0' in report_result.output
    assert '"session_id": "' + session_id + '"' in report_result.output
