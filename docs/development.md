# Development

## Local setup

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"
```

The `dev` extra installs pytest, pytest-cov, ruff, mypy, types-PyYAML, MkDocs Material, and build.

## Daily checks

```bash
ruff check .
ruff format --check .
mypy src
pytest -q
mkdocs build --strict
```

Or with Make:

```bash
make lint
make typecheck
make test
make docs
```

The test suite uses the deterministic mock provider and dry-run mode. It does not require API keys, network access, or external security binaries.

## Project layout

```text
src/scopeplane/
├── __init__.py          # version
├── __main__.py          # python -m scopeplane
├── agent.py             # orchestration loop, approvals, evidence, findings
├── cli.py               # Typer application
├── config.py            # settings models and scope resolution
├── models.py            # Pydantic domain models
├── policy.py            # approval policy
├── prompts.py           # prompt templates
├── providers.py         # OpenAI-compatible and mock providers
├── report.py            # Markdown / JSON report builder
├── scope.py             # fail-closed scope engine
├── storage.py           # session store
└── tools.py             # tool adapters, argument models, parsers, registry

tests/
├── conftest.py          # settings/agent factory fixture
├── test_agent.py
├── test_cli.py
├── test_config.py
├── test_policy.py
├── test_report.py
├── test_scope.py
└── test_tools.py

docs/                    # English docs and zh-CN translations (MkDocs)
examples/                # provider and scope examples
.github/workflows/       # CI, Docs, CodeQL, Release
```

## Running the CLI from source

```bash
python -m scopeplane --help
# or after editable install
scopeplane --help
scopeplane demo --runs-dir runs
```

## Adding a tool adapter

See the [Built-in Tools](tools.md#adding-a-new-tool-adapter) guide. Checklist:

- [ ] Pydantic args model with `ConfigDict(extra="forbid")` and validators
- [ ] `BaseTool` subclass with `targets()`, `build_command()`, optional `parse()`
- [ ] Registered in `build_default_registry()`
- [ ] Added to default `ToolsSettings.enabled` when appropriate
- [ ] Unit tests for command building, invalid args, target extraction, parsing
- [ ] Docs updated in English and Chinese
- [ ] `CHANGELOG.md` updated

## Adding a provider

Providers implement:

```python
class Provider(Protocol):
    name: str

    def complete(self, messages: list[dict[str, str]]) -> LLMResponse: ...
```

- `LLMResponse` carries `text`, `prompt_tokens`, and `completion_tokens`.
- `OpenAICompatibleProvider` handles retries, JSON mode, and response parsing for any `/chat/completions` endpoint.
- `MockProvider` returns scripted action dictionaries and is used by tests and the demo.
- Add new provider aliases in `build_provider()`.

The planner output must remain a single JSON action object. Keep provider-specific concerns out of `Agent`.

## Changing the agent loop

The agent loop in `agent.py` is intentionally compact. When changing it:

- Keep scope validation before approval and execution.
- Keep evidence IDs deterministic and saved before findings are accepted.
- Preserve safe session ID handling in `storage.py`.
- Update transcript fields consistently; `report.py` renders from them.
- Add or update tests covering both allowed and denied paths.
- Run `pytest -q` and `mypy src`.

## Documentation

Docs use MkDocs Material. `mkdocs.yml` defines navigation for English pages and `zh-CN/`.

```bash
mkdocs serve        # local preview at http://127.0.0.1:8000
mkdocs build --strict
```

Guidelines:

- Every page must be reachable from `mkdocs.yml`.
- Use relative links to other docs pages.
- Keep command examples copy-pasteable and aligned with the CLI.
- Update both English and Chinese pages when behavior or options change.
- Do not link to repository files outside `docs/` using relative links; use GitHub URLs for `README`, `CHANGELOG`, or source code.

## CI and automation

| Workflow | Trigger | Purpose |
| --- | --- | --- |
| `CI` | push to `main`, pull requests | Python 3.10–3.13 matrix: ruff, mypy, pytest |
| `Docs` | push to `main` touching docs, manual | Build with `mkdocs build --strict` and deploy GitHub Pages |
| `CodeQL` | push, PR, weekly schedule | Python static security analysis |
| `Release` | tags `v*` | Build sdist/wheel and publish a GitHub Release with artifacts |

Dependabot checks pip and GitHub Actions dependencies weekly.

## Release process

1. Update version in `pyproject.toml` and `src/scopeplane/__init__.py`.
2. Move `CHANGELOG.md` entries from `[Unreleased]` to the new version with the date.
3. Run all checks locally:
   ```bash
   ruff check . && ruff format --check .
   mypy src
   pytest -q
   mkdocs build --strict
   ```
4. Commit, tag, and push:
   ```bash
   git tag v0.1.0
   git push origin main
   git push origin v0.1.0
   ```
5. Confirm the `Release` workflow publishes the GitHub Release and artifacts.

## Coding conventions

- Python 3.10+ syntax; `from __future__ import annotations` in modules using forward references.
- Keep runtime dependencies minimal; add one only with a clear reason.
- Prefer Pydantic models for untrusted input; reject unknown keys in config and tool args.
- No `shell=True`; commands are argument lists.
- Public functions and methods have type annotations and concise docstrings.
- Keep tests deterministic and offline.
