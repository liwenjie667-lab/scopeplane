# FAQ

## General

### Is ScopePlane a fully autonomous exploitation tool?

No. ScopePlane is an AI-assisted planning and execution loop with deterministic guardrails. It can run recon and active scanning tools, and it can run `sqlmap` only with approval (or `--yes` / `auto_approve`). The model proposes actions; scope validation, strict argument schemas, approval policy, and evidence rules decide what is allowed. Findings require manual verification.

### Who is it for?

Security engineers, SRC/bug-bounty researchers, and labs that want an auditable, scope-aware AI agent workflow without giving up deterministic controls. It is not designed for unattended testing of systems you are not authorized to test.

### Does it work without an API key?

Yes. Two offline modes work without keys:

```bash
scopeplane demo --runs-dir runs
scopeplane run --config examples/scopeplane.mock.yaml
```

The `mock` provider is scripted/deterministic. Real planning requires an OpenAI-compatible endpoint.

### Which LLM providers work?

Any endpoint exposing an OpenAI-compatible `POST /chat/completions` API: OpenAI, DeepSeek, Azure OpenAI-compatible gateways, vLLM, Ollama, LM Studio, and similar. Configure `provider.base_url`, `model`, `api_key_env`, and `json_mode`. For local endpoints set `api_key_env: ""` and often `json_mode: false`.

### Does ScopePlane send my scope or tool output to the LLM provider?

Yes — planning prompts include the goal, scope lists, tool catalog, and a bounded slice of the transcript/observation text (`history_limit`, `observation_limit`). Raw evidence files stay local under `runs/`, but excerpts are sent to your configured provider. Use a local model if engagement data must stay on-device.

## Installation and tools

### Why do I get `Tool binary not found: nmap`?

The tool is enabled but the binary is not installed or not on `PATH`. Install it, or use `--dry-run` (which does not require binaries). `scopeplane doctor` shows which binaries are available.

### Do I need to install all six tools?

No. Set `tools.enabled` to the tools you have installed. The planner only sees enabled tools, and other tool names are rejected.

### Why does `scopeplane doctor` warn that my API key is not set?

`doctor` checks the environment variable named by `provider.api_key_env`. Set that variable in the same shell, or use a `mock` provider or local endpoint. Dry-run planning still requires a working provider; only `demo`/`mock` works without one.

### Can I use a custom wordlist with `ffuf`?

Pass it in the action args (`"wordlist": "path/to/list.txt"`), or configure `tools.default_wordlist` and omit the arg; ScopePlane injects the default before argument validation.

## Running sessions

### What is the difference between dry-run and real runs?

| | Dry-run | Real run |
| --- | --- | --- |
| Validates args and scope | Yes | Yes |
| Builds command | Yes | Yes |
| Requires tool binary | No | Yes |
| Executes subprocess | No | Yes |
| Asks approval for exploit/intrusive | No (metadata recorded) | Yes, unless `--yes` / `auto_approve` |
| Writes evidence | Placeholder with command | Output, exit code, parsed result |

### How do I control cost and step count?

- `agent.max_steps` / `--max-steps`
- `agent.max_runtime_seconds`
- `agent.history_limit` and `agent.observation_limit`
- `provider.max_tokens`

Token usage is tracked per session (`prompt_tokens`, `completion_tokens`).

### How do I resume a session?

```bash
scopeplane resume <session-id> --runs-dir runs --max-steps 40
```

The CLI loads the session's stored settings snapshot and scope. Pass `--yes` to auto-approve approval-required steps.

### Why was my finding rejected?

Possible statuses:

- `invalid_finding`: missing evidence IDs, unknown evidence ID, or model validation errors (missing title/target/description, invalid severity/confidence).
- `scope_denied`: finding target is outside the allow list or matches a deny rule.

Findings must cite existing evidence files from tool steps in the same session.

## Reports and output

### Where are reports written?

`runs/<session-id>/report.md` and `runs/<session-id>/report.json` at the end of a session. You can also render ad hoc with:

```bash
scopeplane report <session-id> --format json --output report.json
```

### Why does a dry-run report show zero findings?

Dry-run steps produce placeholder evidence with command arguments but no actual tool output. The planner cannot legitimately cite evidence of a vulnerability that was never observed. Use real runs with approval for evidence-based findings.

### Does the report contain sensitive data?

Reports include scope, commands, target names, finding text, and evidence IDs. Evidence files include stdout/stderr excerpts. Treat the entire `runs/` directory as sensitive.

## Development and troubleshooting

### Provider returns HTTP 400 about `response_format`

Your endpoint may not support JSON mode. Set `provider.json_mode: false`; ScopePlane still instructs the model to return JSON and parses fenced JSON.

### The model keeps returning invalid actions

ScopePlane records `invalid_response` steps and stops after three consecutive failures with status `failed`. Check that the model follows the JSON contract, try a stronger model, or lower `temperature`. Inspect `transcript.jsonl` for the raw response.

### How do I add a new tool or provider?

See [Built-in Tools](tools.md#adding-a-new-tool-adapter) and [Development](development.md).

### Why is there no generic shell tool?

Scope validation needs explicit target extraction, and argument-array commands remove shell metacharacter injection. New capabilities should be added as typed adapters with `targets()` and `build_command()`.

### Does it run on Windows?

Yes. The CLI and tests are pure Python and work on Windows PowerShell, Linux, and macOS. Security tool binaries must be installed separately and available on `PATH`. Paths in YAML may use forward slashes.
