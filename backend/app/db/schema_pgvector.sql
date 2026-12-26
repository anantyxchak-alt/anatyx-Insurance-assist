-- Production PostgreSQL 16 + pgvector + Full-Text Search schema for Anatyx.
-- All foreign keys use ON DELETE CASCADE so a single DELETE on `cases` purges
-- every extracted item, citation, verdict, letter, and audit reference.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE,
    auth_provider TEXT NOT NULL DEFAULT 'guest',
    role TEXT NOT NULL DEFAULT 'patient', -- patient | hospital | agent | employer
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'uploaded', -- uploaded | processing | review | completed | failed
    is_sample BOOLEAN NOT NULL DEFAULT FALSE,
    sample_id TEXT,
    consent_at TIMESTAMPTZ NOT NULL,
    disclaimer_ack BOOLEAN NOT NULL DEFAULT TRUE,
    hospital_name TEXT,
    patient_label TEXT, -- redacted or local-only alias
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '7 days')
);

CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL, -- policy_wording | policy_schedule | bill | rider
    filename TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    page_count INTEGER NOT NULL DEFAULT 1,
    ocr_quality_score NUMERIC(4,2),
    sha256_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS policy_clauses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    clause_code TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    rule_type TEXT NOT NULL,
    page_number INTEGER NOT NULL,
    raw_text TEXT NOT NULL,
    embedding vector(768), -- matches Gemini text-embedding-004
    fts_vector tsvector GENERATED ALWAYS AS (
        to_tsvector('english', coalesce(clause_code, '') || ' ' || coalesce(title, '') || ' ' || coalesce(raw_text, ''))
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_clauses_fts ON policy_clauses USING GIN (fts_vector);
CREATE INDEX IF NOT EXISTS idx_clauses_embedding ON policy_clauses USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS policy_limits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL UNIQUE REFERENCES cases(id) ON DELETE CASCADE,
    policy_name TEXT,
    insurer_name TEXT,
    policy_number TEXT,
    sum_insured NUMERIC(12,2) NOT NULL DEFAULT 500000,
    room_rent_daily_cap NUMERIC(12,2),
    icu_daily_cap NUMERIC(12,2),
    proportionate_deduction_applies BOOLEAN NOT NULL DEFAULT TRUE,
    deductible_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    copay_pct NUMERIC(5,2) NOT NULL DEFAULT 0,
    excluded_categories TEXT[] NOT NULL DEFAULT ARRAY['consumables'],
    consumables_rider_active BOOLEAN NOT NULL DEFAULT FALSE,
    missing_fields TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    verified_by_user BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS bill_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    source_page INTEGER NOT NULL DEFAULT 1,
    description TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'unknown',
    quantity NUMERIC(10,2) NOT NULL DEFAULT 1,
    unit_price NUMERIC(12,2) NOT NULL DEFAULT 0,
    billed_amount NUMERIC(12,2) NOT NULL,
    room_linked BOOLEAN NOT NULL DEFAULT FALSE,
    days INTEGER,
    ocr_confidence NUMERIC(4,2) DEFAULT 0.95,
    verified_by_user BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS item_verdicts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bill_item_id UUID NOT NULL UNIQUE REFERENCES bill_items(id) ON DELETE CASCADE,
    status TEXT NOT NULL, -- likely_covered | likely_not_covered | needs_checking
    covered_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    cut_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    needs_checking_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    rule_applied TEXT NOT NULL,
    reason_plain TEXT NOT NULL,
    uncertainty_note TEXT,
    confidence TEXT NOT NULL,
    calculation_trace JSONB NOT NULL DEFAULT '[]'::JSONB
);

CREATE TABLE IF NOT EXISTS verdict_citations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    verdict_id UUID NOT NULL REFERENCES item_verdicts(id) ON DELETE CASCADE,
    clause_id UUID NOT NULL REFERENCES policy_clauses(id) ON DELETE CASCADE,
    relevance_score NUMERIC(8,5),
    match_type TEXT NOT NULL -- vector | fts | hybrid
);

CREATE TABLE IF NOT EXISTS draft_letters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    letter_type TEXT NOT NULL, -- query | appeal
    subject TEXT NOT NULL,
    content_md TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pilot_inquiries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    persona TEXT NOT NULL, -- patient | hospital | agent | employer
    name TEXT NOT NULL,
    organization TEXT,
    email TEXT NOT NULL,
    phone TEXT,
    monthly_volume TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL, -- uploaded | pii_masked | llm_called | reviewed | letter_generated | deleted
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB, -- NEVER store raw PII here
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
