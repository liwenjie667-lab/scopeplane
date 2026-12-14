# ScopePlane

**AI-native, scope-aware autonomous penetration-testing agent for authorized security research and SRC workflows.**

ScopePlane combines an LLM planner with deterministic engineering guardrails. The model proposes the next action; ScopePlane validates every tool argument against the engagement scope and approval policy before anything executes. Tool output is stored as evidence, findings must cite existing evidence, and every session produces a reproducible Markdown and JSON report.

!!! warning "Authorized testing only"
    Use ScopePlane only on systems you own or are explicitly authorized to test. The scope guard is a guardrail, not a substitute for a signed engagement agreement and manual verification.

## Core capabilities

| Capability | What it means in practice |
| --- | --- |
| Fail-closed scope guard | Allow lists support domains, wildcard subdomains, IPs, and CIDRs; deny rules win; empty allow lists deny everything. |
| Evidence-first findings | `record_finding` requires in-scope targets and `evidence_ids` that already exist in the session. |
| Approval policy | Tool categories (`passive`, `active`, `intrusive`, `exploit`) can require human approval; `--yes` overrides per run. |
| Dry-run | Validates arguments and scope, records exact commands as evidence, and skips execution and approval prompts. |
| Provider agnostic | Any OpenAI-compatible `/chat/completions` endpoint plus a deterministic mock provider for tests and demos. |
| Auditable sessions | State, settings snapshot, transcript, findings, evidence files, and reports live under `runs/<session-id>/`. |
| Resumable runs | Continue from a step or runtime budget limit with `scopeplane resume`. |
| Engineering setup | Typed Python, pytest, ruff, mypy, multi-version CI, CodeQL, Dependabot, MkDocs, Docker, issue/PR templates. |

## How a run works

1. Load `scopeplane.yaml` and resolve the scope from `--scope`, inline `scope.allow`, or `engagement.scope_file`.
2. Build a planning prompt with the goal, scope, tool catalog, and recent transcript.
3. Ask the provider for one JSON action: `run_tool`, `record_finding`, or `finish`.
4. Validate tool arguments with strict Pydantic models.
5. Validate every target with the scope engine.
6. Apply the approval policy, then execute the command as an argument list (or record it in dry-run mode).
7. Persist evidence, transcript entries, and state.
8. Generate `report.md` and `report.json` when the session ends.

## Built-in tools

| Tool | Category | Output parsing | Approval by default |
| --- | --- | --- | --- |
| `subfinder` | passive | line list | no |
| `dnsx` | passive | JSONL | no |
| `httpx` | active | JSONL | no |
| `nmap` | active | Nmap XML | no |
| `nuclei` | active | JSONL | no |
| `katana` | active | JSONL | no |
| `ffuf` | active | line list | no |
| `sqlmap` | exploit | line list | yes |

See [Built-in Tools](tools.md) for arguments, commands, and examples.

## Documentation map

| Guide | What you will find |
| --- | --- |
| [Quickstart](quickstart.md) | Install, initialize, configure a provider, run a dry-run, run a live session, inspect reports. |
| [Architecture](architecture.md) | Components, data flow, action contract, storage layout, design decisions. |
| [Configuration](configuration.md) | Every configuration field, provider profiles, scope precedence, defaults. |
| [Built-in Tools](tools.md) | Tool schemas, generated commands, parsers, and how to add a new adapter. |
| [Scope & Policy](scope-and-policy.md) | Scope grammar, approval classes, evidence rules, audit model. |
| [CLI Reference](cli-reference.md) | Every command, option, exit code, and example. |
| [Development](development.md) | Local setup, tests, lint, type check, docs, release process. |
| [Roadmap](roadmap.md) | Planned releases and non-goals. |
| [FAQ](faq.md) | Common questions and troubleshooting. |

Chinese documentation is available in the **简体中文** section of the navigation.

## Install in one minute

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"
scopeplane demo --runs-dir runs
```

The offline demo needs no API key and no security tool binaries. For real sessions, read the [Quickstart](quickstart.md).

## Project status

ScopePlane is at **v0.1.0** (initial foundation release). The project is MIT licensed. Contributions are welcome — see [Development](development.md).

## Contact

- GitHub: [@liwenjie667-lab](https://github.com/liwenjie667-lab)
- Email: liwenjie667@gmail.com
- Telegram: [@liwenjie667](https://t.me/liwenjie667)
- X / Twitter: [@liwenjiem](https://x.com/liwenjiem)
- Douyin (抖音): [抖音主页](https://www.douyin.com/user/self?from_tab_name=main&showSubTab=video&showTab=post)
