# CLI Reference

Entry point: `scopeplane` (installed from `scopeplane.cli:main`). `python -m scopeplane` is also supported.

```bash
scopeplane --help
scopeplane <command> --help
```

## `scopeplane version`

Print the installed version.

```bash
scopeplane version
# scopeplane 0.1.0
```

## `scopeplane init`

Write starter configuration files.

```bash
scopeplane init [--dir PATH] [--force]
```

| Option | Default | Description |
| --- | --- | --- |
| `--dir`, `-d` | `.` | Directory to write `scopeplane.yaml` and `scope.yaml` into. |
| `--force` | false | Overwrite existing files. Without it, existing files are skipped. |

## `scopeplane doctor`

Validate configuration and scope, inspect provider settings and tool availability.

```bash
scopeplane doctor [--config PATH] [--scope PATH]
```

| Option | Default | Description |
| --- | --- | --- |
| `--config`, `-c` | `scopeplane.yaml` | Configuration file. |
| `--scope`, `-s` | scope from config | Override scope file. |

Outputs:

- configuration/scope load status,
- provider type, model, base URL, API key environment variable and whether it is set,
- a warning when a remote provider key is missing,
- a table of built-in tools (`Tool`, `Category`, `Binary`, `Installed`, `Enabled`),
- the configured runs directory.

Exit code is `1` on configuration or scope errors.

## `scopeplane tools list`

List built-in tools and their state.

```bash
scopeplane tools list [--config PATH]
```

Columns: Tool, Category, Binary, Installed, Enabled, Description. Without `--config`, default settings are used for the Enabled column.

## `scopeplane sessions list`

List stored sessions, newest first by update time.

```bash
scopeplane sessions list [--runs-dir runs] [--json]
```

| Option | Default | Description |
| --- | --- | --- |
| `--runs-dir` | `runs` | Directory containing session subdirectories. |
| `--json` | false | Print a JSON array instead of a table. |

Columns: Session, Name, Status, Steps, Findings, Dry run, Updated. Unreadable session directories are skipped.

## `scopeplane validate-scope`

Check one target against a scope file.

```bash
scopeplane validate-scope TARGET [--scope PATH]
```

| Argument/Option | Default | Description |
| --- | --- | --- |
| `TARGET` | required | URL, hostname, or IP address. |
| `--scope`, `-s` | `scope.yaml` | Scope YAML file. |

Examples:

```bash
scopeplane validate-scope https://api.example.com --scope scope.yaml
# ALLOW https://api.example.com — matched allow rule '*.example.com'

scopeplane validate-scope https://admin.example.com --scope scope.yaml
# DENY https://admin.example.com — target matches deny rule 'admin.example.com'
```

Exit code: `0` when allowed, `1` when denied, `1` on scope-file errors. Malformed scope rules (for example invalid wildcards like `*.`, invalid CIDRs, or whitespace in a rule) are rejected at load time with a descriptive error.

## `scopeplane run`

Start a new agent session.

```bash
scopeplane run --config scopeplane.yaml [OPTIONS]
```

| Option | Default | Description |
| --- | --- | --- |
| `--config`, `-c` | `scopeplane.yaml` | Configuration file. |
| `--scope`, `-s` | from config | Scope file override. |
| `--goal`, `-g` | from config | Override the engagement goal for this session. |
| `--session-name`, `-n` | `session` | Label used in the session directory name. |
| `--max-steps` | from config | Override the planner step budget. |
| `--dry-run` | false | Force dry-run mode (validate and record commands without execution). |
| `--yes`, `-y` | false | Auto-approve actions that require human approval. |

Flow:

1. Load settings with Pydantic validation.
2. Resolve scope (fail closed if none is configured).
3. Apply CLI overrides.
4. Build provider, tool registry, and session store.
5. Create the session directory and run the planning loop.
6. Print session id, status, steps, finding count, summary, and report path.

Exit code is `1` on configuration, scope, or provider-type errors. Session failures (for example provider HTTP errors during a run) are recorded in the session with status `failed` and a report is still written.

Example:

```bash
scopeplane run --config scopeplane.yaml --dry-run --max-steps 8 --session-name recon-review
```

## `scopeplane resume`

Continue a stored session.

```bash
scopeplane resume SESSION_ID [--runs-dir runs] [--max-steps N] [--yes]
```

| Argument/Option | Default | Description |
| --- | --- | --- |
| `SESSION_ID` | required | Session directory name under `--runs-dir`. |
| `--runs-dir` | `runs` | Directory containing sessions. |
| `--max-steps` | unchanged | New total step budget. Must be larger than the current `steps_used` to make progress. |
| `--yes`, `-y` | false | Auto-approve approval-required actions for this resumed run. |

Resume loads `state.json` and `settings.json` from the session, reuses the stored scope lists, sets status back to `running`, and continues the loop. A `completed` session is left untouched and the command prints a notice.

## `scopeplane report`

Render a report from a stored session.

```bash
scopeplane report SESSION_ID [--runs-dir runs] [--format markdown|json] [--output PATH]
```

| Argument/Option | Default | Description |
| --- | --- | --- |
| `SESSION_ID` | required | Session directory name. |
| `--runs-dir` | `runs` | Directory containing sessions. |
| `--format`, `-f` | `markdown` | `markdown`/`md` or `json`. |
| `--output`, `-o` | stdout | Write to a file instead of printing. Parent directories are created. |

Example:

```bash
scopeplane report 20261215-001500-first-look --runs-dir runs --format markdown --output first-look.md
scopeplane report 20261215-001500-first-look --runs-dir runs --format json > first-look.json
```

## `scopeplane demo`

Run an offline dry-run demo with a scripted mock planner.

```bash
scopeplane demo [--runs-dir runs] [--max-steps 6]
```

| Option | Default | Description |
| --- | --- | --- |
| `--runs-dir` | `runs` | Where the demo session directory is created. |
| `--max-steps` | `6` | Step budget for the demo. |

The demo uses:

- engagement `scopeplane-demo`,
- provider `mock` / `mock-planner`,
- dry-run enabled,
- scope allow `example.com`, `*.example.com`; deny `admin.example.com`.

It plans a `subfinder` step, an `httpx` step, and a `finish`. No shell commands or network calls are made.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Command succeeded (including sessions that ended with `max_steps_reached`, `budget_exhausted`, or `failed` — inspect the printed status and report). |
| `1` | CLI-level failure: invalid configuration/scope, storage error, unsupported report format, provider type error, or `validate-scope` denied the target. |

## Environment variables

| Variable | Purpose |
| --- | --- |
| Value of `provider.api_key_env` (e.g. `OPENAI_API_KEY`) | Provider API key. Read at request time. |
| `NO_COLOR` / `TERM` | Standard Rich console behavior can be influenced by your terminal environment. |

ScopePlane does not read any other ScopePlane-specific environment variables in v0.1.0.
