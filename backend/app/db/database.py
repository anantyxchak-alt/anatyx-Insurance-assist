"""Real SQL database layer (PostgreSQL 16 + SQLite with ON DELETE CASCADE).

- When `DATABASE_URL` starts with `postgresql://` or `postgres://`, connects to
  PostgreSQL using `psycopg`.
- Otherwise uses SQLite (default `<DATA_DIR>/anatyx.db`) with `PRAGMA foreign_keys=ON`
  and WAL mode so local dev, CI, and tests run on a real ACID relational DB
  without JSON flat files.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from app.core.crypto import decrypt_str, encrypt_str
from app.core.paths import get_golden_dir, get_local_data_dir

DEFAULT_RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "7"))


SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'patient',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'review',
    is_sample INTEGER NOT NULL DEFAULT 0,
    sample_id TEXT,
    title TEXT NOT NULL,
    consent_ack INTEGER NOT NULL DEFAULT 1,
    hospital_name TEXT,
    patient_name TEXT,
    uhid TEXT,
    admission_date TEXT,
    discharge_date TEXT,
    daily_room_rate TEXT,
    printed_total TEXT,
    diagnosis TEXT,
    verified_by_user INTEGER NOT NULL DEFAULT 0,
    clauses_confirmed INTEGER NOT NULL DEFAULT 0,
    clause_source TEXT NOT NULL DEFAULT 'demo_policy_only',
    clause_source_message TEXT,
    pii_redactions_json TEXT NOT NULL DEFAULT '{}',
    masked_sample_preview TEXT,
    quality_gate_json TEXT,
    evaluation_json TEXT,
    letter_json TEXT,
    expires_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL,
    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL DEFAULT 'application/pdf',
    page_count INTEGER NOT NULL DEFAULT 1,
    ocr_quality_score REAL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policy_clauses (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    clause_code TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    rule_type TEXT NOT NULL,
    tag TEXT NOT NULL DEFAULT 'other',
    page_number INTEGER NOT NULL DEFAULT 1,
    raw_text TEXT NOT NULL,
    keywords_json TEXT NOT NULL DEFAULT '[]',
    confirmed_by_user INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS policy_limits (
    case_id TEXT PRIMARY KEY REFERENCES cases(id) ON DELETE CASCADE,
    limits_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bill_items (
    id TEXT NOT NULL,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    position INTEGER NOT NULL DEFAULT 0,
    item_json TEXT NOT NULL,
    PRIMARY KEY (case_id, id)
);

CREATE TABLE IF NOT EXISTS draft_letters (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    letter_type TEXT NOT NULL,
    letter_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pilot_inquiries (
    id TEXT PRIMARY KEY,
    persona TEXT NOT NULL,
    name TEXT NOT NULL,
    organization TEXT,
    email TEXT NOT NULL,
    phone TEXT,
    monthly_volume TEXT,
    notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    case_id TEXT REFERENCES cases(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_cases_user_id ON cases(user_id);
CREATE INDEX IF NOT EXISTS idx_policy_clauses_case_id ON policy_clauses(case_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_case_id ON audit_logs(case_id);
"""

POSTGRES_SCHEMA = """
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'patient',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'review',
    is_sample BOOLEAN NOT NULL DEFAULT FALSE,
    sample_id TEXT,
    title TEXT NOT NULL,
    consent_ack BOOLEAN NOT NULL DEFAULT TRUE,
    hospital_name TEXT,
    patient_name TEXT,
    uhid TEXT,
    admission_date TEXT,
    discharge_date TEXT,
    daily_room_rate TEXT,
    printed_total TEXT,
    diagnosis TEXT,
    verified_by_user BOOLEAN NOT NULL DEFAULT FALSE,
    clauses_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    clause_source TEXT NOT NULL DEFAULT 'demo_policy_only',
    clause_source_message TEXT,
    pii_redactions_json TEXT NOT NULL DEFAULT '{}',
    masked_sample_preview TEXT,
    quality_gate_json TEXT,
    evaluation_json TEXT,
    letter_json TEXT,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL,
    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL DEFAULT 'application/pdf',
    page_count INTEGER NOT NULL DEFAULT 1,
    ocr_quality_score NUMERIC(4,2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS policy_clauses (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    clause_code TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    rule_type TEXT NOT NULL,
    tag TEXT NOT NULL DEFAULT 'other',
    page_number INTEGER NOT NULL DEFAULT 1,
    raw_text TEXT NOT NULL,
    keywords_json TEXT NOT NULL DEFAULT '[]',
    confirmed_by_user BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS policy_limits (
    case_id TEXT PRIMARY KEY REFERENCES cases(id) ON DELETE CASCADE,
    limits_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bill_items (
    id TEXT NOT NULL,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    position INTEGER NOT NULL DEFAULT 0,
    item_json TEXT NOT NULL,
    PRIMARY KEY (case_id, id)
);

CREATE TABLE IF NOT EXISTS draft_letters (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    letter_type TEXT NOT NULL,
    letter_json TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pilot_inquiries (
    id TEXT PRIMARY KEY,
    persona TEXT NOT NULL,
    name TEXT NOT NULL,
    organization TEXT,
    email TEXT NOT NULL,
    phone TEXT,
    monthly_volume TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    case_id TEXT REFERENCES cases(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_db_config() -> tuple[str, str]:
    raw_url = os.getenv("DATABASE_URL", "").strip()
    if raw_url.startswith(("postgresql://", "postgres://")):
        return "postgres", raw_url
    if raw_url.startswith("sqlite:///"):
        sqlite_path = raw_url[len("sqlite:///") :]
        return "sqlite", sqlite_path
    if raw_url == ":memory:":
        return "sqlite", ":memory:"
    data_dir = get_local_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    return "sqlite", str(data_dir / "anatyx.db")


class SQLStore:
    """Thread-safe relational store supporting PostgreSQL and SQLite."""

    def __init__(self, database_url: str | None = None) -> None:
        if database_url is not None:
            if database_url.startswith(("postgresql://", "postgres://")):
                self.backend, self.target = "postgres", database_url
            elif database_url.startswith("sqlite:///"):
                self.backend, self.target = "sqlite", database_url[len("sqlite:///") :]
            else:
                self.backend, self.target = "sqlite", database_url
        else:
            self.backend, self.target = _resolve_db_config()

        self._lock = threading.RLock()
        self._mem_conn: sqlite3.Connection | None = None
        if self.backend == "sqlite" and self.target != ":memory:":
            Path(self.target).parent.mkdir(parents=True, exist_ok=True)

        self._clauses: list[dict[str, Any]] = self._load_demo_clauses()
        self._scenarios: list[dict[str, Any]] = self._load_demo_scenarios()
        self.init_schema()

    def _p(self) -> str:
        return "%s" if self.backend == "postgres" else "?"

    def _load_demo_clauses(self) -> list[dict[str, Any]]:
        path = get_golden_dir() / "policy_clauses.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return []

    def _load_demo_scenarios(self) -> list[dict[str, Any]]:
        path = get_golden_dir() / "ground_truth.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data.get("scenarios", [])
        return []

    @contextmanager
    def _conn(self) -> Iterator[Any]:
        with self._lock:
            if self.backend == "postgres":
                import psycopg  # type: ignore
                from psycopg.rows import dict_row  # type: ignore

                conn = psycopg.connect(self.target, row_factory=dict_row)
                try:
                    yield conn
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
                finally:
                    conn.close()
            else:
                if self.target == ":memory:":
                    if self._mem_conn is None:
                        self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
                        self._mem_conn.row_factory = sqlite3.Row
                        self._mem_conn.execute("PRAGMA foreign_keys = ON")
                    conn = self._mem_conn
                    try:
                        yield conn
                        conn.commit()
                    except Exception:
                        conn.rollback()
                        raise
                else:
                    conn = sqlite3.connect(self.target, timeout=30.0)
                    conn.row_factory = sqlite3.Row
                    conn.execute("PRAGMA foreign_keys = ON")
                    conn.execute("PRAGMA journal_mode = WAL")
                    try:
                        yield conn
                        conn.commit()
                    except Exception:
                        conn.rollback()
                        raise
                    finally:
                        conn.close()

    def _exec(self, conn: Any, sql: str, params: tuple[Any, ...] = ()) -> Any:
        if self.backend == "postgres":
            cur = conn.cursor()
            cur.execute(sql, params)
            return cur
        return conn.execute(sql, params)

    def init_schema(self) -> None:
        with self._conn() as conn:
            if self.backend == "postgres":
                cur = conn.cursor()
                for stmt in POSTGRES_SCHEMA.split(";"):
                    s = stmt.strip()
                    if s:
                        cur.execute(s)
            else:
                conn.executescript(SQLITE_SCHEMA)

    # ------------------------------------------------------------------
    # Read-only synthetic reference fixtures
    # ------------------------------------------------------------------
    def list_clauses(self) -> list[dict[str, Any]]:
        return self._clauses

    def list_scenarios(self) -> list[dict[str, Any]]:
        return self._scenarios

    def get_scenario(self, sample_id: str) -> dict[str, Any] | None:
        return next((s for s in self._scenarios if s["id"] == sample_id), None)

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------
    def create_user(
        self, *, email: str, password_hash: str, name: str, role: str = "patient"
    ) -> dict[str, Any]:
        p = self._p()
        user_id = str(uuid.uuid4())
        now = _now_iso()
        clean_email = email.strip().lower()
        with self._conn() as conn:
            self._exec(
                conn,
                f"INSERT INTO users (id, email, password_hash, name, role, created_at) VALUES ({p},{p},{p},{p},{p},{p})",
                (user_id, clean_email, password_hash, name.strip(), role, now),
            )
        return {
            "id": user_id,
            "email": clean_email,
            "name": name.strip(),
            "role": role,
            "created_at": now,
        }

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        p = self._p()
        with self._conn() as conn:
            row = self._exec(
                conn,
                f"SELECT id, email, password_hash, name, role, created_at FROM users WHERE email = {p}",
                (email.strip().lower(),),
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        p = self._p()
        with self._conn() as conn:
            row = self._exec(
                conn,
                f"SELECT id, email, name, role, created_at FROM users WHERE id = {p}",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None

    # ------------------------------------------------------------------
    # Cases & normalized child records
    # ------------------------------------------------------------------
    def create_case(
        self,
        payload: dict[str, Any],
        *,
        custom_clauses: list[dict[str, Any]] | None = None,
        documents: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        p = self._p()
        case_id = str(uuid.uuid4())
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()
        expires_at = payload.get("expires_at") or (
            now_dt + timedelta(days=DEFAULT_RETENTION_DAYS)
        ).isoformat()
        is_sample = bool(payload.get("is_sample", False))
        clause_source = payload.get("clause_source") or (
            "uploaded_policy" if custom_clauses else "demo_policy_only"
        )
        clause_source_message = payload.get("clause_source_message") or (
            f"Parsed {len(custom_clauses)} clause(s) from your uploaded policy wording."
            if custom_clauses
            else "Using the synthetic Arogya Shield demo policy clauses (upload a policy wording PDF to parse custom clauses)."
        )
        clauses_confirmed = bool(payload.get("clauses_confirmed", not bool(custom_clauses)))

        with self._conn() as conn:
            self._exec(
                conn,
                f"""
                INSERT INTO cases (
                    id, user_id, status, is_sample, sample_id, title, consent_ack,
                    hospital_name, patient_name, uhid, admission_date, discharge_date,
                    daily_room_rate, printed_total, diagnosis, verified_by_user,
                    clauses_confirmed, clause_source, clause_source_message,
                    pii_redactions_json, masked_sample_preview, quality_gate_json,
                    evaluation_json, letter_json, expires_at, created_at, updated_at
                ) VALUES (
                    {p},{p},{p},{p},{p},{p},{p},
                    {p},{p},{p},{p},{p},
                    {p},{p},{p},{p},
                    {p},{p},{p},
                    {p},{p},{p},
                    {p},{p},{p},{p},{p}
                )
                """,
                (
                    case_id,
                    payload.get("user_id"),
                    payload.get("status", "review"),
                    is_sample if self.backend == "postgres" else int(is_sample),
                    payload.get("sample_id"),
                    payload.get("title", "Hospital Bill Case"),
                    bool(payload.get("consent_ack", True))
                    if self.backend == "postgres"
                    else int(bool(payload.get("consent_ack", True))),
                    payload.get("hospital_name"),
                    payload.get("patient_name"),
                    payload.get("uhid"),
                    payload.get("admission_date"),
                    payload.get("discharge_date"),
                    payload.get("daily_room_rate"),
                    payload.get("printed_total"),
                    payload.get("diagnosis"),
                    bool(payload.get("verified_by_user", False))
                    if self.backend == "postgres"
                    else int(bool(payload.get("verified_by_user", False))),
                    clauses_confirmed if self.backend == "postgres" else int(clauses_confirmed),
                    clause_source,
                    clause_source_message,
                    json.dumps(payload.get("pii_redactions") or {}),
                    encrypt_str(payload.get("masked_sample_preview")),
                    json.dumps(payload.get("quality_gate")) if payload.get("quality_gate") is not None else None,
                    json.dumps(payload.get("evaluation")) if payload.get("evaluation") is not None else None,
                    encrypt_str(json.dumps(payload.get("letter"))) if payload.get("letter") is not None else None,
                    expires_at,
                    now,
                    now,
                ),
            )

            self._exec(
                conn,
                f"INSERT INTO policy_limits (case_id, limits_json) VALUES ({p},{p})",
                (case_id, json.dumps(payload.get("policy_limits") or {})),
            )

            for idx, item in enumerate(payload.get("bill_items") or []):
                self._exec(
                    conn,
                    f"INSERT INTO bill_items (id, case_id, position, item_json) VALUES ({p},{p},{p},{p})",
                    (str(item["id"]), case_id, idx, encrypt_str(json.dumps(item))),
                )

            for doc in documents or []:
                self._exec(
                    conn,
                    f"INSERT INTO documents (id, case_id, doc_type, filename, mime_type, page_count, ocr_quality_score, created_at) VALUES ({p},{p},{p},{p},{p},{p},{p},{p})",
                    (
                        str(uuid.uuid4()),
                        case_id,
                        doc.get("doc_type", "bill"),
                        doc.get("filename", "document.pdf"),
                        doc.get("mime_type", "application/pdf"),
                        int(doc.get("page_count", 1)),
                        doc.get("ocr_quality_score"),
                        now,
                    ),
                )

            for c in custom_clauses or []:
                confirmed = bool(c.get("confirmed_by_user", False))
                self._exec(
                    conn,
                    f"INSERT INTO policy_clauses (id, case_id, clause_code, title, category, rule_type, tag, page_number, raw_text, keywords_json, confirmed_by_user) VALUES ({p},{p},{p},{p},{p},{p},{p},{p},{p},{p},{p})",
                    (
                        str(uuid.uuid4()),
                        case_id,
                        c["clause_code"],
                        c["title"],
                        c["category"],
                        c["rule_type"],
                        c.get("tag") or "other",
                        int(c.get("page_number", 1)),
                        c["text"],
                        json.dumps(c.get("keywords") or []),
                        confirmed if self.backend == "postgres" else int(confirmed),
                    ),
                )

            self._exec(
                conn,
                f"INSERT INTO audit_logs (id, case_id, event_type, metadata_json, created_at) VALUES ({p},{p},{p},{p},{p})",
                (str(uuid.uuid4()), case_id, "created", json.dumps({"clause_source": clause_source}), now),
            )

        record = self.get_case(case_id)
        assert record is not None
        return record

    def get_case_clauses(self, case_id: str) -> list[dict[str, Any]]:
        """Return parsed custom clauses for this case, or demo clauses if none exist."""
        p = self._p()
        with self._conn() as conn:
            rows = self._exec(
                conn,
                f"SELECT clause_code, title, category, rule_type, tag, page_number, raw_text, keywords_json, confirmed_by_user FROM policy_clauses WHERE case_id = {p} ORDER BY page_number, clause_code",
                (case_id,),
            ).fetchall()
        if rows:
            return [
                {
                    "clause_code": r["clause_code"],
                    "title": r["title"],
                    "category": r["category"],
                    "rule_type": r["rule_type"],
                    "tag": r["tag"],
                    "page_number": r["page_number"],
                    "text": r["raw_text"],
                    "keywords": json.loads(r["keywords_json"] or "[]"),
                    "confirmed_by_user": bool(r["confirmed_by_user"]),
                }
                for r in rows
            ]
        return self._clauses

    def replace_case_clauses(self, case_id: str, clauses: list[dict[str, Any]], *, confirmed: bool = True) -> None:
        """Persist user-reviewed/re-tagged policy clauses for a case."""
        p = self._p()
        now = _now_iso()
        with self._conn() as conn:
            self._exec(conn, f"DELETE FROM policy_clauses WHERE case_id = {p}", (case_id,))
            for c in clauses:
                c_conf = bool(c.get("confirmed_by_user", confirmed))
                self._exec(
                    conn,
                    f"INSERT INTO policy_clauses (id, case_id, clause_code, title, category, rule_type, tag, page_number, raw_text, keywords_json, confirmed_by_user) VALUES ({p},{p},{p},{p},{p},{p},{p},{p},{p},{p},{p})",
                    (
                        str(uuid.uuid4()),
                        case_id,
                        c["clause_code"],
                        c["title"],
                        c.get("category", "general"),
                        c.get("rule_type", "covered"),
                        c.get("tag") or c.get("rule_type", "other"),
                        int(c.get("page_number", 1)),
                        c["text"],
                        json.dumps(c.get("keywords") or []),
                        c_conf if self.backend == "postgres" else int(c_conf),
                    ),
                )
            self._exec(
                conn,
                f"UPDATE cases SET clauses_confirmed = {p}, clause_source = {p}, clause_source_message = {p}, updated_at = {p} WHERE id = {p}",
                (
                    confirmed if self.backend == "postgres" else int(confirmed),
                    "uploaded_policy" if clauses else "demo_policy_only",
                    f"User confirmed {len(clauses)} clause(s) for this policy."
                    if clauses
                    else "Using Arogya Shield demo policy clauses.",
                    now,
                    case_id,
                ),
            )

    def purge_expired_cases(self) -> int:
        """Automatically delete cases whose retention timestamp (`expires_at`) passed."""
        p = self._p()
        now = _now_iso()
        with self._conn() as conn:
            cur = self._exec(
                conn,
                f"DELETE FROM cases WHERE expires_at IS NOT NULL AND expires_at <= {p}",
                (now,),
            )
            return int(cur.rowcount or 0)

    def _hydrate_case(self, conn: Any, row: Any) -> dict[str, Any]:
        p = self._p()
        case_id = row["id"]
        lim_row = self._exec(
            conn, f"SELECT limits_json FROM policy_limits WHERE case_id = {p}", (case_id,)
        ).fetchone()
        item_rows = self._exec(
            conn,
            f"SELECT item_json FROM bill_items WHERE case_id = {p} ORDER BY position ASC",
            (case_id,),
        ).fetchall()
        audit_rows = self._exec(
            conn,
            f"SELECT event_type, created_at FROM audit_logs WHERE case_id = {p} ORDER BY created_at ASC",
            (case_id,),
        ).fetchall()
        clause_rows = self._exec(
            conn,
            f"SELECT clause_code, title, category, rule_type, tag, page_number, raw_text, keywords_json, confirmed_by_user FROM policy_clauses WHERE case_id = {p} ORDER BY page_number, clause_code",
            (case_id,),
        ).fetchall()
        parsed_clauses = [
            {
                "clause_code": r["clause_code"],
                "title": r["title"],
                "category": r["category"],
                "rule_type": r["rule_type"],
                "tag": r["tag"],
                "page_number": r["page_number"],
                "text": r["raw_text"],
                "keywords": json.loads(r["keywords_json"] or "[]"),
                "confirmed_by_user": bool(r["confirmed_by_user"]),
            }
            for r in clause_rows
        ]
        letter_raw = decrypt_str(row["letter_json"]) if row["letter_json"] else None
        expires_at = row["expires_at"]
        created_at = row["created_at"]
        updated_at = row["updated_at"]
        return {
            "id": case_id,
            "user_id": row["user_id"],
            "status": row["status"],
            "is_sample": bool(row["is_sample"]),
            "sample_id": row["sample_id"],
            "title": row["title"],
            "consent_ack": bool(row["consent_ack"]),
            "hospital_name": row["hospital_name"],
            "patient_name": row["patient_name"],
            "uhid": row["uhid"],
            "admission_date": row["admission_date"],
            "discharge_date": row["discharge_date"],
            "daily_room_rate": row["daily_room_rate"],
            "printed_total": row["printed_total"],
            "diagnosis": row["diagnosis"],
            "verified_by_user": bool(row["verified_by_user"]),
            "clauses_confirmed": bool(row["clauses_confirmed"]),
            "clause_source": row["clause_source"],
            "clause_source_message": row["clause_source_message"],
            "parsed_clause_count": len(parsed_clauses),
            "parsed_clauses": parsed_clauses,
            "pii_redactions": json.loads(row["pii_redactions_json"] or "{}"),
            "masked_sample_preview": decrypt_str(row["masked_sample_preview"]),
            "quality_gate": json.loads(row["quality_gate_json"]) if row["quality_gate_json"] else None,
            "policy_limits": json.loads(lim_row["limits_json"]) if lim_row else {},
            "bill_items": [json.loads(decrypt_str(r["item_json"]) or "{}") for r in item_rows],
            "evaluation": json.loads(row["evaluation_json"]) if row["evaluation_json"] else None,
            "letter": json.loads(letter_raw) if letter_raw else None,
            "audit_events": [
                {
                    "event": r["event_type"],
                    "at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else r["created_at"],
                }
                for r in audit_rows
            ],
            "expires_at": expires_at.isoformat() if hasattr(expires_at, "isoformat") else expires_at,
            "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
            "updated_at": updated_at.isoformat() if hasattr(updated_at, "isoformat") else updated_at,
        }

    def get_case(self, case_id: str) -> dict[str, Any] | None:
        p = self._p()
        with self._conn() as conn:
            row = self._exec(conn, f"SELECT * FROM cases WHERE id = {p}", (case_id,)).fetchone()
            if not row:
                return None
            return self._hydrate_case(conn, row)

    def list_cases_for_user(self, user_id: str) -> list[dict[str, Any]]:
        p = self._p()
        with self._conn() as conn:
            rows = self._exec(
                conn,
                f"SELECT * FROM cases WHERE user_id = {p} ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
            return [self._hydrate_case(conn, row) for row in rows]

    def update_case(
        self, case_id: str, updates: dict[str, Any], event: str | None = None
    ) -> dict[str, Any] | None:
        p = self._p()
        now = _now_iso()
        with self._conn() as conn:
            exists = self._exec(conn, f"SELECT id FROM cases WHERE id = {p}", (case_id,)).fetchone()
            if not exists:
                return None

            sets: list[str] = [f"updated_at = {p}"]
            params: list[Any] = [now]

            col_map = {
                "status": "status",
                "daily_room_rate": "daily_room_rate",
                "printed_total": "printed_total",
                "diagnosis": "diagnosis",
                "hospital_name": "hospital_name",
                "patient_name": "patient_name",
                "uhid": "uhid",
                "clause_source": "clause_source",
                "clause_source_message": "clause_source_message",
                "expires_at": "expires_at",
            }
            for key, col in col_map.items():
                if key in updates:
                    sets.append(f"{col} = {p}")
                    params.append(updates[key])

            if "verified_by_user" in updates:
                sets.append(f"verified_by_user = {p}")
                val = bool(updates["verified_by_user"])
                params.append(val if self.backend == "postgres" else int(val))

            if "clauses_confirmed" in updates:
                sets.append(f"clauses_confirmed = {p}")
                val = bool(updates["clauses_confirmed"])
                params.append(val if self.backend == "postgres" else int(val))

            if "evaluation" in updates:
                sets.append(f"evaluation_json = {p}")
                params.append(json.dumps(updates["evaluation"]) if updates["evaluation"] is not None else None)

            if "letter" in updates:
                sets.append(f"letter_json = {p}")
                letter_val = updates["letter"]
                encrypted_letter = encrypt_str(json.dumps(letter_val)) if letter_val is not None else None
                params.append(encrypted_letter)
                if letter_val is not None:
                    self._exec(
                        conn,
                        f"INSERT INTO draft_letters (id, case_id, letter_type, letter_json, created_at) VALUES ({p},{p},{p},{p},{p})",
                        (str(uuid.uuid4()), case_id, letter_val.get("letter_type", "query"), encrypted_letter, now),
                    )

            params.append(case_id)
            self._exec(
                conn,
                f"UPDATE cases SET {', '.join(sets)} WHERE id = {p}",
                tuple(params),
            )

            if "policy_limits" in updates:
                self._exec(conn, f"DELETE FROM policy_limits WHERE case_id = {p}", (case_id,))
                self._exec(
                    conn,
                    f"INSERT INTO policy_limits (case_id, limits_json) VALUES ({p},{p})",
                    (case_id, json.dumps(updates["policy_limits"])),
                )

            if "bill_items" in updates:
                self._exec(conn, f"DELETE FROM bill_items WHERE case_id = {p}", (case_id,))
                for idx, item in enumerate(updates["bill_items"]):
                    self._exec(
                        conn,
                        f"INSERT INTO bill_items (id, case_id, position, item_json) VALUES ({p},{p},{p},{p})",
                        (str(item["id"]), case_id, idx, encrypt_str(json.dumps(item))),
                    )

            if event:
                self._exec(
                    conn,
                    f"INSERT INTO audit_logs (id, case_id, event_type, metadata_json, created_at) VALUES ({p},{p},{p},{p},{p})",
                    (str(uuid.uuid4()), case_id, event, "{}", now),
                )

            row = self._exec(conn, f"SELECT * FROM cases WHERE id = {p}", (case_id,)).fetchone()
            return self._hydrate_case(conn, row) if row else None

    def delete_case(self, case_id: str) -> bool:
        p = self._p()
        with self._conn() as conn:
            cur = self._exec(conn, f"DELETE FROM cases WHERE id = {p}", (case_id,))
            return (cur.rowcount or 0) > 0

    def add_pilot_inquiry(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = self._p()
        entry_id = str(uuid.uuid4())
        now = _now_iso()
        with self._conn() as conn:
            self._exec(
                conn,
                f"INSERT INTO pilot_inquiries (id, persona, name, organization, email, phone, monthly_volume, notes, created_at) VALUES ({p},{p},{p},{p},{p},{p},{p},{p},{p})",
                (
                    entry_id,
                    payload["persona"],
                    payload["name"],
                    payload.get("organization"),
                    payload["email"],
                    payload.get("phone"),
                    payload.get("monthly_volume"),
                    payload.get("notes"),
                    now,
                ),
            )
        return {"id": entry_id, "created_at": now, **payload}
