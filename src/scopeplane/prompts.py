"""Prompt templates for the planning agent."""

from __future__ import annotations

import json
from typing import Any

from .models import SessionState

SYSTEM_PROMPT = """You are ScopePlane, an autonomous planning agent for authorized penetration testing and security research engagements.

Operating rules:
1. Only target assets that fall inside the engagement allow scope. Deny rules always win.
2. Work in the order: passive discovery -> active enumeration -> vulnerability analysis -> carefully approved exploitation. Avoid repeating a command that already ran with the same arguments.
3. Never invent tool output, hosts, ports, vulnerabilities, CVE IDs or evidence.
4. Record a finding only when the recent activity contains supporting evidence. Every finding must cite evidence_ids such as "ev-0001" from the transcript.
5. Prefer low-impact tools. Intrusive and exploit-category tools may require human approval; if an action is denied, adapt your plan instead of retrying the same command.
6. Stay inside the step budget. When the goal is reasonably covered, or further progress is blocked, finish with a concise summary of what was done, what was observed, and what remains unverified.
7. Respond with exactly one JSON object and no surrounding prose or markdown fences.

Valid response shapes:
{"thought": "short reasoning", "action": "run_tool", "tool": "<tool name from catalog>", "args": { ...tool arguments... }}
{"thought": "short reasoning", "action": "record_finding", "finding": {"title": "...", "severity": "info|low|medium|high|critical", "confidence": 0.0, "target": "in-scope target", "category": "...", "cve": null, "cwe": null, "description": "...", "evidence_ids": ["ev-0001"], "remediation": "..."}}
{"thought": "short reasoning", "action": "finish", "summary": "what was done, what was found, what remains"}
"""


def _format_transcript_entry(entry: dict[str, Any], observation_limit: int) -> str:
    lines: list[str] = []
    step = entry.get("step", "?")
    action = entry.get("action", "?")
    thought = entry.get("thought") or ""
    status = entry.get("status", "?")
    lines.append(f"Step {step} | action={action} | status={status}")
    if thought:
        lines.append(f"  thought: {thought}")
    if entry.get("tool"):
        lines.append(
            f"  tool: {entry['tool']} args={json.dumps(entry.get('args', {}), ensure_ascii=False)}"
        )
    if entry.get("targets"):
        lines.append(f"  targets: {json.dumps(entry.get('targets'), ensure_ascii=False)}")
    if entry.get("command"):
        lines.append(f"  command: {json.dumps(entry.get('command'), ensure_ascii=False)}")
    if entry.get("evidence_id"):
        lines.append(f"  evidence_id: {entry['evidence_id']}")
    if entry.get("finding_id"):
        lines.append(f"  finding_id: {entry['finding_id']} title={entry.get('title', '')}")
    observation = entry.get("observation")
    if observation:
        text = str(observation)
        if len(text) > observation_limit:
            text = text[:observation_limit] + " ...[truncated]"
        lines.append(f"  observation: {text}")
    if entry.get("message"):
        lines.append(f"  message: {entry['message']}")
    return "\n".join(lines)


def build_plan_prompt(
    state: SessionState,
    scope_allow: list[str],
    scope_deny: list[str],
    tool_catalog: list[dict[str, Any]],
    transcript: list[dict[str, Any]],
    history_limit: int = 16,
    observation_limit: int = 6000,
) -> str:
    """Build the user message for the next planning step."""

    recent = transcript[-history_limit:]
    tool_lines = json.dumps(tool_catalog, ensure_ascii=False, indent=2)
    transcript_text = (
        "\n\n".join(_format_transcript_entry(entry, observation_limit) for entry in recent)
        if recent
        else "(no actions yet)"
    )

    return f"""# Engagement
- Name: {state.engagement_name}
- Goal: {state.goal}
- Session: {state.session_id}
- Step: {state.steps_used + 1} of {state.max_steps}
- Dry run: {state.dry_run}
- Findings recorded: {len(state.findings)}

# Scope
- Allow: {json.dumps(scope_allow, ensure_ascii=False)}
- Deny: {json.dumps(scope_deny, ensure_ascii=False)}

# Tool catalog
{tool_lines}

# Recent activity
{transcript_text}

# Your task
Choose the single next action that makes the most progress toward the engagement goal while remaining inside scope and the step budget. Use the exact JSON shapes from the system prompt. If you record a finding, cite existing evidence IDs from the transcript above.
"""
