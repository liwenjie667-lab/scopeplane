# Architecture

This document explains how ScopePlane is put together, why the design is split into a planner and deterministic guardrails, and where to extend it.

## Design goals

1. **The model proposes, deterministic code decides.** LLM output is untrusted input. Scope checks, argument schemas, approval policy, and evidence validation happen in Python, not in the prompt.
2. **Fail closed.** An empty allow list denies everything. Deny rules win over allow rules. Missing evidence rejects a finding.
3. **Auditable by default.** Every planner action, command, output excerpt, parsed result, and finding is persisted in a predictable session directory.
4. **Operable by engineers.** Small dependency set, typed code, strict configuration validation, dry-run first, resumable sessions, reproducible reports.
5. **Provider-agnostic.** Any OpenAI-compatible `/chat/completions` endpoint works; a mock provider keeps tests deterministic and offline.

## Component overview

```mermaid
flowchart LR
    CLI[cli.py<br/>Typer commands] --> CFG[config.py<br/>Settings and scope resolution]
    CLI --> AG[agent.py<br/>Orchestrator]
    AG --> PR[prompts.py<br/>System and planning prompts]
    AG --> PV[providers.py<br/>OpenAI-compatible / mock]
    AG --> SG[scope.py<br/>Scope engine]
    AG --> PO[policy.py<br/>Approval policy]
    AG --> TR[tools.py<br/>Registry and adapters]
    AG --> ST[storage.py<br/>Session store]
    AG --> RP[report.py<br/>Markdown / JSON reports]
    TR --> RUN[subprocess.run<br/>argument arrays, no shell]
    ST --> FS[(runs/session-id)]
    RP --> FS
```

| Module | Responsibility |
| --- | --- |
| `cli.py` | Parses Typer commands/options, loads configuration, builds the provider/registry/store, handles human approval prompts and output. |
| `config.py` | Pydantic `Settings` models (`extra="forbid"`), YAML loader, scope resolution order. |
| `models.py` | Shared Pydantic models: `Action`, `Finding`, `Observation`, `ScopeDecision`, `SessionState`. |
| `scope.py` | Extracts hosts from URLs/hosts and matches them against domain/wildcard/IP/CIDR allow and deny rules. |
| `policy.py` | Maps tool categories to approval requirements and renders command previews. |
| `tools.py` | Strict Pydantic argument models, command builders, output parsers, and `ToolRegistry` for six built-in tools. |
| `providers.py` | `Provider` protocol, `OpenAICompatibleProvider` (httpx + retries), and `MockProvider` (scripted JSON actions). |
| `prompts.py` | System instructions and the per-step planning prompt assembled from state, scope, tool catalog, and transcript. |
| `agent.py` | The plan → validate → execute → observe → report loop, budgets, evidence persistence, finding validation, resume. |
| `storage.py` | Safe session directory handling, state/settings snapshots, JSONL transcript/findings, evidence files, report writes. |
| `report.py` | Builds the JSON report structure and renders a Markdown report with summary, scope, findings, timeline, and limitations. |

## Data flow of one step

```mermaid
sequenceDiagram
    participant CLI
    participant Agent
    participant Provider as LLM provider
    participant Scope as Scope engine
    participant Policy as Approval policy
    participant Tool as Tool adapter
    participant Store as Session store
    participant Report as Report builder

    CLI->>Agent: run(name, goal)
    Agent->>Store: create session (state, settings snapshot)
    loop until finish / budget exhausted
        Agent->>Store: load transcript
        Agent->>Provider: complete(system + planning prompt)
        Provider-->>Agent: JSON action (untrusted text)
        Agent->>Agent: parse_action() and Pydantic validation
        alt run_tool
            Agent->>Tool: validate_args(args)
            Agent->>Scope: validate(targets)
            Scope-->>Agent: allow / deny + reason
            Agent->>Policy: requires_approval(tool)
            opt intrusive / exploit and not dry-run
                Agent->>CLI: approval_callback(tool, args, command)
                CLI-->>Agent: approved / denied
            end
            alt dry-run
                Agent->>Store: save evidence (command only)
            else approved and not dry-run
                Agent->>Tool: build_command(args)
                Agent->>Tool: subprocess.run(command)
                Tool-->>Agent: stdout / stderr / exit code
                Agent->>Tool: parse(stdout)
                Agent->>Store: save evidence
            end
        else record_finding
            Agent->>Store: evidence_exists(evidence_ids)
            Agent->>Scope: validate(finding.target)
            Agent->>Store: append finding
        else finish
            Agent->>Agent: status = completed
        end
        Agent->>Store: append transcript entry, save state
    end
    Agent->>Report: render_report(state, transcript, settings)
    Report-->>Agent: markdown + json
    Agent->>Store: write report.md, report.json
```

## The action contract

At each step the provider must return exactly one JSON object with an `action` field:

=== "Run a tool"

    ```json
    {
      "thought": "Start with passive subdomain enumeration.",
      "action": "run_tool",
      "tool": "subfinder",
      "args": {"domain": "example.com"}
    }
    ```

=== "Record a finding"

    ```json
    {
      "thought": "The HTTP probe shows an exposed admin panel.",
      "action": "record_finding",
      "finding": {
        "title": "Exposed admin interface",
        "severity": "low",
        "confidence": 0.6,
        "target": "https://app.example.com",
        "category": "exposure",
        "description": "Observed a publicly reachable login page; manual verification required.",
        "evidence_ids": ["ev-0002"],
        "remediation": "Restrict access or add authentication controls."
      }
    }
    ```

=== "Finish"

    ```json
    {
      "thought": "Goal is covered within the current scope.",
      "action": "finish",
      "summary": "Mapped example.com and probed the main application. No high-confidence issues were verified."
    }
    ```

`parse_action()` tolerates markdown fences and extracts the first JSON object from surrounding text. Invalid JSON or schema failures are recorded as `invalid_response` steps; three consecutive failures end the session with status `failed`.

## Deterministic guardrails

### 1. Tool argument schemas

Each tool has a Pydantic model with `extra="forbid"` and validators:

- hosts must be a valid hostname/IP and cannot start with `-` (prevents option injection),
- URLs must start with `http://` or `https://`, cannot contain whitespace/control characters, and hostnames are validated,
- `ffuf` URLs must contain `FUZZ`; `sqlmap` URLs must contain a query string,
- `severity`, `tags`, `match_codes`, `ports`, `level`, `risk`, and `technique` are pattern/range restricted.

### 2. Scope validation

Before approval or execution, `tool.targets(args)` yields the targets for that tool and every target goes through `Scope.validate()`. The check uses the parsed hostname; deny rules are evaluated first; an empty allow list rejects everything. The exact command is never built for out-of-scope targets.

### 3. Approval policy

Each tool declares a category: `passive`, `active`, `intrusive`, or `exploit`. `approvals.required_for` lists categories that require human approval. Defaults cover `intrusive` and `exploit`; only `sqlmap` is in `exploit` among the built-in tools. In non-dry-run sessions without `--yes` / `auto_approve`, approval is requested through the CLI callback; a missing callback is treated as a denial.

### 4. Evidence-first findings

A `record_finding` action is accepted only when:

- `evidence_ids` is a non-empty list of existing files under `runs/<session-id>/evidence/`,
- the finding target extracts to a host inside scope,
- the finding passes Pydantic validation (title, severity, confidence range, target, description required).

Findings receive server-generated IDs (`F-001`, `F-002`, ...). Evidence IDs are generated from the step number (`ev-0001`, ...) for tool invocations, including dry-run steps.

## Session lifecycle and storage

```text
runs/<session-id>/
├── state.json          # SessionState: status, steps, budgets, tokens, findings
├── settings.json       # full Settings snapshot for resume/report
├── transcript.jsonl    # one JSON entry per planner step
├── findings.jsonl      # Findings appended when accepted
├── evidence/ev-XXXX.json
├── report.md
└── report.json
```

Session IDs are timestamp + slug (`YYYYMMDD-HHMMSS-name`), with a numeric suffix if needed. `SessionStore._safe_id()` rejects path traversal and unsafe characters before touching the filesystem.

Session statuses:

| Status | Meaning |
| --- | --- |
| `running` | Loop is active (transient, persisted during steps). |
| `completed` | Planner returned `finish`. |
| `max_steps_reached` | Step budget was exhausted before `finish`. Resumable with a higher `--max-steps`. |
| `budget_exhausted` | Runtime budget (`max_runtime_seconds`) was exhausted. |
| `failed` | Provider error or three consecutive invalid responses. |

`scopeplane resume` loads `state.json` and `settings.json`, keeps the original scope snapshot in state, resets status to `running`, and continues with the same `runs_dir`. Completed sessions are not modified.

## Failure handling

| Failure | Behavior |
| --- | --- |
| Provider HTTP/network error | Retried up to `provider.max_retries` for retryable statuses/errors, then the step is recorded as `provider_error`, session status `failed`, report still generated. |
| Invalid model response | Recorded as `invalid_response`; three in a row fail the session. |
| Unknown/disabled tool | Recorded as `denied`; the planner can adapt on the next step. |
| Invalid arguments | `invalid_args` with validation message; no command runs. |
| Out-of-scope target | `scope_denied` with reason; no evidence file, no command. |
| Approval denied | `approval_denied`; no command. |
| Missing binary | Step status `error`, stderr explains the missing binary. |
| Command timeout | Step status `timeout`, partial output captured. |
| Parser failure | Parsed result is `null`; raw stdout excerpt remains available. |

## Design decisions

- **No generic shell tool.** The agent can only call registered adapters with typed arguments. This keeps scope validation targets explicit and removes shell metacharacter injection from the execution path.
- **Evidence IDs are step-scoped.** Simple, deterministic, and visible in the transcript so the planner can cite them.
- **Prompt contains transcript summaries, not raw dumps.** `history_limit` and `observation_limit` bound context growth and token cost.
- **Settings snapshot per session.** Resume and report rendering work without the original config file, and reports reflect the configuration used at run time.
- **Provider protocol is tiny.** `complete(messages) -> LLMResponse`; tests and new providers do not need to touch the agent loop.
- **Dry-run does not prompt.** Since nothing executes, approval prompts are skipped and the step is marked `dry_run` with `approval_required` metadata.

## Extension points

1. **New tool adapters** — add a Pydantic args model, a `BaseTool` subclass, register it, document it, test it.
2. **New providers** — implement `Provider` or reuse `OpenAICompatibleProvider` with different `base_url`/settings.
3. **Report formats** — `report.py` returns `(markdown, json_data)`; additional renderers can consume `build_json_report()`.
4. **CLI commands** — add Typer commands in `cli.py` that compose `Settings`, `Scope`, `SessionStore`, and `Agent`.

## Known limitations

- AI-generated plans and findings can be incomplete or incorrect. Manual validation is required.
- Built-in tools are invoked as external binaries; ScopePlane does not install or sandbox them.
- Parsers normalize common output formats but are not exhaustive for every tool version.
- The scope engine works on hostnames/IPs; network-level enforcement (firewall, proxy allow lists) is the operator's responsibility.
- The agent loop is single-threaded and sequential by design.
