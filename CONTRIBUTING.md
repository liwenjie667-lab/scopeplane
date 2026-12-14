# Contributing to ScopePlane

Thanks for considering a contribution. ScopePlane is an engineering-oriented open-source project; clear issues, focused pull requests, tests, and documentation are valued.

## Ways to contribute

- Report bugs with a minimal reproduction (redact API keys and sensitive engagement data).
- Propose and implement new tool adapters, providers, or report formats.
- Improve parsing reliability for `nmap`, `nuclei`, `httpx`, and other tool outputs.
- Improve documentation, examples, and Chinese translations.
- Review pull requests and help triage issues.

## Development setup

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"
```

Run the checks before opening a pull request:

```bash
ruff check .
ruff format --check .
mypy src
pytest -q
mkdocs build --strict
```

The test suite uses the deterministic `mock` provider and `dry_run` mode, so it does not need API keys, network access, or security tool binaries.

## Project conventions

- Python 3.10+; use type annotations for all public and private functions.
- Runtime dependencies stay intentionally small: `pydantic`, `PyYAML`, `httpx`, `typer`, `rich`.
- Configuration models reject unknown keys; user-facing messages should be actionable.
- Tools execute commands as argument arrays with `shell=False`. Never add a generic unrestricted shell tool.
- Keep scope validation fail-closed. Deny rules always take precedence.
- Findings must remain evidence-first: never weaken the rule that findings cite existing evidence files.
- Preserve the separation between the planner (LLM) and deterministic validation in `agent.py`, `scope.py`, and `policy.py`.

## Adding a tool adapter

1. Add a strict Pydantic argument model with `ConfigDict(extra="forbid")` and validators that reject option injection and control characters.
2. Implement a `BaseTool` subclass with `name`, `description`, `binary`, `category`, `targets()`, `build_command()`, and an optional output parser.
3. Register the tool in `build_default_registry()` and add it to the default `tools.enabled` list in `config.py` if appropriate.
4. Add unit tests for command construction, invalid arguments, scope targets, and parsers.
5. Document the tool in `docs/tools.md` and `docs/zh-CN/tools.md`.
6. Update `README.md`, `README.zh-CN.md`, and `CHANGELOG.md`.

## Adding a provider

Providers implement the `Provider` protocol in `src/scopeplane/providers.py`:

```python
class Provider(Protocol):
    name: str

    def complete(self, messages: list[dict[str, str]]) -> LLMResponse: ...
```

Prefer extending `OpenAICompatibleProvider` or the provider factory rather than modifying the agent loop.

## Commit and pull request guidelines

- Keep changes focused; separate refactors from behavior changes.
- Use Conventional Commit style messages when possible (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- Update tests and documentation in the same pull request as behavior changes.
- Fill in the pull request template, including the checklist.
- Link related issues with `Fixes #123` or `Refs #123`.

## Documentation

- English docs live in `docs/`; Chinese docs live in `docs/zh-CN/`.
- `mkdocs build --strict` must pass; broken links and missing nav entries fail the check.
- Update both languages when adding a new page or command.

## Releasing

1. Update `version` in `pyproject.toml`, `src/scopeplane/__init__.py`, and `CHANGELOG.md`.
2. Run the full check suite.
3. Create and push a tag: `git tag v0.1.0 && git push origin v0.1.0`.
4. The `Release` workflow builds distributions and publishes a GitHub Release.

## Code of conduct

By participating you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Questions

Open a discussion/issue or email `liwenjie667@gmail.com`.
