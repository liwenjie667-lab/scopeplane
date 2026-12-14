# Changelog

All notable changes to ScopePlane are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `dnsx` (passive) and `katana` (active) tool adapters with strict Pydantic argument models, command builders, and JSONL parsers; both are enabled by default.
- `scopeplane sessions list` command (with `--json`) that lists stored sessions newest-first.
- Scope-rule validation: malformed allow/deny rules (invalid wildcards, invalid CIDRs, whitespace, or a leading `-`) are rejected at load time with a descriptive error.

### Changed

- Added maintainer contact channels (Telegram, X/Twitter, Douyin) to README, documentation index, and package metadata.

## [0.1.0] - 2026-12-15

### Added

- Fail-closed scope engine supporting exact domains, wildcard subdomains, IPs, and CIDR ranges, with deny precedence and empty-allow denial.
- Agent orchestration loop with `run_tool`, `record_finding`, and `finish` actions, step/runtime budgets, and resumable sessions.
- Evidence-first finding validation: findings must reference existing evidence files and in-scope targets.
- Approval policy by tool category (`passive`, `active`, `intrusive`, `exploit`) with CLI `--yes` override.
- Dry-run mode that validates actions and records commands without executing tools.
- Built-in tool adapters with strict Pydantic argument models, command builders, and parsers:
  - `subfinder` (passive)
  - `httpx` (active, JSONL parser)
  - `nmap` (active, XML parser)
  - `nuclei` (active, JSONL parser)
  - `ffuf` (active, FUZZ placeholder validation)
  - `sqlmap` (exploit, approval required by default)
- OpenAI-compatible provider with retries and JSON mode, plus a deterministic `mock` provider for tests and demos.
- Session store with `state.json`, `settings.json`, `transcript.jsonl`, `findings.jsonl`, evidence files, and Markdown/JSON reports.
- Typer CLI: `init`, `doctor`, `tools list`, `validate-scope`, `run`, `resume`, `report`, `demo`, `version`.
- Example configurations for OpenAI, DeepSeek, Ollama, a mock run, and a sample scope file.
- Test suite covering scope matching, tool schemas/commands/parsers, policy, config loading, agent loop, approvals, evidence validation, resume, reports, and CLI.
- Engineering setup: `pyproject.toml`, ruff, mypy, pytest, pre-commit, Dockerfile, docker-compose, Makefile.
- GitHub automation: CI (Python 3.10-3.13), MkDocs docs deployment, CodeQL, release workflow, Dependabot, issue and PR templates.
- Bilingual documentation: English docs under `docs/`, Chinese docs under `docs/zh-CN/`, plus `README.md` and `README.zh-CN.md`.

[Unreleased]: https://github.com/liwenjie667-lab/scopeplane/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/liwenjie667-lab/scopeplane/releases/tag/v0.1.0
