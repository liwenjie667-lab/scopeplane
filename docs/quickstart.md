# Quickstart

This guide takes you from zero to a first dry-run and a first real session.

## 1. Requirements

- Python **3.10+** (3.11 or 3.12 recommended)
- An OpenAI-compatible LLM endpoint and API key (OpenAI, DeepSeek, a gateway, or a local Ollama/vLLM server)
- Optional but required for real executions: the security tool binaries you enable (`subfinder`, `dnsx`, `httpx`, `nmap`, `nuclei`, `katana`, `ffuf`, `sqlmap`) on `PATH`

`scopeplane demo` works without an API key and without those binaries.

## 2. Install

From source:

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"    # development install
# or for a plain install:
python -m pip install .
```

Verify the CLI:

```bash
scopeplane version
scopeplane --help
scopeplane tools list
```

## 3. Initialize configuration files

```bash
scopeplane init
```

This writes two files into the current directory:

- `scopeplane.yaml` — engagement, provider, agent, approvals, tools, storage, and report settings
- `scope.yaml` — the authorization scope (`allow` and `deny` lists)

When files already exist, `scopeplane init` skips them; pass `--force` to overwrite.

## 4. Define the scope

Edit `scope.yaml` and list only assets you are authorized to test:

```yaml
allow:
  - "example.com"
  - "*.example.com"
  - "192.0.2.10"
  - "192.0.2.0/24"
deny:
  - "admin.example.com"
```

Scope rules:

- `example.com` matches only the apex domain.
- `*.example.com` matches subdomains (not the apex).
- `192.0.2.10` matches one IP; `192.0.2.0/24` matches a CIDR range.
- Deny rules always take precedence.
- An empty allow list denies every target.

Check a target before running anything:

```bash
scopeplane validate-scope https://app.example.com --scope scope.yaml
scopeplane validate-scope https://admin.example.com --scope scope.yaml   # exits 1
```

## 5. Configure the provider

Edit `scopeplane.yaml`:

```yaml
engagement:
  name: "my-engagement"
  goal: "Map the external attack surface and identify low-risk issues for manual verification."
  scope_file: "scope.yaml"

provider:
  type: "openai"
  model: "gpt-4o-mini"
  base_url: "https://api.openai.com/v1"
  api_key_env: "OPENAI_API_KEY"
  json_mode: true

agent:
  dry_run: true
  max_steps: 24

approvals:
  required_for: ["intrusive", "exploit"]
  auto_approve: false
```

Set the API key in the environment (the key itself never goes into the YAML file):

```bash
export OPENAI_API_KEY="sk-..."
```

PowerShell:

```powershell
$env:OPENAI_API_KEY = "sk-..."
```

Example provider profiles:

| Provider | `type` | `base_url` | `model` | `api_key_env` | `json_mode` |
| --- | --- | --- | --- | --- | --- |
| OpenAI | `openai` | `https://api.openai.com/v1` | `gpt-4o-mini` | `OPENAI_API_KEY` | `true` |
| DeepSeek | `openai` | `https://api.deepseek.com/v1` | `deepseek-chat` | `DEEPSEEK_API_KEY` | `true` |
| Ollama | `openai` | `http://127.0.0.1:11434/v1` | e.g. `qwen2.5:14b-instruct` | `""` | `false` |
| vLLM / local | `openai` | `http://127.0.0.1:8000/v1` | your served model | `""` or your key env | provider dependent |
| Offline tests | `mock` | — | `mock-planner` | — | — |

Ready-to-edit files are in `examples/` (`scopeplane.openai.yaml`, `scopeplane.deepseek.yaml`, `scopeplane.ollama.yaml`, `scopeplane.mock.yaml`).

## 6. Run diagnostics

```bash
scopeplane doctor --config scopeplane.yaml
```

`doctor` validates the configuration and scope, reports whether the provider key environment variable is set, and lists each built-in tool with its category, binary, installed state, and enabled state.

## 7. First dry-run

```bash
scopeplane run --config scopeplane.yaml --dry-run --session-name first-look
```

In dry-run mode ScopePlane:

- asks the planner for actions,
- validates tool arguments and scope,
- builds the exact command line,
- writes a placeholder evidence file `evidence/ev-XXXX.json` containing the command,
- does not execute commands, does not require tool binaries, and skips approval prompts.

Review the generated report:

```bash
scopeplane report <session-id> --runs-dir runs
```

## 8. First real session

Set `agent.dry_run: false` in `scopeplane.yaml` (or omit `--dry-run`):

```bash
scopeplane run --config scopeplane.yaml --session-name first-live
```

When the planner proposes an `intrusive` or `exploit` tool (for example `sqlmap`), ScopePlane prints the tool, category, and command and asks for approval:

```text
Approval required (category: exploit)
  Tool: sqlmap
  Command: sqlmap -u 'https://app.example.com/item?id=1' --batch --level 1 --risk 1
Execute this action? [y/N]:
```

- Default answer is **no**.
- `--yes` (or `approvals.auto_approve: true`) approves automatically for the run. Use only inside a pre-approved scope.
- If the tool binary is missing, the step is recorded with status `error` and `stderr` explains which binary is missing.

## 9. Install the security tools

ScopePlane does not bundle third-party scanners. Install the binaries you plan to enable and make sure they are on `PATH`. Common installation methods:

```bash
# Go-based tools (subfinder, dnsx, httpx, nuclei, katana, ffuf)
go install github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
go install github.com/projectdiscovery/dnsx/cmd/dnsx@latest
go install github.com/projectdiscovery/httpx/cmd/httpx@latest
go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest
go install github.com/projectdiscovery/katana/cmd/katana@latest
go install github.com/ffuf/ffuf/v2@latest

# Distribution packages (names vary by distribution)
sudo apt install nmap sqlmap
```

Check availability with `scopeplane doctor` or `scopeplane tools list`.

## 10. Offline demo

```bash
scopeplane demo --runs-dir runs
```

The demo uses a scripted mock planner with dry-run execution. It plans a `subfinder` step and an `httpx` step, then finishes. It is a fast way to verify the installation and inspect the report format.

## 11. Resume a session

If a run stops because of `max_steps` or the runtime budget:

```bash
scopeplane resume <session-id> --runs-dir runs --max-steps 40
```

The settings snapshot stored in the session is reused, so you do not need to pass the config file again. Pass `--yes` to auto-approve actions that require approval.

## 12. Where results live

```text
runs/<session-id>/
├── state.json          # status, step budget, token usage, findings
├── settings.json       # configuration snapshot (no API keys)
├── transcript.jsonl    # one JSON object per action
├── findings.jsonl      # validated findings
├── evidence/           # ev-0001.json, ...
├── report.md
└── report.json
```

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `API key environment variable '...' is not set` | Set the variable named by `provider.api_key_env`, or use a local endpoint / `mock` provider. |
| Provider rejects `response_format` | Set `provider.json_mode: false` (common for local servers). |
| `Tool binary not found: nmap` | Install the binary and ensure it is on `PATH`, or use `--dry-run`. |
| Planner keeps proposing out-of-scope targets | Review `scope.yaml` and prompt/transcript; the scope guard blocks execution, but the model should also be guided by a precise goal. |
| Finding rejected with `invalid_finding` | Findings require at least one existing `evidence_id`; let the planner run a tool first. |
| Step budget reached | Use `scopeplane resume <session-id> --max-steps N`. |

## Next steps

- Read [Architecture](architecture.md) to understand the planning loop and storage.
- Read [Configuration](configuration.md) for every field and default.
- Read [Scope & Policy](scope-and-policy.md) for approval and evidence semantics.
