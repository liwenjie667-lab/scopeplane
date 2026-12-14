"""Command-line interface for ScopePlane."""

from __future__ import annotations

import json
import os
import shlex
from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from . import __version__
from .agent import Agent
from .config import (
    AgentSettings,
    ConfigError,
    EngagementSettings,
    ProviderSettings,
    Settings,
    StorageSettings,
    load_scope_file,
    load_settings,
    resolve_scope,
)
from .models import SessionState
from .providers import ProviderError, build_provider
from .report import render_report
from .scope import Scope
from .storage import SessionStore, StorageError
from .tools import BaseTool, build_default_registry

app = typer.Typer(
    name="scopeplane",
    help="AI-native, scope-aware autonomous penetration-testing agent.",
    no_args_is_help=True,
    add_completion=False,
)
tools_app = typer.Typer(help="Inspect built-in tools.", no_args_is_help=True)
app.add_typer(tools_app, name="tools")
sessions_app = typer.Typer(help="Inspect stored sessions.", no_args_is_help=True)
app.add_typer(sessions_app, name="sessions")
console = Console()

DEFAULT_CONFIG_TEMPLATE = """# ScopePlane configuration
engagement:
  name: "example-engagement"
  goal: "Map the external attack surface and identify low-risk issues for manual verification."
  scope_file: "scope.yaml"

provider:
  type: "openai"
  model: "gpt-4o-mini"
  base_url: "https://api.openai.com/v1"
  api_key_env: "OPENAI_API_KEY"
  temperature: 0.1
  max_tokens: 1600
  timeout_seconds: 60
  json_mode: true
  max_retries: 2

agent:
  max_steps: 24
  max_runtime_seconds: 3600
  dry_run: true
  history_limit: 16
  observation_limit: 6000

approvals:
  required_for: ["intrusive", "exploit"]
  auto_approve: false

tools:
  enabled: ["subfinder", "dnsx", "httpx", "nmap", "nuclei", "katana", "ffuf", "sqlmap"]
  command_timeout_seconds: 300
  max_output_chars: 20000
  default_wordlist: null

storage:
  runs_dir: "runs"

report:
  title: "ScopePlane Security Assessment Report"
  include_scope_table: true
  include_raw_evidence: false

# Inline scope is also supported; leave scope_file empty to use it.
# scope:
#   allow: ["example.com", "*.example.com"]
#   deny: ["admin.example.com"]
"""

DEFAULT_SCOPE_TEMPLATE = """# Only list assets you are explicitly authorized to test.
allow:
  - "example.com"
  - "*.example.com"
  - "192.0.2.10"
  - "192.0.2.0/24"
deny:
  - "admin.example.com"
"""

DEMO_SCRIPT: list[dict[str, Any]] = [
    {
        "thought": "Start with passive subdomain enumeration.",
        "action": "run_tool",
        "tool": "subfinder",
        "args": {"domain": "example.com"},
    },
    {
        "thought": "Probe the main application over HTTP.",
        "action": "run_tool",
        "tool": "httpx",
        "args": {"url": "https://app.example.com"},
    },
    {
        "thought": "Demo complete. No commands were executed in dry-run mode.",
        "action": "finish",
        "summary": (
            "Dry-run demo completed: planned passive subdomain enumeration and an HTTP probe. "
            "No external commands were executed."
        ),
    },
]


def _fail(message: str) -> typer.Exit:
    console.print(f"[red]Error[/red] {escape(message)}")
    return typer.Exit(1)


def _load_config(path: Path) -> Settings:
    try:
        return load_settings(path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc


def _resolve_scope(settings: Settings, config: Path, scope: Path | None) -> Scope:
    try:
        return resolve_scope(settings, config_dir=config.parent, scope_path=scope)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc


def _confirm_action(tool: BaseTool, args: Any, command: list[str]) -> bool:
    del args
    console.print(
        f"\n[bold yellow]Approval required[/bold yellow] (category: {tool.category.value})"
    )
    console.print(f"  Tool: {tool.name}")
    console.print(f"  Command: {escape(shlex.join(command))}")
    return typer.confirm("Execute this action?", default=False)


def _print_run_summary(state: SessionState, store: SessionStore) -> None:
    report_path = store.session_dir(state.session_id) / "report.md"
    console.print(f"[bold]Session[/bold]: {state.session_id}")
    console.print(f"[bold]Status[/bold]: {state.status}")
    console.print(f"[bold]Steps[/bold]: {state.steps_used}/{state.max_steps}")
    console.print(f"[bold]Findings[/bold]: {len(state.findings)}")
    if state.summary:
        console.print(f"[bold]Summary[/bold]: {escape(state.summary)}")
    console.print(f"[bold]Report[/bold]: {report_path}")


def _agent_from_settings(
    settings: Settings,
    scope: Scope,
    runs_dir: str | Path | None = None,
    provider_script: list[dict[str, Any]] | None = None,
) -> tuple[Agent, SessionStore]:
    store = SessionStore(runs_dir if runs_dir is not None else settings.storage.runs_dir)
    provider = build_provider(settings.provider, script=provider_script)
    registry = build_default_registry()
    auto = settings.approvals.auto_approve or settings.agent.dry_run
    callback = None if auto else _confirm_action
    agent = Agent(
        settings=settings,
        scope=scope,
        provider=provider,
        registry=registry,
        store=store,
        approval_callback=callback,
        console=console,
    )
    return agent, store


@app.command()
def version() -> None:
    """Print the ScopePlane version."""

    console.print(f"scopeplane {__version__}")


@app.command()
def init(
    directory: Path = typer.Option(Path("."), "--dir", "-d", help="Directory for template files."),
    force: bool = typer.Option(False, "--force", help="Overwrite existing files."),
) -> None:
    """Create starter scopeplane.yaml and scope.yaml files."""

    directory.mkdir(parents=True, exist_ok=True)
    for filename, content in (
        ("scopeplane.yaml", DEFAULT_CONFIG_TEMPLATE),
        ("scope.yaml", DEFAULT_SCOPE_TEMPLATE),
    ):
        target = directory / filename
        if target.exists() and not force:
            console.print(f"[yellow]skip[/yellow] {target} exists (use --force to overwrite)")
            continue
        target.write_text(content, encoding="utf-8")
        console.print(f"[green]wrote[/green] {target}")


@app.command()
def doctor(
    config: Path = typer.Option(Path("scopeplane.yaml"), "--config", "-c", help="Config file."),
    scope: Path | None = typer.Option(None, "--scope", "-s", help="Scope file override."),
) -> None:
    """Check configuration, scope, provider settings and tool availability."""

    settings = _load_config(config)
    scope_obj = _resolve_scope(settings, config, scope)
    console.print(f"[green]Configuration OK[/green] {config}")
    console.print(
        f"[green]Scope OK[/green] allow={len(scope_obj.allow)} deny={len(scope_obj.deny)}"
    )
    provider = settings.provider
    key_set = bool(os.getenv(provider.api_key_env)) if provider.api_key_env else False
    local = provider.type.lower() in {"mock", "ollama", "local"} or any(
        host in provider.base_url for host in ("127.0.0.1", "localhost")
    )
    console.print(
        f"Provider: type={provider.type} model={provider.model} "
        f"base_url={provider.base_url} key_env={provider.api_key_env} key_set={key_set} local={local}"
    )
    if not local and not key_set:
        console.print(
            "[yellow]Warning[/yellow]: provider API key environment variable is not set; "
            "dry-run and mock runs still work."
        )
    registry = build_default_registry()
    table = Table(title="Built-in tools")
    table.add_column("Tool")
    table.add_column("Category")
    table.add_column("Binary")
    table.add_column("Installed")
    table.add_column("Enabled")
    for tool in registry.all():
        enabled = "yes" if tool.name in settings.tools.enabled else "no"
        installed = "yes" if tool.available() else "no"
        table.add_row(tool.name, tool.category.value, tool.binary, installed, enabled)
    console.print(table)
    console.print(f"Runs directory: {settings.storage.runs_dir}")


@tools_app.command("list")
def tools_list(
    config: Path | None = typer.Option(
        None, "--config", "-c", help="Optional config file used to show enabled tools."
    ),
) -> None:
    """List built-in tools, binaries and enabled state."""

    settings = _load_config(config) if config is not None else Settings()
    registry = build_default_registry()
    table = Table(title="Built-in tools")
    table.add_column("Tool")
    table.add_column("Category")
    table.add_column("Binary")
    table.add_column("Installed")
    table.add_column("Enabled")
    table.add_column("Description")
    for tool in registry.all():
        enabled = "yes" if tool.name in settings.tools.enabled else "no"
        installed = "yes" if tool.available() else "no"
        table.add_row(
            tool.name,
            tool.category.value,
            tool.binary,
            installed,
            enabled,
            tool.description,
        )
    console.print(table)


@sessions_app.command("list")
def sessions_list(
    runs_dir: Path = typer.Option(
        Path("runs"), "--runs-dir", help="Directory containing sessions."
    ),
    as_json: bool = typer.Option(False, "--json", help="Print session metadata as JSON."),
) -> None:
    """List stored sessions, newest first."""

    store = SessionStore(runs_dir)
    states = store.list_sessions()
    if as_json:
        payload = [
            {
                "session_id": state.session_id,
                "name": state.name,
                "status": state.status,
                "dry_run": state.dry_run,
                "steps_used": state.steps_used,
                "max_steps": state.max_steps,
                "findings": len(state.findings),
                "updated_at": state.updated_at,
            }
            for state in states
        ]
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    if not states:
        console.print(f"[yellow]No sessions found in[/yellow] {runs_dir}")
        return
    table = Table(title="Stored sessions")
    table.add_column("Session")
    table.add_column("Name")
    table.add_column("Status")
    table.add_column("Steps")
    table.add_column("Findings")
    table.add_column("Dry run")
    table.add_column("Updated")
    for state in states:
        table.add_row(
            state.session_id,
            state.name,
            state.status,
            f"{state.steps_used}/{state.max_steps}",
            str(len(state.findings)),
            "yes" if state.dry_run else "no",
            state.updated_at,
        )
    console.print(table)


@app.command("validate-scope")
def validate_scope(
    target: str = typer.Argument(..., help="Target URL, hostname or IP address."),
    scope: Path = typer.Option(Path("scope.yaml"), "--scope", "-s", help="Scope YAML file."),
) -> None:
    """Check whether a target is inside scope. Exits 1 when denied."""

    try:
        scope_obj = load_scope_file(scope)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc
    decision = scope_obj.validate(target)
    if decision.allowed:
        console.print(f"[green]ALLOW[/green] {escape(target)} — {escape(decision.reason)}")
        raise typer.Exit(0)
    console.print(f"[red]DENY[/red] {escape(target)} — {escape(decision.reason)}")
    raise typer.Exit(1)


@app.command()
def run(
    config: Path = typer.Option(Path("scopeplane.yaml"), "--config", "-c", help="Config file."),
    scope: Path | None = typer.Option(None, "--scope", "-s", help="Scope file override."),
    goal: str | None = typer.Option(None, "--goal", "-g", help="Override engagement goal."),
    session_name: str = typer.Option("session", "--session-name", "-n", help="Session label."),
    max_steps: int | None = typer.Option(None, "--max-steps", help="Override step budget."),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Plan and validate actions without executing commands."
    ),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="Auto-approve actions that otherwise require human approval.",
    ),
) -> None:
    """Start a new agent session."""

    settings = _load_config(config)
    scope_obj = _resolve_scope(settings, config, scope)
    if goal:
        settings.engagement.goal = goal
    if max_steps is not None:
        settings.agent.max_steps = max_steps
    if dry_run:
        settings.agent.dry_run = True
    if yes:
        settings.approvals.auto_approve = True
    try:
        agent, store = _agent_from_settings(settings, scope_obj)
        state = agent.run(name=session_name)
    except ProviderError as exc:
        raise _fail(str(exc)) from exc
    _print_run_summary(state, store)


@app.command()
def resume(
    session_id: str = typer.Argument(..., help="Session id from a previous run."),
    runs_dir: Path = typer.Option(
        Path("runs"), "--runs-dir", help="Directory containing sessions."
    ),
    max_steps: int | None = typer.Option(None, "--max-steps", help="New step budget."),
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Auto-approve actions that require human approval."
    ),
) -> None:
    """Resume a stored session and continue planning."""

    store = SessionStore(runs_dir)
    try:
        state = store.load_state(session_id)
        settings = store.load_settings(session_id)
    except StorageError as exc:
        raise _fail(str(exc)) from exc
    if max_steps is not None:
        settings.agent.max_steps = max_steps
    if yes:
        settings.approvals.auto_approve = True
    scope_obj = Scope(state.scope_allow, state.scope_deny)
    try:
        agent, _ = _agent_from_settings(settings, scope_obj, runs_dir=runs_dir)
        final_state = agent.resume(session_id, max_steps=max_steps)
    except (ProviderError, StorageError) as exc:
        raise _fail(str(exc)) from exc
    _print_run_summary(final_state, store)


@app.command()
def report(
    session_id: str = typer.Argument(..., help="Session id to report on."),
    runs_dir: Path = typer.Option(
        Path("runs"), "--runs-dir", help="Directory containing sessions."
    ),
    fmt: str = typer.Option("markdown", "--format", "-f", help="Output format: markdown or json."),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write the report to this path instead of stdout."
    ),
) -> None:
    """Render a report from a stored session."""

    store = SessionStore(runs_dir)
    try:
        state = store.load_state(session_id)
        settings = store.load_settings(session_id)
        transcript = store.load_transcript(session_id)
    except StorageError as exc:
        raise _fail(str(exc)) from exc
    markdown, data = render_report(state, transcript, settings)
    normalized = fmt.strip().lower()
    if normalized in {"markdown", "md"}:
        text = markdown
    elif normalized == "json":
        text = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    else:
        raise _fail("Unsupported format; use 'markdown' or 'json'.")
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")
        console.print(f"[green]wrote[/green] {output}")
    else:
        typer.echo(text)


@app.command()
def demo(
    runs_dir: Path = typer.Option(Path("runs"), "--runs-dir", help="Directory for demo output."),
    max_steps: int = typer.Option(6, "--max-steps", help="Maximum steps for the demo."),
) -> None:
    """Run an offline dry-run demo with a scripted mock planner."""

    settings = Settings(
        engagement=EngagementSettings(
            name="scopeplane-demo",
            goal="Demonstrate planning, scope checks, and reporting without executing commands.",
        ),
        provider=ProviderSettings(type="mock", model="mock-planner"),
        agent=AgentSettings(max_steps=max_steps, dry_run=True),
        storage=StorageSettings(runs_dir=str(runs_dir)),
    )
    scope_obj = Scope(allow=["example.com", "*.example.com"], deny=["admin.example.com"])
    try:
        agent, store = _agent_from_settings(
            settings,
            scope_obj,
            runs_dir=runs_dir,
            provider_script=DEMO_SCRIPT,
        )
        state = agent.run(name="demo")
    except ProviderError as exc:
        raise _fail(str(exc)) from exc
    _print_run_summary(state, store)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
