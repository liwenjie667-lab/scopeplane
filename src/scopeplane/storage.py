"""Filesystem session store: state, transcript, findings and evidence."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import Settings
from .models import Finding, SessionState, utc_now


class StorageError(RuntimeError):
    """Raised when a session cannot be read or written safely."""


class SessionStore:
    """Store everything about a run inside ``<runs_dir>/<session_id>/``."""

    def __init__(self, runs_dir: str | Path) -> None:
        self.root = Path(runs_dir)

    @staticmethod
    def _safe_id(value: str, label: str = "id") -> str:
        if (
            not value
            or ".." in value
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", value)
        ):
            raise StorageError(f"Invalid {label}: {value!r}")
        return value

    def session_dir(self, session_id: str) -> Path:
        return self.root / self._safe_id(session_id, "session id")

    def allocate_session_id(self, name: str) -> str:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "session"
        base = f"{stamp}-{slug}"
        candidate = base
        index = 2
        while (self.root / candidate).exists():
            candidate = f"{base}-{index}"
            index += 1
        return candidate

    def exists(self, session_id: str) -> bool:
        return (self.session_dir(session_id) / "state.json").exists()

    def create_session(self, state: SessionState, settings: Settings) -> None:
        directory = self.session_dir(state.session_id)
        directory.mkdir(parents=True, exist_ok=False)
        (directory / "evidence").mkdir()
        self.save_state(state)
        self.save_settings(state.session_id, settings)
        (directory / "transcript.jsonl").write_text("", encoding="utf-8")
        (directory / "findings.jsonl").write_text("", encoding="utf-8")

    def save_state(self, state: SessionState) -> None:
        state.updated_at = utc_now()
        directory = self.session_dir(state.session_id)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "state.json").write_text(state.model_dump_json(indent=2), encoding="utf-8")

    def load_state(self, session_id: str) -> SessionState:
        path = self.session_dir(session_id) / "state.json"
        if not path.exists():
            raise StorageError(f"Session not found: {session_id}")
        return SessionState.model_validate_json(path.read_text(encoding="utf-8"))

    def list_sessions(self) -> list[SessionState]:
        """Return every readable session state, newest-first by update time."""

        if not self.root.exists():
            return []
        states: list[SessionState] = []
        for child in self.root.iterdir():
            if not child.is_dir():
                continue
            try:
                states.append(self.load_state(child.name))
            except (StorageError, ValueError):
                continue
        states.sort(key=lambda state: state.updated_at, reverse=True)
        return states

    def save_settings(self, session_id: str, settings: Settings) -> None:
        directory = self.session_dir(session_id)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "settings.json").write_text(
            settings.model_dump_json(indent=2), encoding="utf-8"
        )

    def load_settings(self, session_id: str) -> Settings:
        path = self.session_dir(session_id) / "settings.json"
        if not path.exists():
            raise StorageError(f"Session settings not found: {session_id}")
        return Settings.model_validate_json(path.read_text(encoding="utf-8"))

    def append_transcript(self, session_id: str, entry: dict[str, Any]) -> None:
        path = self.session_dir(session_id) / "transcript.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    def load_transcript(self, session_id: str) -> list[dict[str, Any]]:
        path = self.session_dir(session_id) / "transcript.jsonl"
        if not path.exists():
            return []
        entries: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict):
                entries.append(item)
        return entries

    def append_finding(self, session_id: str, finding: Finding) -> None:
        path = self.session_dir(session_id) / "findings.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(finding.model_dump_json() + "\n")

    def load_findings(self, session_id: str) -> list[Finding]:
        path = self.session_dir(session_id) / "findings.jsonl"
        if not path.exists():
            return []
        findings: list[Finding] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                findings.append(Finding.model_validate_json(line))
            except ValueError:
                continue
        return findings

    def evidence_file(self, session_id: str, evidence_id: str) -> Path:
        safe = self._safe_id(evidence_id, "evidence id")
        return self.session_dir(session_id) / "evidence" / f"{safe}.json"

    def save_evidence(self, session_id: str, evidence_id: str, payload: dict[str, Any]) -> str:
        path = self.evidence_file(session_id, evidence_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
        return f"evidence/{path.name}"

    def evidence_exists(self, session_id: str, evidence_id: str) -> bool:
        try:
            return self.evidence_file(session_id, evidence_id).exists()
        except StorageError:
            return False

    def write_report(
        self,
        session_id: str,
        markdown: str,
        json_data: dict[str, Any],
    ) -> tuple[Path, Path]:
        directory = self.session_dir(session_id)
        markdown_path = directory / "report.md"
        json_path = directory / "report.json"
        markdown_path.write_text(markdown, encoding="utf-8")
        json_path.write_text(
            json.dumps(json_data, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
        return markdown_path, json_path
