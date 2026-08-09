from app.database.connection import Database


SCHEMA = """
CREATE TABLE IF NOT EXISTS private_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    ciphertext BLOB NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    profile_updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS consents (
    session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
    policy_version TEXT NOT NULL,
    personal_use_confirmed INTEGER NOT NULL,
    truthful_information_confirmed INTEGER NOT NULL,
    sensitive_data_handling_acknowledged INTEGER NOT NULL,
    no_purchase_or_bind_confirmed INTEGER NOT NULL,
    consented_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS route_attempts (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    registry_id TEXT NOT NULL,
    registry_snapshot TEXT NOT NULL,
    distinct_rate_source_id TEXT NOT NULL,
    lifecycle TEXT NOT NULL CHECK (lifecycle IN ('pending', 'complete')),
    outcome_status TEXT CHECK (
        outcome_status IS NULL OR outcome_status IN (
            'quoted_comparable', 'quoted_non_comparable', 'estimate_only',
            'callback_required', 'manual_handoff', 'ineligible',
            'affinity_restricted', 'specialty_only', 'duplicate_rate_source',
            'not_currently_writing', 'blocked', 'unreachable', 'unresolved'
        )
    ),
    reason_code TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_attempts_session ON route_attempts(session_id);

CREATE TABLE IF NOT EXISTS evidence_records (
    id TEXT PRIMARY KEY,
    attempt_id TEXT NOT NULL REFERENCES route_attempts(id) ON DELETE CASCADE,
    artifact_type TEXT NOT NULL,
    outcome_status TEXT CHECK (
        outcome_status IS NULL OR outcome_status IN (
            'quoted_comparable', 'quoted_non_comparable', 'estimate_only',
            'callback_required', 'manual_handoff', 'ineligible',
            'affinity_restricted', 'specialty_only', 'duplicate_rate_source',
            'not_currently_writing', 'blocked', 'unreachable', 'unresolved'
        )
    ),
    source_url TEXT,
    public_phone_route TEXT,
    captured_at TEXT NOT NULL,
    evidence_hash TEXT NOT NULL,
    artifact_path TEXT NOT NULL,
    redaction_confirmed INTEGER NOT NULL,
    structured_outcome_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_evidence_attempt ON evidence_records(attempt_id);

CREATE TABLE IF NOT EXISTS quote_results (
    id TEXT PRIMARY KEY,
    attempt_id TEXT NOT NULL REFERENCES route_attempts(id) ON DELETE CASCADE,
    provider_name TEXT NOT NULL,
    original_premium TEXT NOT NULL,
    billing_period TEXT NOT NULL,
    currency TEXT NOT NULL,
    annual_premium TEXT NOT NULL,
    quote_reference_id TEXT,
    effective_date TEXT,
    expiry_or_guarantee_date TEXT,
    verification_may_change_premium INTEGER NOT NULL,
    captured_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_quotes_attempt ON quote_results(attempt_id);

CREATE TABLE IF NOT EXISTS coverage_items (
    id TEXT PRIMARY KEY,
    quote_id TEXT NOT NULL REFERENCES quote_results(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    included INTEGER,
    limit_amount TEXT,
    deductible_amount TEXT
);

PRAGMA user_version = 1;
"""


def initialize_schema(database: Database) -> None:
    database.initialize_directory()
    with database.connect() as connection:
        connection.executescript(SCHEMA)
