-- Production PostgreSQL 16 + pgvector schema aligned with app/db/database.py (SQLStore).
-- All child tables use ON DELETE CASCADE so deleting a case purges every related record.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'patient', -- patient | hospital | agent | employer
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
    expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '7 days'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL, -- policy_wording | policy_schedule | bill | rider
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
    confirmed_by_user BOOLEAN NOT NULL DEFAULT FALSE,
    embedding vector(768),
    fts_vector tsvector GENERATED ALWAYS AS (
        to_tsvector('english', coalesce(clause_code, '') || ' ' || coalesce(title, '') || ' ' || coalesce(raw_text, ''))
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_cases_user_id ON cases (user_id);
CREATE INDEX IF NOT EXISTS idx_policy_clauses_case_id ON policy_clauses (case_id);
CREATE INDEX IF NOT EXISTS idx_clauses_fts ON policy_clauses USING GIN (fts_vector);
CREATE INDEX IF NOT EXISTS idx_clauses_embedding ON policy_clauses USING hnsw (embedding vector_cosine_ops);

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
    letter_type TEXT NOT NULL, -- query | appeal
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
