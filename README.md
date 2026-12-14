# ScopePlane

[![CI](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/ci.yml/badge.svg)](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/ci.yml)
[![Docs](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/docs.yml/badge.svg)](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/docs.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

**AI-native, scope-aware autonomous penetration-testing agent for authorized security research and SRC workflows.**

ScopePlane pairs an LLM planner with deterministic guardrails. The model proposes actions; ScopePlane validates every tool argument against the engagement scope and approval policy before a single command runs. Tool output is stored as evidence, findings must cite existing evidence, and every session produces a reproducible Markdown and JSON report.

> Only use ScopePlane on systems you own or are explicitly authorized to test. The scope guard is a guardrail, not a replacement for a signed engagement agreement and manual verification.

English | [简体中文](README.zh-CN.md)

## Why ScopePlane

- **Fail-closed scope guard** — allow lists support domains, wildcards (`*.example.com`), IPs, and CIDR ranges. Deny rules always win; an empty allow list denies everything.
- **Evidence-first findings** — a finding is accepted only when its `evidence_ids` point to evidence files that already exist in the session, and its target is in scope.
- **Human-in-the-loop approvals** — tool categories can require explicit approval (`--yes` enables auto-approval for a run; the default policy covers `intrusive` and `exploit`).
- **Dry-run everywhere** — every action is validated and recorded without executing commands. Perfect for reviewing a plan or running the offline demo.
- **Provider-agnostic** — any OpenAI-compatible `/chat/completions` endpoint works: OpenAI, DeepSeek, vLLM, Ollama, and gateways. A deterministic `mock` provider powers tests and demos.
- **Auditable, resumable sessions** — each session stores its state, transcript, evidence files, findings, and reports under `runs/<session-id>/`; resume after a step budget with `scopeplane resume`.
- **Engineering-grade** — strict Pydantic argument models, no-shell command execution, typed Python, pytest suite, ruff, mypy, multi-version CI, CodeQL, Dependabot, MkDocs, and Docker.
- **Bilingual documentation** — full English docs plus Simplified Chinese guides in `docs/zh-CN/` and [README.zh-CN.md](README.zh-CN.md).

## Architecture

```mermaid
flowchart LR
    CLI[CLI and config] --> AG[Agent orchestrator]
    AG -->|planning prompt| LLM[LLM provider<br/>OpenAI-compatible or mock]
    LLM -->|JSON action| AG
    AG --> SG[Scope guard]
    SG -->|in scope| AP[Approval policy]
    AP -->|approved or dry-run| TR[Tool registry]
    AP -->|needs approval| HITL[Human approval]
    HITL -->|approved| TR
    TR --> T[subfinder · httpx · nmap · nuclei · ffuf · sqlmap]
    T --> EV[Evidence store and transcript]
    EV --> AG
    EV --> RP[Markdown and JSON reports]
    AG --> SS[Session state and settings snapshot]
```

The agent loop is deliberately small and auditable:

1. Build a planning prompt from the engagement goal, scope, tool catalog, and recent transcript.
2. Ask the provider for exactly one JSON action: `run_tool`, `record_finding`, or `finish`.
3. Validate tool arguments with the tool's Pydantic model.
4. Validate every target with the scope engine (`Scope.validate`).
5. Apply the approval policy for the tool category.
6. Execute the command as an argument array (or record it in `dry_run` mode).
7. Persist evidence, transcript entries, and session state.
8. Generate `report.md` and `report.json` at the end of the session.

## Quick start

Requirements: Python 3.10+. The built-in security tools (`subfinder`, `httpx`, `nmap`, `nuclei`, `ffuf`, `sqlmap`) must be installed and on `PATH` for real (non-dry-run) executions. `scopeplane demo` needs neither API keys nor those binaries.

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"    # or: python -m pip install .

scopeplane init                       # writes scopeplane.yaml and scope.yaml
# 1. Edit scope.yaml with the assets you are authorized to test.
# 2. Edit scopeplane.yaml (provider, model, approvals, runs_dir).

export OPENAI_API_KEY="sk-..."        # PowerShell: $env:OPENAI_API_KEY = "sk-..."

scopeplane doctor
scopeplane validate-scope https://app.example.com --scope scope.yaml
scopeplane run --config scopeplane.yaml --dry-run --session-name first-look
scopeplane run --config scopeplane.yaml --session-name first-look
```

`scopeplane run` writes `runs/<session-id>/report.md` and `report.json` when the session ends. Use `--dry-run` first to review the plan, scope decisions, and generated commands without running anything.

### Offline demo

```bash
scopeplane demo --runs-dir runs
```

The demo uses a scripted mock planner and dry-run execution. It validates scope decisions, writes evidence placeholders, and produces a complete report without calling an LLM or executing external commands.

### Try the example configurations

The `examples/` directory contains ready-to-adapt configs using `examples/scope.yaml`:

```bash
scopeplane doctor --config examples/scopeplane.openai.yaml
scopeplane run --config examples/scopeplane.deepseek.yaml --dry-run
scopeplane run --config examples/scopeplane.ollama.yaml --dry-run
scopeplane run --config examples/scopeplane.mock.yaml
```

Replace the placeholder scope entries before using any real configuration.

## Built-in tools

| Tool | Category | Binary | Arguments (strict schema) | Notes |
| --- | --- | --- | --- | --- |
| `subfinder` | passive | `subfinder` | `domain` | Passive subdomain enumeration (`-silent`). |
| `httpx` | active | `httpx` | `url`, `tech_detect`, `status_code`, `title` | JSONL output parsed into structured observations. |
| `nmap` | active | `nmap` | `target`, `ports` or `top_ports`, `service_detection` | `-Pn -sV -oX -`; parsed into host/port/service records. |
| `nuclei` | active | `nuclei` | `target`, `severity`, `tags` | JSONL output; severity list is validated. |
| `ffuf` | active | `ffuf` | `url` (must contain `FUZZ`), `wordlist`, `match_codes` | A `tools.default_wordlist` can fill a missing wordlist. |
| `sqlmap` | exploit | `sqlmap` | `url` (must contain `?`), `batch`, `level`, `risk`, `technique` | Requires approval under the default policy. |

Commands are executed as argument lists (`subprocess.run`, `shell=False`). JSON/XML parsers normalize tool output, and raw output is truncated at `tools.max_output_chars` before being saved to `evidence/ev-XXXX.json`.

## Configuration

Starter `scopeplane.yaml`:

```yaml
engagement:
  name: "example-engagement"
  goal: "Map the external attack surface and identify low-risk issues for manual verification."
  scope_file: "scope.yaml"

provider:
  type: "openai"                 # openai | mock (aliases: openai-compatible, deepseek, ollama, local)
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
  enabled: ["subfinder", "httpx", "nmap", "nuclei", "ffuf", "sqlmap"]
  command_timeout_seconds: 300
  max_output_chars: 20000
  default_wordlist: null

storage:
  runs_dir: "runs"

report:
  title: "ScopePlane Security Assessment Report"
  include_scope_table: true
```

`scope.yaml`:

```yaml
allow:
  - "example.com"
  - "*.example.com"
  - "192.0.2.10"
  - "192.0.2.0/24"
deny:
  - "admin.example.com"
```

Provider keys are read from the environment variable named by `provider.api_key_env`. DeepSeek uses `base_url: https://api.deepseek.com/v1` with `model: deepseek-chat`; Ollama works with `base_url: http://127.0.0.1:11434/v1`, an empty `api_key_env`, and `json_mode: false`. See the [configuration guide](docs/configuration.md) for the full reference.

## CLI overview

| Command | Purpose |
| --- | --- |
| `scopeplane init` | Write starter `scopeplane.yaml` and `scope.yaml`. |
| `scopeplane doctor` | Validate config/scope and check provider key and tool availability. |
| `scopeplane tools list` | Show built-in tools, categories, binaries, and enabled state. |
| `scopeplane validate-scope TARGET --scope scope.yaml` | Check one target; exits `1` when denied. |
| `scopeplane run --config scopeplane.yaml` | Start a new agent session (`--dry-run`, `--yes`, `--max-steps`, `--goal`, `--session-name`). |
| `scopeplane resume SESSION_ID --runs-dir runs` | Continue a stored session (`--max-steps`, `--yes`). |
| `scopeplane report SESSION_ID --format markdown|json` | Render a report from a session (`--output PATH` supported). |
| `scopeplane demo --runs-dir runs` | Offline dry-run demo with a mock planner. |
| `scopeplane version` | Print the installed version. |

## Scope, approvals, and evidence

- **Scope rules** — domains (`example.com`), wildcard subdomains (`*.example.com`, apex excluded), IPs, and CIDR ranges. Deny rules take precedence; an empty allow list denies every target.
- **Tool categories** — `passive`, `active`, `intrusive`, `exploit`. `approvals.required_for` lists the categories that need human approval (default: `intrusive`, `exploit`). `sqlmap` is in the `exploit` category.
- **Dry-run** — validates arguments, scope, and approval metadata, records the exact command as evidence, and skips execution and approval prompts. No binary is required.
- **Approval bypass** — `--yes` (or `approvals.auto_approve: true`) skips prompts for the run. Use it only inside an authorized, pre-approved scope.
- **Evidence-first findings** — `record_finding` is rejected unless the finding target is in scope and every cited `evidence_id` exists under `runs/<session-id>/evidence/`. The model cannot record evidence-free findings.
- **Session records** — every step is appended to `transcript.jsonl`; findings go to `findings.jsonl`; tool commands and parsed outputs go to `evidence/`. Reports are generated from those records.

## Session artifacts

```text
runs/
└── 20261215-001500-first-look/
    ├── state.json          # status, step budget, token usage, findings
    ├── settings.json       # configuration snapshot (no API keys)
    ├── transcript.jsonl    # one JSON object per planner action
    ├── findings.jsonl      # validated findings
    ├── evidence/
    │   ├── ev-0001.json    # command, stdout/stderr excerpt, parsed output
    │   └── ev-0002.json
    ├── report.md
    └── report.json
```

## Project structure

```text
scopeplane/
├── src/scopeplane/
│   ├── agent.py            # planning loop, approvals, evidence, findings
│   ├── cli.py              # Typer CLI
│   ├── config.py           # Pydantic settings and scope resolution
│   ├── models.py           # Action, Finding, Observation, SessionState
│   ├── policy.py           # approval policy
│   ├── prompts.py          # system and planning prompts
│   ├── providers.py        # OpenAI-compatible and mock providers
│   ├── report.py           # Markdown/JSON report builder
│   ├── scope.py            # fail-closed scope engine
│   ├── storage.py          # session store and evidence persistence
│   └── tools.py            # argument models, commands, parsers, registry
├── tests/                  # unit and CLI tests (no network or binaries required)
├── docs/                   # English and Chinese documentation (MkDocs)
├── examples/               # provider and scope examples
├── .github/                # CI, docs, CodeQL, release, Dependabot, templates
└── pyproject.toml
```

## Documentation

- Full documentation: **https://liwenjie667-lab.github.io/scopeplane/**
- English guides in [`docs/`](docs/index.md): [Quickstart](docs/quickstart.md), [Architecture](docs/architecture.md), [Configuration](docs/configuration.md), [Tools](docs/tools.md), [Scope & Policy](docs/scope-and-policy.md), [CLI Reference](docs/cli-reference.md), [Development](docs/development.md), [FAQ](docs/faq.md)
- Chinese guides in [`docs/zh-CN/`](docs/zh-CN/index.md) and [README.zh-CN.md](README.zh-CN.md)

## Roadmap

- **v0.1.0** — foundation: scope engine, approvals, six built-in tool adapters, OpenAI-compatible and mock providers, sessions, evidence store, Markdown/JSON reports, CLI, tests, CI, docs.
- **v0.2.0** — more adapters (e.g., `whatweb`, `dnsx`, `katana`), pluggable provider profiles, richer parsers, report templates, and session listing.
- **v0.3.0** — MCP / plugin integration, multi-agent role workflows, and optional TUI.
- **v0.4.0** — signed evidence bundles, team workspaces, and policy-as-code packs.

See [ROADMAP.md](ROADMAP.md) for details.

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first.

```bash
python -m pip install -e ".[dev]"
ruff check . && ruff format --check .
mypy src
pytest -q
mkdocs build --strict
```

Good first contributions include new tool adapters (with strict argument models and parsers), provider compatibility fixes, documentation translations, and test coverage.

## Security

Report vulnerabilities in ScopePlane privately via GitHub Security Advisories or email `liwenjie667@gmail.com`. See [SECURITY.md](SECURITY.md).

ScopePlane is intended for authorized security testing only. AI-generated plans and findings can be wrong — verify findings manually before reporting them.

## License

[MIT](LICENSE) © 2026 liwenjie667-lab

## Contact

- Maintainer: liwenjie667-lab
- GitHub Issues: https://github.com/liwenjie667-lab/scopeplane/issues
- Email: liwenjie667@gmail.com
- Telegram: [@liwenjie667](https://t.me/liwenjie667)
- X / Twitter: [@liwenjiem](https://x.com/liwenjiem)
- Douyin (抖音): [抖音主页](https://www.douyin.com/user/self?from_tab_name=main&showSubTab=video&showTab=post)
- GitHub Profile: https://github.com/liwenjie667-lab
