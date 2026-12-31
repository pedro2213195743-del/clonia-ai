-- =============================================================================
-- CLONIA AI — Esquema Relacional Multiempresa (PostgreSQL 16 + pgvector)
-- Migración: 001_postgresql_pgvector_schema.sql
-- Cobertura: 36 entidades obligatorias, aislamiento por organización (RLS),
--            aritmética decimal exacta, auditoría y borrado controlado.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- 1. Users
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    phone VARCHAR(32) UNIQUE,
    password_hash TEXT NOT NULL,
    full_name VARCHAR(180) NOT NULL,
    account_type VARCHAR(40) NOT NULL CHECK (account_type IN ('personal', 'profesional_independiente', 'emprendedor', 'empresa', 'corporativo')),
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    phone_verified BOOLEAN NOT NULL DEFAULT FALSE,
    totp_secret_encrypted TEXT,
    two_factor_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    pin_hash TEXT,
    biometric_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    locale VARCHAR(16) NOT NULL DEFAULT 'es-MX',
    timezone VARCHAR(64) NOT NULL DEFAULT 'America/Mexico_City',
    currency VARCHAR(8) NOT NULL DEFAULT 'MXN',
    avatar_url TEXT,
    platform_role VARCHAR(32) NOT NULL DEFAULT 'USUARIO' CHECK (platform_role IN ('SUPERADMIN', 'ADMIN', 'SOPORTE', 'FINANZAS', 'OPERADOR', 'USUARIO')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Organizations
CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    name VARCHAR(200) NOT NULL,
    commercial_name VARCHAR(200),
    tax_id VARCHAR(32),
    industry VARCHAR(120),
    country VARCHAR(80) NOT NULL DEFAULT 'México',
    city VARCHAR(120) NOT NULL DEFAULT 'Puebla',
    timezone VARCHAR(64) NOT NULL DEFAULT 'America/Mexico_City',
    currency VARCHAR(8) NOT NULL DEFAULT 'MXN',
    emergency_stop_active BOOLEAN NOT NULL DEFAULT FALSE,
    emergency_stopped_at TIMESTAMPTZ,
    max_discount_pct NUMERIC(5,2) NOT NULL DEFAULT 10.00 CHECK (max_discount_pct >= 0 AND max_discount_pct <= 100),
    min_margin_pct NUMERIC(5,2) NOT NULL DEFAULT 15.00 CHECK (min_margin_pct >= 0 AND min_margin_pct <= 100),
    default_tax_pct NUMERIC(5,2) NOT NULL DEFAULT 16.00 CHECK (default_tax_pct >= 0 AND default_tax_pct <= 100),
    return_policy TEXT,
    delivery_terms TEXT,
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Roles
CREATE TABLE roles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    code VARCHAR(50) NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    is_system BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (organization_id, code)
);

-- 4. Permissions
CREATE TABLE permissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    role_id UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    resource VARCHAR(80) NOT NULL,
    action VARCHAR(40) NOT NULL CHECK (action IN ('read', 'create', 'update', 'delete', 'approve', 'export', 'emergency_stop')),
    UNIQUE (role_id, resource, action)
);

-- 5. OrganizationMembers
CREATE TABLE organization_members (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id UUID REFERENCES roles(id) ON DELETE SET NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'active' CHECK (status IN ('invited', 'active', 'suspended')),
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (organization_id, user_id)
);

-- 6. VoiceProfiles
CREATE TABLE voice_profiles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    provider VARCHAR(50) NOT NULL DEFAULT 'synthetic_preset',
    external_voice_id VARCHAR(180),
    is_cloned BOOLEAN NOT NULL DEFAULT FALSE,
    consent_record_id UUID,
    identity_verified BOOLEAN NOT NULL DEFAULT FALSE,
    speed NUMERIC(3,2) NOT NULL DEFAULT 1.00 CHECK (speed BETWEEN 0.50 AND 2.00),
    pitch NUMERIC(4,2) NOT NULL DEFAULT 0.00,
    expressiveness NUMERIC(3,2) NOT NULL DEFAULT 0.70,
    pause_scale NUMERIC(3,2) NOT NULL DEFAULT 1.00,
    pronunciation_map JSONB NOT NULL DEFAULT '{}'::jsonb,
    synthetic_disclosure_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(32) NOT NULL DEFAULT 'active' CHECK (status IN ('pending_consent', 'training', 'active', 'revoked', 'deleted')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. DigitalClones
CREATE TABLE digital_clones (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    created_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    name VARCHAR(120) NOT NULL,
    role_archetype VARCHAR(64) NOT NULL DEFAULT 'ejecutivo_profesional',
    objective TEXT NOT NULL,
    avatar_url TEXT,
    voice_profile_id UUID REFERENCES voice_profiles(id) ON DELETE SET NULL,
    autonomy_level SMALLINT NOT NULL DEFAULT 2 CHECK (autonomy_level BETWEEN 1 AND 5),
    active_mode VARCHAR(32) NOT NULL DEFAULT 'estandar' CHECK (active_mode IN (
        'estandar', 'espejo', 'vacaciones', 'reunion', 'conduccion',
        'internacional', 'entrevista', 'negociacion', 'familiar',
        'descanso', 'presentador', 'proactivo'
    )),
    business_hours JSONB NOT NULL DEFAULT '{"mon_fri":"09:00-19:00","sat":"09:00-14:00"}'::jsonb,
    permissions_scope JSONB NOT NULL DEFAULT '["chat","quotes","tasks"]'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    status_sphere VARCHAR(24) NOT NULL DEFAULT 'available' CHECK (status_sphere IN ('available', 'listening', 'processing', 'completed', 'auth_required', 'error', 'suspended')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. CloneProfiles (Etapas 1, 2 y 3: Identidad, 13 Sliders de Personalidad y Estilo)
CREATE TABLE clone_profiles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    clone_id UUID UNIQUE NOT NULL REFERENCES digital_clones(id) ON DELETE CASCADE,
    owner_display_name VARCHAR(160) NOT NULL,
    profession VARCHAR(140),
    economic_activity VARCHAR(160),
    formality SMALLINT NOT NULL DEFAULT 75 CHECK (formality BETWEEN 0 AND 100),
    kindness SMALLINT NOT NULL DEFAULT 85 CHECK (kindness BETWEEN 0 AND 100),
    empathy SMALLINT NOT NULL DEFAULT 80 CHECK (empathy BETWEEN 0 AND 100),
    humor SMALLINT NOT NULL DEFAULT 20 CHECK (humor BETWEEN 0 AND 100),
    seriousness SMALLINT NOT NULL DEFAULT 75 CHECK (seriousness BETWEEN 0 AND 100),
    creativity SMALLINT NOT NULL DEFAULT 60 CHECK (creativity BETWEEN 0 AND 100),
    persuasion SMALLINT NOT NULL DEFAULT 70 CHECK (persuasion BETWEEN 0 AND 100),
    patience SMALLINT NOT NULL DEFAULT 90 CHECK (patience BETWEEN 0 AND 100),
    detail_level SMALLINT NOT NULL DEFAULT 70 CHECK (detail_level BETWEEN 0 AND 100),
    emoji_usage SMALLINT NOT NULL DEFAULT 25 CHECK (emoji_usage BETWEEN 0 AND 100),
    response_length SMALLINT NOT NULL DEFAULT 55 CHECK (response_length BETWEEN 0 AND 100),
    negotiation_skill SMALLINT NOT NULL DEFAULT 65 CHECK (negotiation_skill BETWEEN 0 AND 100),
    pronoun_treatment VARCHAR(12) NOT NULL DEFAULT 'usted' CHECK (pronoun_treatment IN ('tu', 'usted')),
    greeting_templates JSONB NOT NULL DEFAULT '[]'::jsonb,
    farewell_templates JSONB NOT NULL DEFAULT '[]'::jsonb,
    preferred_words JSONB NOT NULL DEFAULT '[]'::jsonb,
    forbidden_words JSONB NOT NULL DEFAULT '[]'::jsonb,
    sales_techniques JSONB NOT NULL DEFAULT '[]'::jsonb,
    objection_handlers JSONB NOT NULL DEFAULT '{}'::jsonb,
    sample_messages JSONB NOT NULL DEFAULT '[]'::jsonb,
    extracted_style_summary TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. KnowledgeDocuments
CREATE TABLE knowledge_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    uploaded_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    folder VARCHAR(64) NOT NULL CHECK (folder IN (
        'Productos', 'Servicios', 'Precios', 'Promociones', 'Clientes',
        'Políticas', 'Garantías', 'Procesos', 'Inventarios', 'Información personal'
    )),
    title VARCHAR(240) NOT NULL,
    file_format VARCHAR(24) NOT NULL,
    source_reference TEXT NOT NULL,
    confidentiality_level VARCHAR(24) NOT NULL DEFAULT 'internal' CHECK (confidentiality_level IN ('public', 'internal', 'confidential', 'restricted')),
    authorized_clone_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    valid_from DATE,
    valid_until DATE,
    processing_status VARCHAR(32) NOT NULL DEFAULT 'indexed' CHECK (processing_status IN ('pending', 'processing', 'indexed', 'conflict_detected', 'error')),
    conflict_notes TEXT,
    current_version INT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. DocumentVersions
CREATE TABLE document_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    version_number INT NOT NULL,
    checksum_sha256 VARCHAR(64) NOT NULL,
    storage_key TEXT NOT NULL,
    extracted_text TEXT,
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (document_id, version_number)
);

-- 11. DocumentChunks (pgvector búsqueda semántica)
CREATE TABLE document_chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_id UUID NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    version_number INT NOT NULL,
    chunk_index INT NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(1536),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 12. Contacts (CRM Clientes y Prospectos)
CREATE TABLE contacts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    full_name VARCHAR(180) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(40),
    company_name VARCHAR(180),
    funnel_stage VARCHAR(32) NOT NULL DEFAULT 'prospecto_nuevo' CHECK (funnel_stage IN (
        'prospecto_nuevo', 'contactado', 'interesado', 'calificado',
        'cotizacion_enviada', 'negociacion', 'venta_ganada', 'venta_perdida'
    )),
    marketing_consent BOOLEAN NOT NULL DEFAULT FALSE,
    opted_out BOOLEAN NOT NULL DEFAULT FALSE,
    tags JSONB NOT NULL DEFAULT '[]'::jsonb,
    next_followup_at TIMESTAMPTZ,
    satisfaction_score SMALLINT CHECK (satisfaction_score BETWEEN 1 AND 5),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 13. Memories (Personal, Comercial, Clientes, Temporal con aislamiento estricto)
CREATE TABLE memories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    memory_scope VARCHAR(24) NOT NULL CHECK (memory_scope IN ('personal', 'commercial', 'customer', 'temporal')),
    contact_id UUID REFERENCES contacts(id) ON DELETE CASCADE,
    conversation_id UUID,
    memory_key VARCHAR(160) NOT NULL,
    memory_value TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_customer_memory_isolation CHECK (
        (memory_scope = 'customer' AND contact_id IS NOT NULL) OR
        (memory_scope <> 'customer')
    )
);

-- 14. Channels
CREATE TABLE channels (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    assigned_clone_id UUID REFERENCES digital_clones(id) ON DELETE SET NULL,
    channel_type VARCHAR(40) NOT NULL CHECK (channel_type IN (
        'whatsapp_cloud_api', 'facebook_messenger', 'instagram_pro',
        'telegram_bot', 'gmail', 'outlook', 'web_chat', 'contact_form', 'in_app'
    )),
    display_name VARCHAR(140) NOT NULL,
    external_account_id VARCHAR(180),
    webhook_verify_token_hash TEXT,
    is_connected BOOLEAN NOT NULL DEFAULT FALSE,
    config_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 15. Conversations (Bandeja Unificada)
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    channel_id UUID REFERENCES channels(id) ON DELETE SET NULL,
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,
    assigned_clone_id UUID REFERENCES digital_clones(id) ON DELETE SET NULL,
    assigned_human_id UUID REFERENCES users(id) ON DELETE SET NULL,
    human_takeover_active BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(32) NOT NULL DEFAULT 'nuevo' CHECK (status IN (
        'nuevo', 'en_atencion', 'esperando_respuesta', 'cotizacion_enviada',
        'seguimiento', 'venta_concretada', 'transferido_a_humano', 'cerrado'
    )),
    priority VARCHAR(16) NOT NULL DEFAULT 'normal' CHECK (priority IN ('baja', 'normal', 'alta', 'urgente')),
    dissatisfaction_detected BOOLEAN NOT NULL DEFAULT FALSE,
    ai_summary TEXT,
    labels JSONB NOT NULL DEFAULT '[]'::jsonb,
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 16. Messages (con clave de deduplicación idempotency_key)
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    sender_type VARCHAR(20) NOT NULL CHECK (sender_type IN ('customer', 'clone', 'owner_human', 'system')),
    content TEXT NOT NULL,
    cited_document_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    ai_provider_used VARCHAR(48),
    ai_model_used VARCHAR(80),
    tokens_used INT NOT NULL DEFAULT 0,
    estimated_cost_usd NUMERIC(10,6) NOT NULL DEFAULT 0,
    feedback_rating SMALLINT CHECK (feedback_rating IN (-1, 0, 1)),
    owner_correction TEXT,
    idempotency_key VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (organization_id, idempotency_key)
);

-- 17. MessageAttachments
CREATE TABLE message_attachments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    message_id UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    file_name VARCHAR(240) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    storage_key TEXT NOT NULL,
    is_synthetic_voice BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 18. Products
CREATE TABLE products (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    sku VARCHAR(64) NOT NULL,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    category VARCHAR(100),
    unit_price NUMERIC(14,2) NOT NULL CHECK (unit_price >= 0),
    min_allowed_price NUMERIC(14,2) NOT NULL CHECK (min_allowed_price >= 0),
    unit_cost NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    tax_rate_pct NUMERIC(5,2) NOT NULL DEFAULT 16.00,
    currency VARCHAR(8) NOT NULL DEFAULT 'MXN',
    clone_authorized BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (organization_id, sku)
);

-- 19. Inventory
CREATE TABLE inventory (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id UUID UNIQUE NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity_available INT NOT NULL DEFAULT 0 CHECK (quantity_available >= 0),
    low_stock_threshold INT NOT NULL DEFAULT 5,
    warehouse_location VARCHAR(120) DEFAULT 'Matriz',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 20. Promotions
CREATE TABLE promotions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    code VARCHAR(50) NOT NULL,
    name VARCHAR(160) NOT NULL,
    discount_pct NUMERIC(5,2) NOT NULL CHECK (discount_pct > 0 AND discount_pct <= 100),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    applicable_product_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (organization_id, code)
);

-- 21. Quotes (Cotizaciones Profesionales con precisión Decimal)
CREATE TABLE quotes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    folio VARCHAR(40) NOT NULL,
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,
    created_by_clone_id UUID REFERENCES digital_clones(id) ON DELETE SET NULL,
    customer_name VARCHAR(180) NOT NULL,
    customer_email VARCHAR(255),
    customer_phone VARCHAR(40),
    currency VARCHAR(8) NOT NULL DEFAULT 'MXN',
    subtotal NUMERIC(14,2) NOT NULL,
    discount_total NUMERIC(14,2) NOT NULL DEFAULT 0.00,
    tax_total NUMERIC(14,2) NOT NULL DEFAULT 0.00,
    grand_total NUMERIC(14,2) NOT NULL,
    valid_until DATE NOT NULL,
    commercial_terms TEXT,
    qr_verification_hash VARCHAR(128),
    pdf_storage_path TEXT,
    status VARCHAR(24) NOT NULL DEFAULT 'emitida' CHECK (status IN ('borrador', 'pendiente_aprobacion', 'emitida', 'aceptada', 'rechazada', 'convertida_pedido', 'vencida')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (organization_id, folio)
);

-- 22. QuoteItems
CREATE TABLE quote_items (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    quote_id UUID NOT NULL REFERENCES quotes(id) ON DELETE CASCADE,
    product_id UUID REFERENCES products(id) ON DELETE SET NULL,
    description VARCHAR(240) NOT NULL,
    quantity NUMERIC(12,3) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14,2) NOT NULL CHECK (unit_price >= 0),
    discount_pct NUMERIC(5,2) NOT NULL DEFAULT 0.00 CHECK (discount_pct >= 0 AND discount_pct <= 100),
    tax_pct NUMERIC(5,2) NOT NULL DEFAULT 16.00 CHECK (tax_pct >= 0 AND tax_pct <= 100),
    line_subtotal NUMERIC(14,2) NOT NULL,
    line_total NUMERIC(14,2) NOT NULL
);

-- 23. Orders
CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    quote_id UUID UNIQUE REFERENCES quotes(id) ON DELETE SET NULL,
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,
    order_number VARCHAR(40) NOT NULL,
    total_amount NUMERIC(14,2) NOT NULL,
    currency VARCHAR(8) NOT NULL DEFAULT 'MXN',
    payment_status VARCHAR(24) NOT NULL DEFAULT 'pendiente' CHECK (payment_status IN ('pendiente', 'confirmado', 'reembolsado')),
    fulfillment_status VARCHAR(24) NOT NULL DEFAULT 'registrado' CHECK (fulfillment_status IN ('registrado', 'preparando', 'enviado', 'entregado', 'cancelado')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (organization_id, order_number)
);

-- 24. Tasks
CREATE TABLE tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    assigned_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    created_by_clone_id UUID REFERENCES digital_clones(id) ON DELETE SET NULL,
    title VARCHAR(220) NOT NULL,
    description TEXT,
    priority VARCHAR(16) NOT NULL DEFAULT 'normal' CHECK (priority IN ('baja', 'normal', 'alta', 'urgente')),
    recurrence_rule VARCHAR(120),
    due_at TIMESTAMPTZ,
    status VARCHAR(24) NOT NULL DEFAULT 'pendiente' CHECK (status IN ('pendiente', 'en_progreso', 'completada', 'cancelada')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 25. Appointments
CREATE TABLE appointments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,
    clone_id UUID REFERENCES digital_clones(id) ON DELETE SET NULL,
    title VARCHAR(200) NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,
    location_or_link TEXT,
    external_calendar_provider VARCHAR(32),
    external_event_id VARCHAR(180),
    status VARCHAR(24) NOT NULL DEFAULT 'confirmada' CHECK (status IN ('pendiente', 'confirmada', 'reprogramada', 'cancelada', 'completada')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 26. Automations (CUANDO + CONDICIÓN + ACCIÓN)
CREATE TABLE automations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    clone_id UUID REFERENCES digital_clones(id) ON DELETE SET NULL,
    name VARCHAR(180) NOT NULL,
    trigger_type VARCHAR(64) NOT NULL,
    conditions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    schedule_cron VARCHAR(64),
    max_executions_per_hour INT NOT NULL DEFAULT 30,
    dedup_window_seconds INT NOT NULL DEFAULT 300,
    is_paused BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 27. AutomationRuns
CREATE TABLE automation_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    automation_id UUID NOT NULL REFERENCES automations(id) ON DELETE CASCADE,
    trigger_event_hash VARCHAR(128) NOT NULL,
    status VARCHAR(24) NOT NULL CHECK (status IN ('en_cola', 'ejecutando', 'completada', 'bloqueada_emergencia', 'requiere_aprobacion', 'fallida')),
    execution_log JSONB NOT NULL DEFAULT '{}'::jsonb,
    retry_count SMALLINT NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

-- 28. Approvals (Centro de Autorizaciones)
CREATE TABLE approvals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    clone_id UUID REFERENCES digital_clones(id) ON DELETE SET NULL,
    conversation_id UUID REFERENCES conversations(id) ON DELETE SET NULL,
    action_category VARCHAR(64) NOT NULL,
    requested_action TEXT NOT NULL,
    reason TEXT NOT NULL,
    recipient_display VARCHAR(180) NOT NULL,
    consequences TEXT NOT NULL,
    amount_involved NUMERIC(14,2),
    currency VARCHAR(8) DEFAULT 'MXN',
    context_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'pendiente' CHECK (status IN ('pendiente', 'autorizada_una_vez', 'autorizada_modificada', 'rechazada', 'atendida_humano', 'expirada', 'cancelada_emergencia')),
    decided_by UUID REFERENCES users(id) ON DELETE SET NULL,
    decision_notes TEXT,
    expires_at TIMESTAMPTZ NOT NULL,
    decided_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 29. Notifications
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category VARCHAR(40) NOT NULL,
    priority VARCHAR(16) NOT NULL DEFAULT 'normal',
    title VARCHAR(180) NOT NULL,
    body TEXT NOT NULL,
    contains_confidential_info BOOLEAN NOT NULL DEFAULT FALSE,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 30. Subscriptions
CREATE TABLE subscriptions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    plan_code VARCHAR(32) NOT NULL CHECK (plan_code IN ('FREE', 'PERSONAL', 'PRO', 'BUSINESS', 'ENTERPRISE')),
    price_mxn NUMERIC(10,2) NOT NULL,
    monthly_ai_responses_limit INT NOT NULL,
    max_clones INT NOT NULL,
    billing_provider VARCHAR(32) NOT NULL DEFAULT 'google_play_billing',
    external_purchase_token TEXT,
    status VARCHAR(24) NOT NULL DEFAULT 'active' CHECK (status IN ('trial', 'active', 'past_due', 'cancelled', 'expired')),
    current_period_start TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    current_period_end TIMESTAMPTZ NOT NULL,
    coupon_code VARCHAR(40),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 31. Payments
CREATE TABLE payments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    subscription_id UUID REFERENCES subscriptions(id) ON DELETE SET NULL,
    amount_mxn NUMERIC(12,2) NOT NULL,
    provider VARCHAR(32) NOT NULL,
    provider_transaction_id VARCHAR(180) UNIQUE NOT NULL,
    verified_on_server BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(24) NOT NULL CHECK (status IN ('pending', 'confirmed', 'failed', 'refunded')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 32. UsageRecords
CREATE TABLE usage_records (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    clone_id UUID REFERENCES digital_clones(id) ON DELETE SET NULL,
    usage_type VARCHAR(32) NOT NULL CHECK (usage_type IN ('ai_response', 'voice_tts_seconds', 'voice_stt_seconds', 'document_ocr_pages', 'whatsapp_template')),
    units NUMERIC(12,2) NOT NULL,
    provider_name VARCHAR(48) NOT NULL,
    estimated_cost_mxn NUMERIC(12,4) NOT NULL DEFAULT 0,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 33. AIProviders
CREATE TABLE ai_providers (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    provider_code VARCHAR(40) UNIQUE NOT NULL CHECK (provider_code IN ('openai', 'google_gemini', 'anthropic_claude', 'local_ollama')),
    display_name VARCHAR(100) NOT NULL,
    default_model VARCHAR(100) NOT NULL,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    fallback_priority SMALLINT NOT NULL DEFAULT 1,
    input_cost_per_1k_usd NUMERIC(10,6) NOT NULL,
    output_cost_per_1k_usd NUMERIC(10,6) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 34. AuditLogs
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
    actor_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    actor_role VARCHAR(40) NOT NULL,
    action VARCHAR(120) NOT NULL,
    target_resource VARCHAR(80) NOT NULL,
    target_id VARCHAR(120),
    ip_address VARCHAR(64),
    metadata_sanitized JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 35. ConsentRecords (Privacidad LFPDPPP, Voz Sintética y Grabaciones)
CREATE TABLE consent_records (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    consent_type VARCHAR(64) NOT NULL CHECK (consent_type IN ('privacy_notice_lfpdppp', 'terms_of_service', 'voice_cloning_biometric', 'call_recording', 'marketing_messages')),
    policy_version VARCHAR(24) NOT NULL,
    granted BOOLEAN NOT NULL,
    verification_evidence_hash VARCHAR(128),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 36. IntegrationConnections (WhatsApp, Google, Microsoft, CHOFÍ, AUTOCEO)
CREATE TABLE integration_connections (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    connector_code VARCHAR(48) NOT NULL CHECK (connector_code IN (
        'whatsapp_cloud', 'meta_messenger', 'instagram_pro', 'telegram_bot',
        'google_workspace', 'microsoft_365', 'chofi_mobility', 'autoceo_erp', 'voip_telephony'
    )),
    status VARCHAR(24) NOT NULL DEFAULT 'disconnected' CHECK (status IN ('disconnected', 'configured', 'active', 'error')),
    encrypted_credentials_ref TEXT,
    scopes_granted JSONB NOT NULL DEFAULT '[]'::jsonb,
    contract_version VARCHAR(24) NOT NULL DEFAULT 'v1.0',
    last_healthcheck_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (organization_id, connector_code)
);

-- Índices estratégicos y aislamiento multi-tenant
CREATE INDEX idx_clones_org ON digital_clones(organization_id);
CREATE INDEX idx_docs_org_folder ON knowledge_documents(organization_id, folder);
CREATE INDEX idx_memories_org_scope_contact ON memories(organization_id, memory_scope, contact_id);
CREATE INDEX idx_conversations_org_status ON conversations(organization_id, status, last_message_at DESC);
CREATE INDEX idx_messages_conv_created ON messages(conversation_id, created_at ASC);
CREATE INDEX idx_quotes_org_folio ON quotes(organization_id, folio);
CREATE INDEX idx_approvals_org_status ON approvals(organization_id, status);
CREATE INDEX idx_usage_org_recorded ON usage_records(organization_id, recorded_at DESC);
CREATE INDEX idx_audit_org_created ON audit_logs(organization_id, created_at DESC);

-- Política Row-Level Security (RLS) de ejemplo para aislamiento estricto por empresa
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE memories ENABLE ROW LEVEL SECURITY;
ALTER TABLE quotes ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_conversations ON conversations
    USING (organization_id = NULLIF(current_setting('app.current_org_id', TRUE), '')::UUID);
CREATE POLICY tenant_isolation_memories ON memories
    USING (organization_id = NULLIF(current_setting('app.current_org_id', TRUE), '')::UUID);
CREATE POLICY tenant_isolation_quotes ON quotes
    USING (organization_id = NULLIF(current_setting('app.current_org_id', TRUE), '')::UUID);
CREATE POLICY tenant_isolation_docs ON knowledge_documents
    USING (organization_id = NULLIF(current_setting('app.current_org_id', TRUE), '')::UUID);
