"""Local Demo Store (JSON-backed) with full cascading Delete Data.

Zero external DB setup needed for local prototyping & automated tests.
When deploying to production, swap this repository for Postgres using
`backend/app/db/schema_pgvector.sql`.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[3]
GOLDEN_DIR = ROOT / "sample_data" / "golden"
LOCAL_DATA_DIR = Path(__file__).resolve().parents[2] / ".local_data"


class DemoStore:
    def __init__(self) -> None:
        self._cases: dict[str, dict[str, Any]] = {}
        self._pilots: list[dict[str, Any]] = []
        self._clauses: list[dict[str, Any]] = self._load_clauses()
        self._scenarios: list[dict[str, Any]] = self._load_scenarios()
        LOCAL_DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._load_persisted()

    def _load_clauses(self) -> list[dict[str, Any]]:
        path = GOLDEN_DIR / "policy_clauses.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return []

    def _load_scenarios(self) -> list[dict[str, Any]]:
        path = GOLDEN_DIR / "ground_truth.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data.get("scenarios", [])
        return []

    def _cases_file(self) -> Path:
        return LOCAL_DATA_DIR / "cases.json"

    def _pilots_file(self) -> Path:
        return LOCAL_DATA_DIR / "pilots.json"

    def _load_persisted(self) -> None:
        if self._cases_file().exists():
            try:
                self._cases = json.loads(self._cases_file().read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self._cases = {}
        if self._pilots_file().exists():
            try:
                self._pilots = json.loads(self._pilots_file().read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self._pilots = []

    def _persist(self) -> None:
        self._cases_file().write_text(json.dumps(self._cases, indent=2), encoding="utf-8")

    def list_clauses(self) -> list[dict[str, Any]]:
        return self._clauses

    def list_scenarios(self) -> list[dict[str, Any]]:
        return self._scenarios

    def get_scenario(self, sample_id: str) -> dict[str, Any] | None:
        return next((s for s in self._scenarios if s["id"] == sample_id), None)

    def create_case(self, payload: dict[str, Any]) -> dict[str, Any]:
        case_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        record = {
            "id": case_id,
            "created_at": now,
            "updated_at": now,
            "status": "review",
            "audit_events": [{"event": "created", "at": now}],
            **payload,
        }
        self._cases[case_id] = record
        self._persist()
        return record

    def get_case(self, case_id: str) -> dict[str, Any] | None:
        return self._cases.get(case_id)

    def update_case(self, case_id: str, updates: dict[str, Any], event: str | None = None) -> dict[str, Any] | None:
        record = self._cases.get(case_id)
        if not record:
            return None
        record.update(updates)
        now = datetime.now(timezone.utc).isoformat()
        record["updated_at"] = now
        if event:
            record.setdefault("audit_events", []).append({"event": event, "at": now})
        self._persist()
        return record

    def delete_case(self, case_id: str) -> bool:
        if case_id not in self._cases:
            return False
        del self._cases[case_id]
        self._persist()
        return True

    def add_pilot_inquiry(self, payload: dict[str, Any]) -> dict[str, Any]:
        entry = {
            "id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        self._pilots.append(entry)
        self._pilots_file().write_text(json.dumps(self._pilots, indent=2), encoding="utf-8")
        return entry


store = DemoStore()
