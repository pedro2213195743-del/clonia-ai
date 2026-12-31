"""Motor relacional multiempresa de CLONIA AI (SQLite ejecutable + paridad con PostgreSQL)."""
from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid.uuid4())


SCHEMA_SQLITE = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    phone TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    account_type TEXT NOT NULL,
    email_verified INTEGER NOT NULL DEFAULT 0,
    phone_verified INTEGER NOT NULL DEFAULT 0,
    totp_secret TEXT,
    two_factor_enabled INTEGER NOT NULL DEFAULT 0,
    pin_hash TEXT,
    biometric_enabled INTEGER NOT NULL DEFAULT 0,
    locale TEXT NOT NULL DEFAULT 'es-MX',
    timezone TEXT NOT NULL DEFAULT 'America/Mexico_City',
    currency TEXT NOT NULL DEFAULT 'MXN',
    avatar_url TEXT,
    platform_role TEXT NOT NULL DEFAULT 'USUARIO',
    is_active INTEGER NOT NULL DEFAULT 1,
    deleted_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_sessions (
    jti TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    device_name TEXT NOT NULL,
    ip_address TEXT,
    is_revoked INTEGER NOT NULL DEFAULT 0,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS organizations (
    id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    commercial_name TEXT,
    tax_id TEXT,
    industry TEXT,
    country TEXT NOT NULL DEFAULT 'México',
    city TEXT NOT NULL DEFAULT 'Puebla',
    timezone TEXT NOT NULL DEFAULT 'America/Mexico_City',
    currency TEXT NOT NULL DEFAULT 'MXN',
    emergency_stop_active INTEGER NOT NULL DEFAULT 0,
    emergency_stopped_at TEXT,
    max_discount_pct TEXT NOT NULL DEFAULT '10.00',
    min_margin_pct TEXT NOT NULL DEFAULT '15.00',
    default_tax_pct TEXT NOT NULL DEFAULT '16.00',
    return_policy TEXT DEFAULT 'Devoluciones sujetas a revisión dentro de 15 días naturales con empaque original.',
    delivery_terms TEXT DEFAULT 'Entrega estándar en 24-72 horas hábiles tras confirmación.',
    deleted_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS roles (
    id TEXT PRIMARY KEY,
    organization_id TEXT REFERENCES organizations(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    is_system INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS permissions (
    id TEXT PRIMARY KEY,
    role_id TEXT NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    resource TEXT NOT NULL,
    action TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS organization_members (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id TEXT REFERENCES roles(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'active',
    joined_at TEXT NOT NULL,
    UNIQUE(organization_id, user_id)
);

CREATE TABLE IF NOT EXISTS voice_profiles (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    provider TEXT NOT NULL DEFAULT 'synthetic_preset',
    external_voice_id TEXT,
    is_cloned INTEGER NOT NULL DEFAULT 0,
    consent_record_id TEXT,
    identity_verified INTEGER NOT NULL DEFAULT 0,
    speed REAL NOT NULL DEFAULT 1.0,
    pitch REAL NOT NULL DEFAULT 0.0,
    expressiveness REAL NOT NULL DEFAULT 0.7,
    pause_scale REAL NOT NULL DEFAULT 1.0,
    pronunciation_map TEXT NOT NULL DEFAULT '{}',
    synthetic_disclosure_enabled INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS digital_clones (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    created_by TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    role_archetype TEXT NOT NULL DEFAULT 'ejecutivo_profesional',
    objective TEXT NOT NULL,
    avatar_url TEXT,
    voice_profile_id TEXT REFERENCES voice_profiles(id) ON DELETE SET NULL,
    autonomy_level INTEGER NOT NULL DEFAULT 2,
    active_mode TEXT NOT NULL DEFAULT 'estandar',
    business_hours TEXT NOT NULL DEFAULT '{"lun_vie":"09:00-19:00"}',
    permissions_scope TEXT NOT NULL DEFAULT '["chat","quotes","tasks"]',
    is_active INTEGER NOT NULL DEFAULT 1,
    status_sphere TEXT NOT NULL DEFAULT 'available',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clone_profiles (
    id TEXT PRIMARY KEY,
    clone_id TEXT UNIQUE NOT NULL REFERENCES digital_clones(id) ON DELETE CASCADE,
    owner_display_name TEXT NOT NULL,
    profession TEXT,
    economic_activity TEXT,
    formality INTEGER NOT NULL DEFAULT 75,
    kindness INTEGER NOT NULL DEFAULT 85,
    empathy INTEGER NOT NULL DEFAULT 80,
    humor INTEGER NOT NULL DEFAULT 20,
    seriousness INTEGER NOT NULL DEFAULT 75,
    creativity INTEGER NOT NULL DEFAULT 60,
    persuasion INTEGER NOT NULL DEFAULT 70,
    patience INTEGER NOT NULL DEFAULT 90,
    detail_level INTEGER NOT NULL DEFAULT 70,
    emoji_usage INTEGER NOT NULL DEFAULT 25,
    response_length INTEGER NOT NULL DEFAULT 55,
    negotiation_skill INTEGER NOT NULL DEFAULT 65,
    pronoun_treatment TEXT NOT NULL DEFAULT 'usted',
    greeting_templates TEXT NOT NULL DEFAULT '[]',
    farewell_templates TEXT NOT NULL DEFAULT '[]',
    preferred_words TEXT NOT NULL DEFAULT '[]',
    forbidden_words TEXT NOT NULL DEFAULT '[]',
    sales_techniques TEXT NOT NULL DEFAULT '[]',
    objection_handlers TEXT NOT NULL DEFAULT '{}',
    sample_messages TEXT NOT NULL DEFAULT '[]',
    extracted_style_summary TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_documents (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    uploaded_by TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    folder TEXT NOT NULL,
    title TEXT NOT NULL,
    file_format TEXT NOT NULL,
    source_reference TEXT NOT NULL,
    confidentiality_level TEXT NOT NULL DEFAULT 'internal',
    authorized_clone_ids TEXT NOT NULL DEFAULT '[]',
    valid_from TEXT,
    valid_until TEXT,
    processing_status TEXT NOT NULL DEFAULT 'indexed',
    conflict_notes TEXT,
    current_version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_versions (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL,
    checksum_sha256 TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    extracted_text TEXT,
    created_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_id TEXT NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contacts (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    email TEXT,
    phone TEXT,
    company_name TEXT,
    funnel_stage TEXT NOT NULL DEFAULT 'prospecto_nuevo',
    marketing_consent INTEGER NOT NULL DEFAULT 0,
    opted_out INTEGER NOT NULL DEFAULT 0,
    tags TEXT NOT NULL DEFAULT '[]',
    next_followup_at TEXT,
    satisfaction_score INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    memory_scope TEXT NOT NULL,
    contact_id TEXT REFERENCES contacts(id) ON DELETE CASCADE,
    conversation_id TEXT,
    memory_key TEXT NOT NULL,
    memory_value TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    expires_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS channels (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    assigned_clone_id TEXT REFERENCES digital_clones(id) ON DELETE SET NULL,
    channel_type TEXT NOT NULL,
    display_name TEXT NOT NULL,
    external_account_id TEXT,
    is_connected INTEGER NOT NULL DEFAULT 0,
    config_metadata TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    channel_id TEXT REFERENCES channels(id) ON DELETE SET NULL,
    contact_id TEXT REFERENCES contacts(id) ON DELETE SET NULL,
    assigned_clone_id TEXT REFERENCES digital_clones(id) ON DELETE SET NULL,
    assigned_human_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    human_takeover_active INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'nuevo',
    priority TEXT NOT NULL DEFAULT 'normal',
    dissatisfaction_detected INTEGER NOT NULL DEFAULT 0,
    ai_summary TEXT,
    labels TEXT NOT NULL DEFAULT '[]',
    last_message_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    sender_type TEXT NOT NULL,
    content TEXT NOT NULL,
    cited_document_ids TEXT NOT NULL DEFAULT '[]',
    ai_provider_used TEXT,
    ai_model_used TEXT,
    tokens_used INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd TEXT NOT NULL DEFAULT '0.000000',
    feedback_rating INTEGER,
    owner_correction TEXT,
    idempotency_key TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(organization_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS message_attachments (
    id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    file_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    storage_key TEXT NOT NULL,
    is_synthetic_voice INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    sku TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    category TEXT,
    unit_price TEXT NOT NULL,
    min_allowed_price TEXT NOT NULL,
    unit_cost TEXT NOT NULL DEFAULT '0.00',
    tax_rate_pct TEXT NOT NULL DEFAULT '16.00',
    currency TEXT NOT NULL DEFAULT 'MXN',
    clone_authorized INTEGER NOT NULL DEFAULT 1,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    UNIQUE(organization_id, sku)
);

CREATE TABLE IF NOT EXISTS inventory (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT UNIQUE NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity_available INTEGER NOT NULL DEFAULT 0,
    low_stock_threshold INTEGER NOT NULL DEFAULT 5,
    warehouse_location TEXT DEFAULT 'Matriz',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS promotions (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    discount_pct TEXT NOT NULL,
    valid_from TEXT NOT NULL,
    valid_until TEXT NOT NULL,
    applicable_product_ids TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1,
    UNIQUE(organization_id, code)
);

CREATE TABLE IF NOT EXISTS quotes (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    folio TEXT NOT NULL,
    contact_id TEXT REFERENCES contacts(id) ON DELETE SET NULL,
    created_by_clone_id TEXT REFERENCES digital_clones(id) ON DELETE SET NULL,
    customer_name TEXT NOT NULL,
    customer_email TEXT,
    customer_phone TEXT,
    currency TEXT NOT NULL DEFAULT 'MXN',
    subtotal TEXT NOT NULL,
    discount_total TEXT NOT NULL,
    tax_total TEXT NOT NULL,
    grand_total TEXT NOT NULL,
    valid_until TEXT NOT NULL,
    commercial_terms TEXT,
    qr_verification_hash TEXT,
    pdf_storage_path TEXT,
    status TEXT NOT NULL DEFAULT 'emitida',
    created_at TEXT NOT NULL,
    UNIQUE(organization_id, folio)
);

CREATE TABLE IF NOT EXISTS quote_items (
    id TEXT PRIMARY KEY,
    quote_id TEXT NOT NULL REFERENCES quotes(id) ON DELETE CASCADE,
    product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
    description TEXT NOT NULL,
    quantity TEXT NOT NULL,
    unit_price TEXT NOT NULL,
    discount_pct TEXT NOT NULL,
    tax_pct TEXT NOT NULL,
    line_subtotal TEXT NOT NULL,
    line_total TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    quote_id TEXT UNIQUE REFERENCES quotes(id) ON DELETE SET NULL,
    contact_id TEXT REFERENCES contacts(id) ON DELETE SET NULL,
    order_number TEXT NOT NULL,
    total_amount TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT 'MXN',
    payment_status TEXT NOT NULL DEFAULT 'pendiente',
    fulfillment_status TEXT NOT NULL DEFAULT 'registrado',
    created_at TEXT NOT NULL,
    UNIQUE(organization_id, order_number)
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    assigned_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_by_clone_id TEXT REFERENCES digital_clones(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    description TEXT,
    priority TEXT NOT NULL DEFAULT 'normal',
    recurrence_rule TEXT,
    due_at TEXT,
    status TEXT NOT NULL DEFAULT 'pendiente',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS appointments (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    contact_id TEXT REFERENCES contacts(id) ON DELETE SET NULL,
    clone_id TEXT REFERENCES digital_clones(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    location_or_link TEXT,
    external_calendar_provider TEXT,
    external_event_id TEXT,
    status TEXT NOT NULL DEFAULT 'confirmada',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS automations (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    clone_id TEXT REFERENCES digital_clones(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    trigger_type TEXT NOT NULL,
    conditions_json TEXT NOT NULL DEFAULT '[]',
    actions_json TEXT NOT NULL DEFAULT '[]',
    schedule_cron TEXT,
    max_executions_per_hour INTEGER NOT NULL DEFAULT 30,
    dedup_window_seconds INTEGER NOT NULL DEFAULT 300,
    is_paused INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS automation_runs (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    automation_id TEXT NOT NULL REFERENCES automations(id) ON DELETE CASCADE,
    trigger_event_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    execution_log TEXT NOT NULL DEFAULT '{}',
    retry_count INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    clone_id TEXT REFERENCES digital_clones(id) ON DELETE SET NULL,
    conversation_id TEXT REFERENCES conversations(id) ON DELETE SET NULL,
    action_category TEXT NOT NULL,
    requested_action TEXT NOT NULL,
    reason TEXT NOT NULL,
    recipient_display TEXT NOT NULL,
    consequences TEXT NOT NULL,
    amount_involved TEXT,
    currency TEXT DEFAULT 'MXN',
    context_snapshot TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'pendiente',
    decided_by TEXT REFERENCES users(id) ON DELETE SET NULL,
    decision_notes TEXT,
    expires_at TEXT NOT NULL,
    decided_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'normal',
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    contains_confidential_info INTEGER NOT NULL DEFAULT 0,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    plan_code TEXT NOT NULL,
    price_mxn TEXT NOT NULL,
    monthly_ai_responses_limit INTEGER NOT NULL,
    max_clones INTEGER NOT NULL,
    billing_provider TEXT NOT NULL DEFAULT 'google_play_billing',
    external_purchase_token TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    current_period_start TEXT NOT NULL,
    current_period_end TEXT NOT NULL,
    coupon_code TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payments (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    subscription_id TEXT REFERENCES subscriptions(id) ON DELETE SET NULL,
    amount_mxn TEXT NOT NULL,
    provider TEXT NOT NULL,
    provider_transaction_id TEXT UNIQUE NOT NULL,
    verified_on_server INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS usage_records (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    clone_id TEXT REFERENCES digital_clones(id) ON DELETE SET NULL,
    usage_type TEXT NOT NULL,
    units TEXT NOT NULL,
    provider_name TEXT NOT NULL,
    estimated_cost_mxn TEXT NOT NULL DEFAULT '0.0000',
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_providers (
    id TEXT PRIMARY KEY,
    provider_code TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    default_model TEXT NOT NULL,
    is_enabled INTEGER NOT NULL DEFAULT 1,
    fallback_priority INTEGER NOT NULL DEFAULT 1,
    input_cost_per_1k_usd TEXT NOT NULL,
    output_cost_per_1k_usd TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    organization_id TEXT,
    actor_user_id TEXT,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    target_resource TEXT NOT NULL,
    target_id TEXT,
    ip_address TEXT,
    metadata_sanitized TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS consent_records (
    id TEXT PRIMARY KEY,
    organization_id TEXT REFERENCES organizations(id) ON DELETE CASCADE,
    user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
    consent_type TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    granted INTEGER NOT NULL,
    verification_evidence_hash TEXT,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS integration_connections (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    connector_code TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'disconnected',
    encrypted_credentials_ref TEXT,
    scopes_granted TEXT NOT NULL DEFAULT '[]',
    contract_version TEXT NOT NULL DEFAULT 'v1.0',
    last_healthcheck_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(organization_id, connector_code)
);

CREATE TABLE IF NOT EXISTS chofi_trips (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    passenger_name TEXT NOT NULL,
    origin_address TEXT NOT NULL,
    destination_address TEXT NOT NULL,
    exact_distance_meters INTEGER NOT NULL,
    rate_per_km_mxn TEXT NOT NULL,
    calculated_fare_mxn TEXT NOT NULL,
    price_frozen INTEGER NOT NULL DEFAULT 0,
    frozen_at TEXT,
    driver_assigned TEXT,
    status TEXT NOT NULL DEFAULT 'cotizado',
    rating INTEGER,
    created_at TEXT NOT NULL
);
"""


class DatabaseManager:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(SCHEMA_SQLITE)
            now = utc_now_iso()
            providers = [
                ("google_gemini", "Google Gemini", "gemini-2.5-flash", 1, "0.000150", "0.000600"),
                ("openai", "OpenAI", "gpt-4o-mini", 2, "0.000150", "0.000600"),
                ("anthropic_claude", "Anthropic Claude", "claude-3-5-haiku-latest", 3, "0.000800", "0.004000"),
                ("local_ollama", "Local Compatible (Ollama/vLLM)", "llama3.1:8b", 4, "0.000000", "0.000000"),
            ]
            for code, name, model, prio, in_cost, out_cost in providers:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ai_providers
                    (id, provider_code, display_name, default_model, is_enabled, fallback_priority, input_cost_per_1k_usd, output_cost_per_1k_usd, updated_at)
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)
                    """,
                    (new_id(), code, name, model, prio, in_cost, out_cost, now),
                )
            conn.commit()
        finally:
            conn.close()

    @contextmanager
    def connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
