# ScopePlane Roadmap

This roadmap describes the direction of ScopePlane. Priorities may shift based on
community feedback. Items are not commitments to specific release dates.

## v0.1.0 — Foundation (released 2026-12-15)

- [x] Fail-closed scope engine (domains, wildcards, IPs, CIDRs, deny precedence)
- [x] Planning agent loop with step/runtime budgets and JSON action contract
- [x] Evidence-first finding validation
- [x] Approval policy by tool category and `--yes` override
- [x] Dry-run mode and offline mock demo
- [x] Built-in tools: `subfinder`, `httpx`, `nmap`, `nuclei`, `ffuf`, `sqlmap`
- [x] OpenAI-compatible and mock providers
- [x] Session store, transcript, evidence files, Markdown/JSON reports
- [x] CLI: `init`, `doctor`, `tools list`, `validate-scope`, `run`, `resume`, `report`, `demo`, `version`
- [x] Tests, lint, type checks, CI, CodeQL, Dependabot, docs site, Docker

## v0.2.0 — Tool breadth and operator experience

- [x] `dnsx` and `katana` adapters (strict schemas and JSONL parsers)
- [ ] Additional adapters: `whatweb`, `naabu`, `testssl` (subject to strict schemas)
- [x] Session listing (`scopeplane sessions list`)
- [ ] Session diffing and report comparisons
- [ ] Rich HTML report template and SARIF/JSON export for findings
- [ ] Configurable per-tool limits and approval rules in a dedicated policy section
- [ ] Optional wordlist resolution checks and bundled small wordlists
- [ ] Better provider compatibility options (headers, organization, custom JSON field paths)
- [ ] Windows and Linux installation notes with CI smoke tests for the CLI

## v0.3.0 — Extensibility

- [ ] Plugin API for tool adapters and parsers (entry points)
- [ ] MCP client support for external tools and data sources
- [ ] Multi-agent workflow mode (recon, analyst, reporter) with shared evidence store
- [ ] Optional terminal UI for session monitoring and approval flows
- [ ] Programmatic Python API documentation

## v0.4.0 — Team workflows

- [ ] Signed evidence bundles for audit and reproducibility
- [ ] Team workspaces and session export/import
- [ ] Policy-as-code packs (SRC / engagement presets built from scope allow lists)
- [ ] Integration examples for CI-based authorized security checks

## Non-goals

- Unattended exploitation against out-of-scope systems.
- Bypassing authorization, terms of service, or platform protections.
- Generic unrestricted shell execution inside the agent loop.
- Storing API keys in configuration files or session artifacts.
