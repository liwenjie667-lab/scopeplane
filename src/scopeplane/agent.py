"""Autonomous planning loop for ScopePlane."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import time
from collections.abc import Callable
from typing import Any, Literal

from pydantic import ValidationError
from rich.console import Console
from rich.markup import escape

from .config import Settings
from .models import Action, Finding, Observation, SessionState, utc_now
from .policy import ApprovalPolicy
from .prompts import SYSTEM_PROMPT, build_plan_prompt
from .providers import Provider
from .report import render_report
from .scope import Scope
from .storage import SessionStore
from .tools import BaseTool, ToolRegistry

ApprovalCallback = Callable[[BaseTool, Any, list[str]], bool]
_CommandStatus = Literal["ok", "error", "timeout"]


def parse_action(text: str) -> Action | None:
    """Parse an LLM reply into an Action, tolerating markdown code fences."""

    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = re.sub(r"^```(?:json)?\s*", "", candidate)
        candidate = re.sub(r"\s*```$", "", candidate)
    data: Any
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError:
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            data = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError:
            return None
    if not isinstance(data, dict):
        return None
    try:
        return Action.model_validate(data)
    except ValidationError:
        return None


class Agent:
    """Runs the plan -> validate -> execute -> observe -> report loop."""

    def __init__(
        self,
        settings: Settings,
        scope: Scope,
        provider: Provider,
        registry: ToolRegistry,
        store: SessionStore,
        approval_callback: ApprovalCallback | None = None,
        console: Console | None = None,
    ) -> None:
        self.settings = settings
        self.scope = scope
        self.provider = provider
        self.registry = registry
        self.store = store
        self.approval_callback = approval_callback
        self.console = console
        self.policy = ApprovalPolicy(settings.approvals)

    def _say(self, message: str) -> None:
        if self.console is not None:
            self.console.print(message)

    def run(self, name: str = "session", goal: str | None = None) -> SessionState:
        session_id = self.store.allocate_session_id(name)
        state = SessionState(
            session_id=session_id,
            name=name,
            engagement_name=self.settings.engagement.name,
            goal=goal or self.settings.engagement.goal,
            provider_type=self.settings.provider.type,
            model=self.settings.provider.model,
            dry_run=self.settings.agent.dry_run,
            max_steps=self.settings.agent.max_steps,
            scope_allow=list(self.scope.allow),
            scope_deny=list(self.scope.deny),
        )
        self.store.create_session(state, self.settings)
        self._say(
            f"[bold cyan]Session[/bold cyan] {state.session_id} | "
            f"dry_run={state.dry_run} | max_steps={state.max_steps}"
        )
        return self._loop(state)

    def resume(self, session_id: str, max_steps: int | None = None) -> SessionState:
        state = self.store.load_state(session_id)
        if state.status == "completed":
            self._say("[yellow]Session already completed; nothing to resume.[/yellow]")
            return state
        if max_steps is not None:
            state.max_steps = max_steps
        state.status = "running"
        state.summary = None
        self.store.save_state(state)
        self._say(
            f"[bold cyan]Resuming[/bold cyan] {state.session_id} "
            f"at step {state.steps_used}/{state.max_steps}"
        )
        return self._loop(state)

    def _loop(self, state: SessionState) -> SessionState:
        started = time.monotonic()
        consecutive_invalid = 0
        while state.steps_used < state.max_steps and state.status == "running":
            if time.monotonic() - started > self.settings.agent.max_runtime_seconds:
                state.status = "budget_exhausted"
                state.summary = "Runtime budget exhausted."
                break
            transcript = self.store.load_transcript(state.session_id)
            catalog = self.registry.catalog(self.settings.tools.enabled)
            prompt = build_plan_prompt(
                state=state,
                scope_allow=state.scope_allow,
                scope_deny=state.scope_deny,
                tool_catalog=catalog,
                transcript=transcript,
                history_limit=self.settings.agent.history_limit,
                observation_limit=self.settings.agent.observation_limit,
            )
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
            try:
                response = self.provider.complete(messages)
            except Exception as exc:  # noqa: BLE001 - provider failures should end the session cleanly
                step = state.steps_used + 1
                state.steps_used = step
                state.status = "failed"
                state.summary = f"Provider error: {exc}"
                self.store.append_transcript(
                    state.session_id,
                    {
                        "step": step,
                        "action": "provider_error",
                        "status": "error",
                        "message": str(exc),
                    },
                )
                self.store.save_state(state)
                self._say(f"[red]Provider error[/red]: {escape(str(exc))}")
                break
            state.prompt_tokens += response.prompt_tokens
            state.completion_tokens += response.completion_tokens

            action = parse_action(response.text)
            step = state.steps_used + 1
            if action is None:
                consecutive_invalid += 1
                entry = {
                    "step": step,
                    "action": "invalid_response",
                    "status": "error",
                    "message": "Model response was not a valid action JSON object.",
                    "raw": response.text[:1000],
                }
                self.store.append_transcript(state.session_id, entry)
                state.steps_used = step
                self.store.save_state(state)
                self._print_entry(entry)
                if consecutive_invalid >= 3:
                    state.status = "failed"
                    state.summary = "Model repeatedly returned invalid actions."
                    break
                continue

            consecutive_invalid = 0
            entry, stop = self._execute_action(state, action, step)
            self.store.append_transcript(state.session_id, entry)
            state.steps_used = step
            self.store.save_state(state)
            self._print_entry(entry)
            if stop:
                break

        if state.status == "running":
            if state.steps_used >= state.max_steps:
                state.status = "max_steps_reached"
                state.summary = state.summary or "Step budget reached before the agent finished."
            else:
                state.status = "completed"
                state.summary = state.summary or "Agent finished."

        return self._finalize(state)

    def _execute_action(
        self,
        state: SessionState,
        action: Action,
        step: int,
    ) -> tuple[dict[str, Any], bool]:
        entry: dict[str, Any] = {
            "step": step,
            "action": action.action,
            "thought": action.thought,
        }
        if action.action == "finish":
            state.status = "completed"
            state.summary = action.summary or "Agent finished."
            entry["status"] = "ok"
            entry["summary"] = state.summary
            entry["observation"] = state.summary
            return entry, True
        if action.action == "record_finding":
            return self._record_finding(state, action, entry), False
        return self._run_tool(state, action, entry, step), False

    def _run_tool(
        self,
        state: SessionState,
        action: Action,
        entry: dict[str, Any],
        step: int,
    ) -> dict[str, Any]:
        name = (action.tool or "").strip().lower()
        entry["tool"] = name or None
        entry["args"] = dict(action.args or {})
        if not name:
            entry["status"] = "denied"
            entry["message"] = "run_tool action requires a tool name."
            return entry
        tool = self.registry.get(name)
        if tool is None:
            entry["status"] = "denied"
            entry["message"] = f"Unknown tool: {name}"
            return entry
        enabled = {item.strip().lower() for item in self.settings.tools.enabled}
        if name not in enabled:
            entry["status"] = "denied"
            entry["message"] = f"Tool '{name}' is disabled in configuration."
            return entry
        raw_args = dict(action.args or {})
        if name == "ffuf" and not raw_args.get("wordlist") and self.settings.tools.default_wordlist:
            raw_args["wordlist"] = self.settings.tools.default_wordlist
            entry["args"] = raw_args
        try:
            args = tool.validate_args(raw_args)
        except ValidationError as exc:
            entry["status"] = "invalid_args"
            entry["message"] = str(exc)[:1000]
            return entry
        targets = tool.targets(args)
        entry["targets"] = targets
        decisions = [self.scope.validate(target) for target in targets]
        if not decisions or any(not decision.allowed for decision in decisions):
            denied = next((decision for decision in decisions if not decision.allowed), None)
            entry["status"] = "scope_denied"
            message = denied.reason if denied is not None else "tool arguments contained no target"
            entry["message"] = message
            entry["observation"] = f"Blocked by scope guard: {message}"
            return entry
        try:
            command = tool.build_command(args)
        except ValueError as exc:
            entry["status"] = "invalid_args"
            entry["message"] = str(exc)
            return entry
        entry["command"] = command
        needs_approval = self.policy.requires_approval(tool)
        entry["approval_required"] = needs_approval
        if self.settings.agent.dry_run:
            return self._record_dry_run(state, entry, tool, args, command, step)
        if needs_approval and not self.settings.approvals.auto_approve:
            approved = False
            if self.approval_callback is not None:
                approved = bool(self.approval_callback(tool, args, command))
            if not approved:
                entry["status"] = "approval_denied"
                entry["message"] = "Action requires human approval and was not approved."
                entry["observation"] = "Blocked by approval policy."
                return entry
            entry["approved_by"] = "human"
        elif needs_approval:
            entry["approved_by"] = "auto"
        observation = self._execute_command(state, tool, args, command, step)
        entry["evidence_id"] = observation.id
        entry["status"] = observation.status
        entry["exit_code"] = observation.exit_code
        entry["duration_ms"] = observation.duration_ms
        entry["observation"] = self._summarize_observation(observation)
        if observation.stderr_excerpt and observation.status != "ok":
            entry["message"] = observation.stderr_excerpt[:500]
        return entry

    def _record_dry_run(
        self,
        state: SessionState,
        entry: dict[str, Any],
        tool: BaseTool,
        args: Any,
        command: list[str],
        step: int,
    ) -> dict[str, Any]:
        obs_id = f"ev-{step:04d}"
        try:
            args_dump = args.model_dump()
        except AttributeError:
            args_dump = {}
        rel = self.store.save_evidence(
            state.session_id,
            obs_id,
            {
                "id": obs_id,
                "tool": tool.name,
                "args": args_dump,
                "command": command,
                "status": "dry_run",
                "stdout": "",
                "stderr": "",
                "parsed": None,
                "dry_run": True,
            },
        )
        entry["evidence_id"] = obs_id
        entry["status"] = "dry_run"
        entry["observation"] = f"[dry-run] {shlex.join(command)} (evidence: {rel})"
        return entry

    def _execute_command(
        self,
        state: SessionState,
        tool: BaseTool,
        args: Any,
        command: list[str],
        step: int,
    ) -> Observation:
        obs_id = f"ev-{step:04d}"
        started_at = utc_now()
        started = time.monotonic()
        status: _CommandStatus = "ok"
        exit_code: int | None = None
        stdout = ""
        stderr = ""
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.settings.tools.command_timeout_seconds,
                check=False,
            )
            exit_code = completed.returncode
            stdout = completed.stdout or ""
            stderr = completed.stderr or ""
            if exit_code != 0:
                status = "error"
        except FileNotFoundError:
            status = "error"
            stderr = f"Tool binary not found: {tool.binary}"
        except subprocess.TimeoutExpired as exc:
            status = "timeout"
            stdout = self._decode(exc.stdout)
            stderr = self._decode(exc.stderr) or (
                f"Command timed out after {self.settings.tools.command_timeout_seconds}s"
            )
        except OSError as exc:
            status = "error"
            stderr = f"Failed to start command: {exc}"
        duration_ms = int((time.monotonic() - started) * 1000)
        limit = self.settings.tools.max_output_chars
        stdout_truncated = stdout[:limit]
        stderr_truncated = stderr[:limit]
        parsed: Any = None
        if status in ("ok", "error"):
            try:
                parsed = tool.parse(stdout)
            except Exception:  # noqa: BLE001 - parsing failures should not abort the session
                parsed = None
        observation = Observation(
            id=obs_id,
            tool=tool.name,
            command=command,
            status=status,
            exit_code=exit_code,
            stdout_excerpt=stdout_truncated,
            stderr_excerpt=stderr_truncated,
            parsed=parsed,
            duration_ms=duration_ms,
            started_at=started_at,
        )
        try:
            args_dump = args.model_dump()
        except AttributeError:
            args_dump = {}
        rel = self.store.save_evidence(
            state.session_id,
            obs_id,
            {
                "id": obs_id,
                "tool": tool.name,
                "args": args_dump,
                "command": command,
                "status": status,
                "exit_code": exit_code,
                "duration_ms": duration_ms,
                "started_at": started_at,
                "stdout": stdout_truncated,
                "stderr": stderr_truncated,
                "parsed": parsed,
            },
        )
        observation.evidence_file = rel
        return observation

    @staticmethod
    def _decode(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        return str(value)

    def _summarize_observation(self, observation: Observation) -> str:
        lines = [
            f"status={observation.status} exit_code={observation.exit_code} "
            f"duration_ms={observation.duration_ms}"
        ]
        if observation.evidence_file:
            lines.append(f"evidence_file={observation.evidence_file}")
        if observation.parsed is not None:
            try:
                parsed_text = json.dumps(observation.parsed, ensure_ascii=False)
            except (TypeError, ValueError):
                parsed_text = str(observation.parsed)
            lines.append("parsed=" + parsed_text[:2000])
        if observation.stdout_excerpt:
            lines.append("stdout=" + observation.stdout_excerpt[:4000])
        if observation.stderr_excerpt and observation.status != "ok":
            lines.append("stderr=" + observation.stderr_excerpt[:1000])
        return "\n".join(lines)

    def _record_finding(
        self,
        state: SessionState,
        action: Action,
        entry: dict[str, Any],
    ) -> dict[str, Any]:
        entry["action"] = "record_finding"
        if not action.finding:
            entry["status"] = "invalid_finding"
            entry["message"] = "record_finding action requires a finding object."
            return entry
        data = dict(action.finding)
        evidence_ids = data.get("evidence_ids")
        if (
            not isinstance(evidence_ids, list)
            or not evidence_ids
            or not all(isinstance(item, str) and item for item in evidence_ids)
        ):
            entry["status"] = "invalid_finding"
            entry["message"] = "A finding must cite at least one evidence_id from the transcript."
            return entry
        unknown = [
            item for item in evidence_ids if not self.store.evidence_exists(state.session_id, item)
        ]
        if unknown:
            entry["status"] = "invalid_finding"
            entry["message"] = "Unknown evidence_id(s): " + ", ".join(unknown)
            return entry
        target = str(data.get("target") or "")
        decision = self.scope.validate(target)
        if not decision.allowed:
            entry["status"] = "scope_denied"
            entry["targets"] = [target]
            entry["message"] = f"Finding target is outside scope: {decision.reason}"
            return entry
        payload = dict(data)
        payload["id"] = f"F-{len(state.findings) + 1:03d}"
        payload.pop("created_at", None)
        try:
            finding = Finding.model_validate(payload)
        except ValidationError as exc:
            entry["status"] = "invalid_finding"
            entry["message"] = str(exc)[:1000]
            return entry
        state.findings.append(finding)
        self.store.append_finding(state.session_id, finding)
        entry["status"] = "ok"
        entry["finding_id"] = finding.id
        entry["title"] = finding.title
        entry["severity"] = finding.severity.value
        entry["targets"] = [finding.target]
        entry["observation"] = f"Recorded {finding.id}: {finding.title} ({finding.severity.value})"
        return entry

    def _finalize(self, state: SessionState) -> SessionState:
        transcript = self.store.load_transcript(state.session_id)
        markdown, data = render_report(state, transcript, self.settings)
        self.store.write_report(state.session_id, markdown, data)
        state.updated_at = utc_now()
        self.store.save_state(state)
        self._say(
            f"[green]Status[/green] {state.status} | steps {state.steps_used}/{state.max_steps} "
            f"| findings {len(state.findings)}"
        )
        self._say(f"[green]Report[/green] {self.store.session_dir(state.session_id) / 'report.md'}")
        return state

    def _print_entry(self, entry: dict[str, Any]) -> None:
        step = entry.get("step")
        action = entry.get("action")
        status = entry.get("status")
        tool = entry.get("tool") or ""
        targets = entry.get("targets") or []
        target_text = ",".join(str(item) for item in targets)
        extra = entry.get("finding_id") or entry.get("message") or ""
        if isinstance(extra, str) and len(extra) > 160:
            extra = extra[:160] + "..."
        if status in ("ok", "dry_run"):
            color = "green"
        elif "denied" in str(status) or status == "invalid_args":
            color = "yellow"
        else:
            color = "red"
        self._say(
            f"[{color}][{escape(str(step))}][/{color}] {escape(str(action))} "
            f"{escape(str(tool))} {escape(str(status))} {escape(target_text)} {escape(str(extra))}"
        )
