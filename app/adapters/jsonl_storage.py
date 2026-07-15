from __future__ import annotations

import contextlib
import fcntl
import json
from pathlib import Path
from typing import Any


class RequestStorage:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.requests_path = self.data_dir / "requests.jsonl"
        self.integration_outbox_path = self.data_dir / "integration_outbox.jsonl"
        self.sessions_dir = self.data_dir / "sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self._restrict_permissions()

    def append(self, record: dict[str, Any]) -> None:
        with self._file_lock(self.requests_path):
            self._append_jsonl(self.requests_path, record)
        self._restrict_permissions()

    def _append_jsonl(self, path: Path, item: dict[str, Any]) -> None:
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(item, ensure_ascii=False) + "\n")

    def list_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        return self._read_jsonl_recent(self.requests_path, limit)

    def save_session(self, session_id: str, session_data: dict[str, Any], locked: bool = True) -> None:
        session_path = self._session_path(session_id)
        if locked:
            with self._file_lock(session_path):
                self._write_session(session_path, session_data)
        else:
            self._write_session(session_path, session_data)
        self._restrict_permissions()

    def load_session(self, session_id: str, locked: bool = True) -> dict[str, Any] | None:
        session_path = self._session_path(session_id)
        if not session_path.exists():
            return None
        if locked:
            with self._file_lock(session_path):
                return self._read_session(session_path)
        return self._read_session(session_path)

    @contextlib.contextmanager
    def session_lock(self, session_id: str):
        with self._file_lock(self._session_path(session_id)):
            yield

    def append_integration_event(self, event: dict[str, Any]) -> bool:
        idempotency_key = str(event.get("idempotency_key") or "")
        if idempotency_key and self.has_integration_event(idempotency_key, str(event.get("status") or "")):
            return False

        with self._file_lock(self.integration_outbox_path):
            if idempotency_key and self.has_integration_event(idempotency_key, str(event.get("status") or "")):
                return False
            self._append_jsonl(self.integration_outbox_path, event)
        self._restrict_permissions()
        return True

    def has_integration_event(self, idempotency_key: str, status: str | None = None) -> bool:
        if not self.integration_outbox_path.exists():
            return False

        for event in self._read_jsonl_recent(self.integration_outbox_path, limit=10000):
            if event.get("idempotency_key") != idempotency_key:
                continue
            if status and event.get("status") != status:
                continue
            return True
        return False

    def list_integration_events(self, limit: int = 20) -> list[dict[str, Any]]:
        return self._read_jsonl_recent(self.integration_outbox_path, limit)

    def list_delivery_candidates(self, limit: int = 100) -> list[dict[str, Any]]:
        candidates: list[dict[str, Any]] = []
        for record in self._read_jsonl_recent(self.requests_path, limit):
            if not record.get("integration_payload"):
                continue
            idempotency_key = f"nightline:{record.get('id')}:crm_lead:v1"
            if self.has_integration_event(idempotency_key, "delivered"):
                continue
            candidates.append(record)
        return candidates

    def _read_jsonl_recent(self, path: Path, limit: int) -> list[dict[str, Any]]:
        if not path.exists():
            return []

        records: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return list(reversed(records[-limit:]))

    def _session_path(self, session_id: str) -> Path:
        safe_session_id = "".join(char for char in session_id if char.isalnum() or char in "-_")
        return self.sessions_dir / f"{safe_session_id}.json"

    def _write_session(self, path: Path, session_data: dict[str, Any]) -> None:
        path.write_text(json.dumps(session_data, ensure_ascii=False), encoding="utf-8")

    def _read_session(self, path: Path) -> dict[str, Any] | None:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    @contextlib.contextmanager
    def _file_lock(self, path: Path):
        lock_path = path.with_suffix(path.suffix + ".lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("w", encoding="utf-8") as lock_file:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def _restrict_permissions(self) -> None:
        try:
            self.data_dir.chmod(0o700)
            if self.requests_path.exists():
                self.requests_path.chmod(0o600)
            if self.integration_outbox_path.exists():
                self.integration_outbox_path.chmod(0o600)
            if self.sessions_dir.exists():
                self.sessions_dir.chmod(0o700)
                for session_path in self.sessions_dir.glob("*.json"):
                    session_path.chmod(0o600)
            for lock_path in self.data_dir.glob("*.lock"):
                lock_path.chmod(0o600)
            for lock_path in self.sessions_dir.glob("*.lock"):
                lock_path.chmod(0o600)
        except OSError:
            pass
