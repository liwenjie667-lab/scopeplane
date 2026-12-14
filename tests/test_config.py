from pathlib import Path

import pytest

from scopeplane.config import (
    ConfigError,
    Settings,
    load_scope_file,
    load_settings,
    resolve_scope,
)


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_load_settings_and_resolve_scope_file(tmp_path: Path) -> None:
    _write(
        tmp_path / "scope.yaml",
        'allow:\n  - "example.com"\n  - "*.example.com"\ndeny:\n  - "admin.example.com"\n',
    )
    config = _write(
        tmp_path / "scopeplane.yaml",
        """engagement:
  name: "demo"
  goal: "Test goal"
  scope_file: "scope.yaml"
provider:
  type: "mock"
  model: "mock"
agent:
  max_steps: 5
  dry_run: true
storage:
  runs_dir: "out-runs"
""",
    )
    settings = load_settings(config)
    assert settings.engagement.name == "demo"
    assert settings.agent.max_steps == 5
    assert settings.storage.runs_dir == "out-runs"

    scope = resolve_scope(settings, config_dir=config.parent)
    assert scope.allows("https://api.example.com")
    assert not scope.allows("https://admin.example.com")
    assert not scope.allows("example.org")


def test_inline_scope_takes_precedence_over_scope_file(tmp_path: Path) -> None:
    _write(tmp_path / "scope.yaml", 'allow:\n  - "example.com"\n')
    settings = Settings.model_validate(
        {
            "engagement": {"scope_file": "scope.yaml"},
            "scope": {"allow": ["inline.example.com"]},
        }
    )
    scope = resolve_scope(settings, config_dir=tmp_path)
    assert scope.allows("inline.example.com")
    assert not scope.allows("example.com")


def test_explicit_scope_path_override(tmp_path: Path) -> None:
    settings = Settings.model_validate({"scope": {"allow": ["example.com"]}})
    override = _write(tmp_path / "other.yaml", 'allow:\n  - "override.example.com"\n')
    scope = resolve_scope(settings, scope_path=override)
    assert scope.allows("override.example.com")
    assert not scope.allows("example.com")


def test_missing_scope_raises_config_error() -> None:
    with pytest.raises(ConfigError):
        resolve_scope(Settings())


def test_unknown_setting_is_rejected(tmp_path: Path) -> None:
    config = _write(tmp_path / "bad.yaml", "unknown_key: true\n")
    with pytest.raises(ConfigError):
        load_settings(config)


def test_invalid_scope_file_types(tmp_path: Path) -> None:
    scope_file = _write(tmp_path / "scope.yaml", "allow: example.com\n")
    with pytest.raises(ConfigError):
        load_scope_file(scope_file)


def test_missing_config_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_settings(tmp_path / "does-not-exist.yaml")


def test_invalid_scope_rules_are_rejected(tmp_path: Path) -> None:
    scope_file = _write(tmp_path / "scope.yaml", 'allow:\n  - "*."\n  - "not a host"\n')
    with pytest.raises(ConfigError) as excinfo:
        load_scope_file(scope_file)
    message = str(excinfo.value)
    assert "wildcard" in message
    assert "not a valid domain" in message


def test_invalid_inline_scope_rules_are_rejected() -> None:
    settings = Settings.model_validate({"scope": {"allow": ["bad rule"]}})
    with pytest.raises(ConfigError):
        resolve_scope(settings)
