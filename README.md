<div align="center">

# ScopePlane

**AI-native, scope-aware autonomous penetration-testing agent for authorized security research and SRC workflows.**

<sub>LLM planning · deterministic guardrails · evidence-first reporting</sub>

<br/>

[![CI](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/ci.yml/badge.svg)](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/ci.yml)
[![Docs](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/docs.yml/badge.svg)](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/docs.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Ruff](https://img.shields.io/badge/lint-ruff-46a2f1.svg)](https://github.com/astral-sh/ruff)
[![mypy](https://img.shields.io/badge/type--checked-mypy-blue.svg)](https://mypy-lang.org/)

<br/>

[Quick start](#quick-start) · [Features](#why-scopeplane) · [Tools](#built-in-tools) · [CLI](#cli-overview) · [Documentation](#documentation) · [Roadmap](#roadmap) · [简体中文](README.zh-CN.md)

</div>

## Contact

- Maintainer: liwenjie667-lab
- GitHub Issues: https://github.com/liwenjie667-lab/scopeplane/issues
- Email: liwenjie667@gmail.com
- Telegram: [@liwenjie667](https://t.me/liwenjie667)
- X / Twitter: [@liwenjiem](https://x.com/liwenjiem)
- Douyin (抖音): [抖音主页](https://www.douyin.com/user/self?from_tab_name=main&showSubTab=video&showTab=post)
- GitHub Profile: https://github.com/liwenjie667-lab

---

## 简体中文速览

ScopePlane 是面向授权渗透测试、安全研究与 SRC 场景的 **AI 原生、范围感知自主安全测试智能体**：LLM 规划器只负责提出下一步动作，确定性的范围守卫与审批策略会在任何命令执行前校验全部工具参数；工具输出自动落盘为证据，漏洞发现必须引用已存在的证据，每个会话都会生成可复现的 Markdown / JSON 报告。

**核心特性**

- **默认拒绝的范围守卫**：支持域名、通配子域（`*.example.com`，不含根域）、IP 与 CIDR；deny 规则优先，allow 为空时拒绝所有目标，格式错误的规则在加载时即被拒绝。
- **证据优先的发现**：`record_finding` 必须引用会话中已存在的 `evidence_ids`，且目标必须在范围内。
- **人机协同审批**：默认 `intrusive`、`exploit` 类别需要人工审批，`--yes` 可在单次运行中自动批准。
- **全流程 dry-run**：只校验并记录完整命令，不执行任何外部程序，也不依赖工具二进制。
- **供应商无关**：兼容任意 OpenAI `/chat/completions` 接口（OpenAI、DeepSeek、vLLM、Ollama 等），内置 `mock` 供应商用于测试与演示。
- **可审计、可恢复**：状态、转录、证据与报告保存在 `runs/<session-id>/`，支持 `scopeplane resume` 与 `scopeplane sessions list`。

**内置工具**：`subfinder`、`dnsx`、`httpx`、`nmap`、`nuclei`、`katana`、`ffuf`、`sqlmap`（严格参数模型 + 无 shell 执行）。

**快速开始**

```bash
python -m pip install -e ".[dev]"
scopeplane init
scopeplane demo --runs-dir runs          # 无需 API Key 或外部工具
scopeplane run --config scopeplane.yaml --dry-run
```

完整中文文档见 [README.zh-CN.md](README.zh-CN.md) 与 [`docs/zh-CN/`](docs/zh-CN/index.md)。

---

> [!WARNING]
> **Authorized use only.** Use ScopePlane only on systems you own or are explicitly authorized to test. The scope guard is a guardrail, not a replacement for a signed engagement agreement and manual verification.

ScopePlane pairs an LLM planner with deterministic guardrails. The model proposes actions; ScopePlane validates every tool argument against the engagement scope and approval policy **before a single command runs**. Tool output is stored as evidence, findings must cite existing evidence, and every session produces a reproducible Markdown and JSON report.

```text
plan ─► validate scope ─► approval policy ─► execute (no shell) ─► evidence ─► report
```

## Contents

- [Contact](#contact)
- [简体中文速览](#简体中文速览)
- [Why ScopePlane](#why-scopeplane)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Built-in tools](#built-in-tools)
- [Configuration](#configuration)
- [CLI overview](#cli-overview)
- [Scope, approvals, and evidence](#scope-approvals-and-evidence)
- [Session artifacts](#session-artifacts)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Security](#security)
- [License](#license)
- [Contact](#contact)

## Why ScopePlane

### Safety by construction

- **Fail-closed scope guard** — allow lists support domains, wildcards (`*.example.com`), IPs, and CIDR ranges. Deny rules always win; an empty allow list denies everything, and malformed rules are rejected at load time.
- **Evidence-first findings** — a finding is accepted only when its `evidence_ids` point to evidence files that already exist in the session, and its target is in scope.
- **Human-in-the-loop approvals** — tool categories can require explicit approval. The default policy covers `intrusive` and `exploit`; `--yes` enables auto-approval for a single run.
- **No-shell execution** — every command is built from a strict Pydantic argument model and executed as an argument array (`subprocess.run`, `shell=False`).

### Workflow

- **Dry-run everywhere** — every action is validated and recorded without executing commands. Perfect for reviewing a plan or running the offline demo.
- **Provider-agnostic** — any OpenAI-compatible `/chat/completions` endpoint works: OpenAI, DeepSeek, vLLM, Ollama, and gateways. A deterministic `mock` provider powers tests and demos.
- **Auditable, resumable sessions** — each session stores its state, transcript, evidence files, findings, and reports under `runs/<session-id>/`; resume after a step budget with `scopeplane resume`.
- **Inspectable history** — `scopeplane sessions list` shows every stored run, and `scopeplane report` re-renders Markdown or JSON at any time.

### Engineering

- Strict typed Python (Pydantic v2), pytest suite, ruff, mypy, multi-version CI, CodeQL, Dependabot, MkDocs site, and Docker.
- Bilingual documentation — full English guides plus Simplified Chinese in `docs/zh-CN/` and [README.zh-CN.md](README.zh-CN.md).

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
    TR --> T[subfinder · dnsx · httpx · nmap · nuclei · katana · ffuf · sqlmap]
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

> **Requirements:** Python 3.10+. The security tool binaries (`subfinder`, `dnsx`, `httpx`, `nmap`, `nuclei`, `katana`, `ffuf`, `sqlmap`) must be on `PATH` for real (non-dry-run) executions. `scopeplane demo` needs neither API keys nor those binaries.

### Install

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"    # or: python -m pip install .
```

### Configure and run

```bash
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

No API key or binaries required — the scripted mock planner still validates scope decisions, writes evidence placeholders, and produces a complete report.

```bash
scopeplane demo --runs-dir runs
scopeplane sessions list --runs-dir runs
```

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
| `dnsx` | passive | `dnsx` | `domain`, `record_types` | DNS resolution with JSONL output. |
| `httpx` | active | `httpx` | `url`, `tech_detect`, `status_code`, `title` | JSONL output parsed into structured observations. |
| `nmap` | active | `nmap` | `target`, `ports` or `top_ports`, `service_detection` | `-Pn -sV -oX -`; parsed into host/port/service records. |
| `nuclei` | active | `nuclei` | `target`, `severity`, `tags` | JSONL output; severity list is validated. |
| `katana` | active | `katana` | `url`, `depth`, `js_crawl` | Web crawling/endpoint discovery with JSONL output. |
| `ffuf` | active | `ffuf` | `url` (must contain `FUZZ`), `wordlist`, `match_codes` | A `tools.default_wordlist` can fill a missing wordlist. |
| `sqlmap` | exploit | `sqlmap` | `url` (must contain `?`), `batch`, `level`, `risk`, `technique` | Requires approval under the default policy. |

Commands are executed as argument lists (`subprocess.run`, `shell=False`). JSON/XML parsers normalize tool output, and raw output is truncated at `tools.max_output_chars` before being saved to `evidence/ev-XXXX.json`. See the [tool reference](docs/tools.md) for every argument and generated command.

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
  enabled: ["subfinder", "dnsx", "httpx", "nmap", "nuclei", "katana", "ffuf", "sqlmap"]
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
| `scopeplane sessions list` | List stored sessions, newest first (`--json` supported). |
| `scopeplane validate-scope TARGET --scope scope.yaml` | Check one target; exits `1` when denied. |
| `scopeplane run --config scopeplane.yaml` | Start a new agent session (`--dry-run`, `--yes`, `--max-steps`, `--goal`, `--session-name`). |
| `scopeplane resume SESSION_ID --runs-dir runs` | Continue a stored session (`--max-steps`, `--yes`). |
| `scopeplane report SESSION_ID --format markdown\|json` | Render a report from a session (`--output PATH` supported). |
| `scopeplane demo --runs-dir runs` | Offline dry-run demo with a mock planner. |
| `scopeplane version` | Print the installed version. |

## Scope, approvals, and evidence

| Area | Behavior |
| --- | --- |
| **Scope rules** | Domains (`example.com`), wildcard subdomains (`*.example.com`, apex excluded), IPs, and CIDR ranges. Deny rules take precedence; an empty allow list denies every target; malformed rules are rejected at load time. |
| **Tool categories** | `passive`, `active`, `intrusive`, `exploit`. `approvals.required_for` lists the categories that need human approval (default: `intrusive`, `exploit`). `sqlmap` is in the `exploit` category. |
| **Dry-run** | Validates arguments, scope, and approval metadata, records the exact command as evidence, and skips execution and approval prompts. No binary is required. |
| **Approval bypass** | `--yes` (or `approvals.auto_approve: true`) skips prompts for the run. Use it only inside an authorized, pre-approved scope. |
| **Evidence-first findings** | `record_finding` is rejected unless the finding target is in scope and every cited `evidence_id` exists under `runs/<session-id>/evidence/`. The model cannot record evidence-free findings. |
| **Session records** | Every step is appended to `transcript.jsonl`; findings go to `findings.jsonl`; tool commands and parsed outputs go to `evidence/`. Reports are generated from those records. |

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

| Start here | Deep dive |
| --- | --- |
| [Quickstart](docs/quickstart.md) | [Architecture](docs/architecture.md) |
| [Configuration](docs/configuration.md) | [Built-in tools](docs/tools.md) |
| [Scope & policy](docs/scope-and-policy.md) | [CLI reference](docs/cli-reference.md) |
| [Development](docs/development.md) | [FAQ](docs/faq.md) |

- Full documentation: **https://liwenjie667-lab.github.io/scopeplane/**
- English guides in [`docs/`](docs/index.md)
- Chinese guides in [`docs/zh-CN/`](docs/zh-CN/index.md) and [README.zh-CN.md](README.zh-CN.md)

## Roadmap

- **v0.1.0** — foundation: scope engine, approvals, six built-in tool adapters, OpenAI-compatible and mock providers, sessions, evidence store, Markdown/JSON reports, CLI, tests, CI, docs.
- **v0.2.0** *(in progress)* — `dnsx` and `katana` adapters plus `scopeplane sessions list` shipped; more adapters (`whatweb`, `naabu`, `testssl`), HTML/SARIF reports, provider profiles, and session diffing next.
- **v0.3.0** — plugin API, MCP integration, multi-agent role workflows, and an optional TUI.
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
