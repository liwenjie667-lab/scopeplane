# Roadmap

This page describes the planned direction of ScopePlane. Priorities may change based on feedback; items are not commitments to specific dates.

## v0.1.0 — Foundation (released 2026-12-15)

- [x] Fail-closed scope engine (domains, wildcards, IPs, CIDRs, deny precedence)
- [x] Planning agent loop with step/runtime budgets and a JSON action contract
- [x] Evidence-first finding validation
- [x] Approval policy by tool category and `--yes` override
- [x] Dry-run mode and offline mock demo
- [x] Built-in tools: `subfinder`, `httpx`, `nmap`, `nuclei`, `ffuf`, `sqlmap`
- [x] OpenAI-compatible and mock providers
- [x] Session store, transcript, evidence files, Markdown/JSON reports
- [x] CLI: `init`, `doctor`, `tools list`, `validate-scope`, `run`, `resume`, `report`, `demo`, `version`
- [x] Tests, ruff, mypy, CI, CodeQL, Dependabot, MkDocs docs site, Docker
- [x] Bilingual documentation (English and Simplified Chinese)

## v0.2.0 — Tool breadth and operator experience

- [x] `dnsx` and `katana` adapters (strict schemas and JSONL parsers)
- [ ] Additional adapters: `whatweb`, `naabu`, `testssl` (each with strict schemas and parsers)
- [x] Session listing (`scopeplane sessions list`)
- [ ] Session comparison and report diffs
- [ ] Rich HTML report template and SARIF export
- [ ] Dedicated policy section for per-tool approval and limits
- [ ] Wordlist path validation and bundled small wordlists
- [ ] More provider compatibility options (custom headers, organization, JSON field paths)
- [ ] CLI smoke tests on Windows and Linux CI runners

## v0.3.0 — Extensibility

- [ ] Plugin API for tool adapters and parsers via Python entry points
- [ ] MCP client support for external tools and data sources
- [ ] Multi-agent workflow mode (recon, analyst, reporter) with a shared evidence store
- [ ] Optional terminal UI for session monitoring and approval flows
- [ ] Programmatic Python API documentation

## v0.4.0 — Team workflows

- [ ] Signed evidence bundles for audit and reproducibility
- [ ] Team workspaces and session export/import
- [ ] Policy-as-code packs with reusable SRC/engagement presets
- [ ] Examples for authorized CI-based security checks

## Non-goals

- Unattended exploitation of out-of-scope systems.
- Bypassing authorization, terms of service, or platform protections.
- A generic unrestricted shell tool inside the agent loop.
- Storing API keys in configuration files or session artifacts.
