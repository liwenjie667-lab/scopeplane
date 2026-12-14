# Scope and Policy

ScopePlane is built around one rule: **the model proposes, deterministic code decides whether an action is allowed**. This page documents the scope grammar, approval policy, dry-run behavior, and evidence rules that enforce it.

## Scope syntax

Scope allows and denies are lists of entries in one of these forms:

| Form | Example | Matches |
| --- | --- | --- |
| Exact domain | `example.com` | Only `example.com` (any port/path/URL scheme). |
| Wildcard subdomain | `*.example.com` | Any subdomain of `example.com` such as `api.example.com` or `a.b.example.com`. **Does not match the apex** `example.com`. |
| IP address | `192.0.2.10` | Exactly that IPv4/IPv6 address. |
| CIDR range | `192.0.2.0/24` | Any IP inside that network. |
| URL | `https://app.example.com/login` | Reduced to its host (`app.example.com`) when the scope is constructed. |

Matching is case-insensitive and strips trailing dots. Entries are normalized once when `Scope` is instantiated.

## Matching algorithm

For each target (`Scope.validate(target)`):

1. Extract the host from a URL (`https://host:port/path`), `host:port/path`, or bare hostname/IP. Empty or unparsable targets are denied.
2. Check **deny** rules first. If any matches, the result is `allowed=false` with `matched` set to the deny rule.
3. If the **allow** list is empty, deny with reason `scope has no allow rules (default deny)`.
4. Check allow rules in order. The first match allows the target.
5. Otherwise deny with reason `target is outside the configured allow list`.

Examples with `allow: ["example.com", "*.example.com", "192.0.2.0/24"]`, `deny: ["admin.example.com"]`:

| Target | Result | Reason |
| --- | --- | --- |
| `example.com` | allow | matches `example.com` |
| `https://api.example.com:8443/v1` | allow | matches `*.example.com` |
| `192.0.2.55` | allow | matches CIDR |
| `https://admin.example.com` | deny | matches deny rule |
| `https://example.com.evil.net` | deny | outside allow list |
| `https://admin.example.com.evil.net` | deny | outside allow list |
| `192.0.3.1` | deny | outside allow list |

A scope with `allow: ["*.example.com"]` does not include `example.com`; add the apex explicitly if you need it.

## Where scope is enforced

Scope is checked in two places:

1. **Before tool execution** — after argument validation, `tool.targets(args)` extracts the target(s) and each one is validated. If any target is outside scope, the step is recorded as `scope_denied`; no command is built, no approval is requested, no evidence is written, and no subprocess runs.
2. **Before accepting a finding** — the finding's `target` is validated with the same engine. Out-of-scope findings are recorded as `scope_denied` and not appended to the findings list.

Evidence IDs are generated only for allowed tool steps (dry-run or real). Denied actions do not create evidence, so the planner cannot later cite them.

## Resolving the scope

The scope is resolved in this order:

1. `--scope PATH` CLI option.
2. Inline `scope.allow` / `scope.deny` from the config if either list is non-empty.
3. `engagement.scope_file` (relative to the config file).
4. Otherwise the CLI exits with a configuration error.

The resolved scope is also stored in session state (`scope_allow` / `scope_deny`) and included in reports.

## Approval policy

Tools are classified into four categories:

| Category | Examples | Default approval |
| --- | --- | --- |
| `passive` | `subfinder`, `dnsx` | not required |
| `active` | `httpx`, `nmap`, `nuclei`, `katana`, `ffuf` | not required |
| `intrusive` | (none among built-ins) | required |
| `exploit` | `sqlmap` | required |

`approvals.required_for` controls which categories need human approval. The policy is evaluated **after** scope validation and **before** execution.

Behavior when a tool's category requires approval:

- **Dry-run:** no prompt is shown because nothing executes. The transcript entry includes `"approval_required": true` and status `dry_run`.
- **Normal run, `auto_approve: false`:** the CLI prints the tool, category, and quoted command, then asks `Execute this action? [y/N]` with **default no**. If the callback is missing (programmatic use) or returns false, the step status is `approval_denied`.
- **`--yes` or `approvals.auto_approve: true`:** approval is granted automatically and the transcript entry records `"approved_by": "auto"` (human approval records `"human"`). Use this only within an authorized, pre-approved scope.

Approval decisions are part of the transcript audit trail.

## Dry-run

Dry-run is designed for plan review and CI:

- Arguments, scope, and approval metadata are validated.
- The exact command argument list is stored in `evidence/ev-XXXX.json` with `"status": "dry_run"`.
- The binary does not need to be installed.
- No process is spawned, no network request is made by a tool, and no approval prompt appears.

The evidence file for a dry-run step is a placeholder containing the command and arguments; the report marks the session as dry-run.

## Evidence rules

ScopePlane enforces evidence-first findings in `Agent._record_finding`:

1. `finding.evidence_ids` must be a non-empty list of strings.
2. Every evidence ID must correspond to an existing file `runs/<session-id>/evidence/<id>.json`.
3. The finding target must be in scope.
4. The finding must satisfy the `Finding` model (`title`, `target`, `description` required; `severity` defaults to `info`; `confidence` between 0 and 1).

Accepted findings receive sequential IDs (`F-001`, ...) and are appended to `findings.jsonl` and the session state. Rejected attempts stay in the transcript as `invalid_finding` or `scope_denied` so reviewers can see what the model tried.

Evidence files contain:

- `id`, `tool`, `args`, `command`
- `status`, `exit_code`, `duration_ms`, `started_at`
- truncated `stdout` / `stderr`
- `parsed` structured output (for tools with parsers)
- `dry_run: true` for dry-run placeholders

## Audit trail

Every planner step produces a transcript entry with fields such as:

```json
{
  "step": 2,
  "action": "run_tool",
  "thought": "Probe the main application over HTTP.",
  "tool": "httpx",
  "args": {"url": "https://app.example.com"},
  "targets": ["https://app.example.com"],
  "command": ["httpx", "-u", "https://app.example.com", "-json", "-silent", "-status-code", "-title", "-tech-detect"],
  "approval_required": false,
  "status": "dry_run",
  "evidence_id": "ev-0002",
  "observation": "[dry-run] httpx ... (evidence: evidence/ev-0002.json)"
}
```

Findings, denials, invalid arguments, invalid model responses, and provider errors are all recorded.

## Operator checklist

- Keep the allow list as narrow as your authorization allows.
- Put high-risk assets (admin panels, metadata endpoints, internal ranges) in `deny` when they are not part of the test.
- Start with `--dry-run` and read the transcript before real execution.
- Leave `auto_approve: false` unless the engagement explicitly pre-approves the tool classes.
- Confirm findings manually before sending them to a client, SRC platform, or report reader.
- Treat the `runs/` directory as confidential engagement data.

## Limitations

- Scope validation is host-based. It does not stop a tool from following a redirect to another host or connecting to a third-party service that the tool itself chooses to call. Network-level controls remain the operator's responsibility.
- `subfinder` and other tools may return third-party or out-of-scope results; ScopePlane validates planned tool targets, not every host that appears in output. The planner should validate follow-up targets against the scope before using them, and scope validation will block any out-of-scope tool call.
- The prompt is not a security boundary. The deterministic checks in `agent.py`, `scope.py`, `tools.py`, and `policy.py` are.
