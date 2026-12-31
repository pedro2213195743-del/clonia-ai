"""API Principal de CLONIA AI v0.3.0 (FastAPI) — Fases 1, 2 y 3 Acumulativas."""
from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import Settings, get_settings
from .database import DatabaseManager, new_id, utc_now_iso
from .security import (
    create_jwt_token,
    decode_jwt_token,
    generate_totp_secret,
    hash_secret,
    verify_secret,
    verify_totp_code,
    write_audit_log,
)
from .services.ai_engine import analyze_communication_style, generate_clone_reply
from .services.autonomy_integrations_billing import (
    SUBSCRIPTION_PLANS_MXN,
    autoceo_operational_snapshot,
    chofi_accept_trip,
    chofi_quote_and_register_trip,
    estimate_plan_unit_economics,
    evaluate_action_autonomy,
    register_cloned_voice_profile,
    run_automation_flow,
    trigger_emergency_stop,
)
from .services.commercial_and_quotes import (
    convert_quote_to_order,
    create_quote_with_limits,
    decide_approval_request,
    duplicate_existing_quote,
)
from .services.knowledge_and_memory import (
    add_document_version,
    get_isolated_memories,
    ingest_document,
    resolve_document_conflict,
    save_memory,
    semantic_search_knowledge,
    update_or_deactivate_memory,
)
from .services.phase4_5_6_enterprise import (
    activate_or_change_subscription,
    build_executive_analytics_report,
    check_subscription_quota_available,
    execute_premium_mode_action,
    export_analytics_binary,
    generate_personalized_daily_briefing,
    handoff_task_between_clones,
    install_official_automation_templates,
    purchase_extra_ai_credits,
    schedule_appointment_checked,
    translate_business_text,
)
from .services.omnicanal_and_crm import (
    apply_message_learning_feedback,
    check_whatsapp_24h_window_and_consent,
    get_crm_funnel_board,
    process_whatsapp_inbound_event,
    revert_last_clone_learning,
    run_training_lab_evaluation,
    update_contact_crm_stage,
    verify_whatsapp_webhook_signature,
)


# --------------------------- Esquemas Pydantic v2 ---------------------------
class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=8)
    full_name: str
    phone: Optional[str] = None
    account_type: str = Field(default="emprendedor")
    organization_name: str
    commercial_name: Optional[str] = None
    city: str = "Puebla"
    country: str = "México"
    pin_code: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str
    totp_code: Optional[str] = None
    device_name: str = "Android Galaxy S26 Ultra"


class CloneCreateRequest(BaseModel):
    name: str
    role_archetype: str = "vendedor_experto"
    objective: str
    autonomy_level: int = Field(default=3, ge=1, le=5)
    owner_display_name: str
    profession: Optional[str] = None
    economic_activity: Optional[str] = None
    formality: int = Field(default=75, ge=0, le=100)
    kindness: int = Field(default=85, ge=0, le=100)
    empathy: int = Field(default=80, ge=0, le=100)
    humor: int = Field(default=20, ge=0, le=100)
    seriousness: int = Field(default=75, ge=0, le=100)
    creativity: int = Field(default=60, ge=0, le=100)
    persuasion: int = Field(default=75, ge=0, le=100)
    patience: int = Field(default=90, ge=0, le=100)
    detail_level: int = Field(default=70, ge=0, le=100)
    emoji_usage: int = Field(default=25, ge=0, le=100)
    response_length: int = Field(default=55, ge=0, le=100)
    negotiation_skill: int = Field(default=70, ge=0, le=100)
    pronoun_treatment: str = Field(default="usted", pattern="^(tu|usted)$")
    greeting_templates: List[str] = Field(default_factory=list)
    farewell_templates: List[str] = Field(default_factory=list)
    preferred_words: List[str] = Field(default_factory=list)
    forbidden_words: List[str] = Field(default_factory=list)
    sample_messages: List[str] = Field(default_factory=list)
    permissions_scope: List[str] = Field(default_factory=lambda: ["chat", "quotes", "tasks"])


class ProductCreateRequest(BaseModel):
    sku: str
    name: str
    description: Optional[str] = None
    category: str = "General"
    unit_price: str
    min_allowed_price: str
    unit_cost: str = "0.00"
    tax_rate_pct: str = "16.00"
    initial_stock: int = 10
    low_stock_threshold: int = 5
    clone_authorized: bool = True


class KnowledgeUploadRequest(BaseModel):
    folder: str
    title: str
    file_format: str
    source_reference: str
    content_base64: str
    confidentiality_level: str = "internal"
    authorized_clone_ids: List[str] = Field(default_factory=list)
    valid_from: Optional[str] = None
    valid_until: Optional[str] = None


class DocumentVersionUpdateRequest(BaseModel):
    file_format: str
    content_base64: str


class MemoryCreateRequest(BaseModel):
    memory_scope: str
    memory_key: str
    memory_value: str
    contact_id: Optional[str] = None
    conversation_id: Optional[str] = None
    expires_at: Optional[str] = None


class MemoryUpdateRequest(BaseModel):
    memory_value: Optional[str] = None
    is_active: Optional[bool] = None


class ContactCreateRequest(BaseModel):
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    company_name: Optional[str] = None
    marketing_consent: bool = True


class ContactStageUpdateRequest(BaseModel):
    funnel_stage: str
    next_followup_at: Optional[str] = None
    satisfaction_score: Optional[int] = None


class ChatMessageRequest(BaseModel):
    clone_id: str
    contact_id: Optional[str] = None
    conversation_id: Optional[str] = None
    message: str
    idempotency_key: Optional[str] = None
    preferred_provider: str = "auto"


class MessageFeedbackRequest(BaseModel):
    clone_id: str
    rating: int = Field(ge=-1, le=1)
    owner_correction: Optional[str] = None
    ban_expression: Optional[str] = None
    save_as_ideal: bool = False


class TrainingLabRequest(BaseModel):
    clone_id: str
    scenario_code: str = "solicita_descuento"
    custom_prompt: Optional[str] = None


class QuoteCreateRequest(BaseModel):
    customer_name: str
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    contact_id: Optional[str] = None
    clone_id: Optional[str] = None
    items: List[Dict[str, Any]]
    requested_by_ai: bool = True


class ApprovalDecisionRequest(BaseModel):
    decision: str
    modified_discount_pct: Optional[str] = None
    decision_notes: Optional[str] = None


class WhatsAppInboundRequest(BaseModel):
    clone_id: str
    wa_phone: str
    wa_profile_name: str = "Cliente WhatsApp"
    wamid: str
    text_body: str


class WhatsAppWindowCheckRequest(BaseModel):
    contact_id: str
    is_marketing_message: bool = False
    approved_template_name: Optional[str] = None


class AutomationCreateRequest(BaseModel):
    name: str
    clone_id: Optional[str] = None
    trigger_type: str
    conditions: List[Dict[str, Any]] = Field(default_factory=list)
    actions: List[Dict[str, Any]] = Field(default_factory=list)


class ChofiTripRequest(BaseModel):
    passenger_name: str
    origin_address: str
    destination_address: str
    exact_distance_meters: int
    accept_immediately: bool = False


class VoiceCloneRequest(BaseModel):
    voice_name: str
    explicit_consent_granted: bool
    identity_verified: bool
    is_third_party_voice: bool = False
    third_party_verifiable_consent_hash: Optional[str] = None
    intended_use: str = "customer_service"



class CloneHandoffRequest(BaseModel):
    source_clone_id: str
    target_clone_id: str
    required_permission: str
    task_title: str
    conversation_id: Optional[str] = None
    handoff_context: str = ""


class AppointmentCreateRequest(BaseModel):
    title: str
    starts_at_iso: str
    ends_at_iso: str
    contact_id: Optional[str] = None
    clone_id: Optional[str] = None
    location_or_link: str = "Videollamada / Oficina"


class ModeExecuteRequest(BaseModel):
    mode: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class TranslateRequest(BaseModel):
    text: str
    target_language: str = "en"


class SubscriptionChangeRequest(BaseModel):
    plan_code: str
    billing_provider: str = "google_play_billing"
    purchase_token: Optional[str] = None
    coupon_code: Optional[str] = None


class BuyCreditsRequest(BaseModel):
    extra_responses: int = 500
    price_mxn: str = "79.00"


def create_app(custom_settings: Optional[Settings] = None) -> FastAPI:
    settings = custom_settings or get_settings()
    db = DatabaseManager(settings.database_path)

    app = FastAPI(
        title="CLONIA AI — Plataforma Multiempresa de Clones Digitales",
        description="API REST oficial v0.3.0 (Fases 1, 2 y 3 acumulativas: Aprendizaje, Omnicanalidad WhatsApp Cloud API, CRM y Ventas).",
        version=settings.app_version,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.db = db
    app.state.settings = settings

    def get_current_context(authorization: str = Header(default="")) -> Dict[str, Any]:
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token Bearer requerido.")
        raw_token = authorization.split(" ", 1)[1].strip()
        try:
            payload = decode_jwt_token(raw_token, settings.jwt_secret)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

        with db.connection() as conn:
            sess = conn.execute(
                "SELECT is_revoked FROM user_sessions WHERE jti = ? AND user_id = ?",
                (payload["jti"], payload["sub"]),
            ).fetchone()
            if not sess or int(sess["is_revoked"]) == 1:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión revocada o inválida.")
            user = conn.execute(
                "SELECT id, email, full_name, platform_role, is_active, deleted_at FROM users WHERE id = ?",
                (payload["sub"],),
            ).fetchone()
            if not user or int(user["is_active"]) == 0 or user["deleted_at"] is not None:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Cuenta inactiva o eliminada.")
        return {
            "user_id": payload["sub"],
            "org_id": payload["org_id"],
            "jti": payload["jti"],
            "platform_role": user["platform_role"],
            "full_name": user["full_name"],
        }

    @app.get("/api/v1/health")
    def healthcheck() -> Dict[str, Any]:
        return {
            "status": "ok",
            "product": "CLONIA AI",
            "version": settings.app_version,
            "configured_integrations": {
                "openai": bool(settings.openai_api_key),
                "google_gemini": bool(settings.gemini_api_key),
                "anthropic_claude": bool(settings.anthropic_api_key),
                "whatsapp_cloud_api": bool(settings.whatsapp_cloud_token),
                "elevenlabs_voice": bool(settings.elevenlabs_api_key),
                "chofi_adapter": True,
                "autoceo_adapter": True,
            },
        }

    # ------------------------ 1. REGISTRO Y SEGURIDAD ------------------------
    @app.post("/api/v1/auth/register", status_code=201)
    def register(req: RegisterRequest) -> Dict[str, Any]:
        valid_types = {"personal", "profesional_independiente", "emprendedor", "empresa", "corporativo"}
        if req.account_type not in valid_types:
            raise HTTPException(status_code=400, detail="Tipo de cuenta inválido.")
        now = utc_now_iso()
        user_id = new_id()
        org_id = new_id()
        role_id = new_id()
        totp_secret = generate_totp_secret()
        pw_hash = hash_secret(req.password)
        pin_hash = hash_secret(req.pin_code) if req.pin_code else None

        with db.connection() as conn:
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (req.email.lower().strip(),)).fetchone()
            if existing:
                raise HTTPException(status_code=409, detail="El correo ya está registrado.")

            conn.execute(
                """
                INSERT INTO users
                (id, email, phone, password_hash, full_name, account_type, totp_secret, pin_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, req.email.lower().strip(), req.phone, pw_hash, req.full_name, req.account_type, totp_secret, pin_hash, now, now),
            )
            conn.execute(
                """
                INSERT INTO organizations
                (id, owner_user_id, name, commercial_name, country, city, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (org_id, user_id, req.organization_name, req.commercial_name or req.organization_name, req.country, req.city, now, now),
            )
            conn.execute(
                "INSERT INTO roles (id, organization_id, code, name, is_system) VALUES (?, ?, 'OWNER', 'Propietario', 1)",
                (role_id, org_id),
            )
            conn.execute(
                "INSERT INTO organization_members (id, organization_id, user_id, role_id, status, joined_at) VALUES (?, ?, ?, ?, 'active', ?)",
                (new_id(), org_id, user_id, role_id, now),
            )
            period_end = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
            conn.execute(
                """
                INSERT INTO subscriptions
                (id, organization_id, plan_code, price_mxn, monthly_ai_responses_limit, max_clones, status, current_period_start, current_period_end, created_at)
                VALUES (?, ?, 'PRO', '299.00', 1500, 3, 'trial', ?, ?, ?)
                """,
                (new_id(), org_id, now, period_end, now),
            )
            token, jti, exp = create_jwt_token(
                {"sub": user_id, "org_id": org_id},
                settings.jwt_secret,
                settings.access_token_ttl_minutes,
            )
            conn.execute(
                "INSERT INTO user_sessions (jti, user_id, device_name, ip_address, expires_at, created_at) VALUES (?, ?, 'Registro Inicial', '127.0.0.1', ?, ?)",
                (jti, user_id, exp, now),
            )
            write_audit_log(conn, "USUARIO", "auth.register", "users", org_id, user_id, user_id)

        return {
            "user_id": user_id,
            "organization_id": org_id,
            "access_token": token,
            "totp_provisioning_secret": totp_secret,
            "account_type": req.account_type,
        }

    @app.post("/api/v1/auth/login")
    def login(req: LoginRequest) -> Dict[str, Any]:
        with db.connection() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE email = ? AND deleted_at IS NULL",
                (req.email.lower().strip(),),
            ).fetchone()
            if not user or not verify_secret(req.password, user["password_hash"]):
                raise HTTPException(status_code=401, detail="Credenciales inválidas.")
            if int(user["two_factor_enabled"]) == 1:
                if not req.totp_code or not verify_totp_code(user["totp_secret"], req.totp_code):
                    raise HTTPException(status_code=401, detail="Código 2FA requerido o inválido.")
            member = conn.execute(
                "SELECT organization_id FROM organization_members WHERE user_id = ? AND status = 'active' LIMIT 1",
                (user["id"],),
            ).fetchone()
            org_id = member["organization_id"]
            token, jti, exp = create_jwt_token(
                {"sub": user["id"], "org_id": org_id},
                settings.jwt_secret,
                settings.access_token_ttl_minutes,
            )
            conn.execute(
                "INSERT INTO user_sessions (jti, user_id, device_name, ip_address, expires_at, created_at) VALUES (?, ?, ?, '127.0.0.1', ?, ?)",
                (jti, user["id"], req.device_name, exp, utc_now_iso()),
            )
            write_audit_log(conn, user["platform_role"], "auth.login", "user_sessions", org_id, user["id"], jti)
            return {"access_token": token, "user_id": user["id"], "organization_id": org_id, "session_jti": jti}

    @app.post("/api/v1/auth/sessions/revoke-all")
    def revoke_all_sessions(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            cur = conn.execute("UPDATE user_sessions SET is_revoked = 1 WHERE user_id = ?", (ctx["user_id"],))
            write_audit_log(conn, ctx["platform_role"], "auth.revoke_all_sessions", "user_sessions", ctx["org_id"], ctx["user_id"])
            return {"revoked_sessions": cur.rowcount}

    @app.get("/api/v1/privacy/export")
    def export_personal_data(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            user = conn.execute("SELECT id, email, phone, full_name, account_type, locale, created_at FROM users WHERE id = ?", (ctx["user_id"],)).fetchone()
            clones = conn.execute("SELECT id, name, role_archetype, objective, autonomy_level FROM digital_clones WHERE organization_id = ?", (ctx["org_id"],)).fetchall()
            memories = conn.execute("SELECT id, memory_scope, memory_key, memory_value FROM memories WHERE organization_id = ?", (ctx["org_id"],)).fetchall()
            write_audit_log(conn, ctx["platform_role"], "privacy.export_data", "users", ctx["org_id"], ctx["user_id"])
            return {
                "exported_at": utc_now_iso(),
                "user": dict(user),
                "clones": [dict(c) for c in clones],
                "memories": [dict(m) for m in memories],
            }

    @app.delete("/api/v1/privacy/delete-account")
    def delete_account_permanently(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        now = utc_now_iso()
        with db.connection() as conn:
            conn.execute("UPDATE user_sessions SET is_revoked = 1 WHERE user_id = ?", (ctx["user_id"],))
            conn.execute(
                "UPDATE users SET is_active = 0, deleted_at = ?, email = ?, phone = NULL, totp_secret = NULL WHERE id = ?",
                (now, f"deleted_{ctx['user_id']}@redacted.clonia.local", ctx["user_id"]),
            )
            write_audit_log(conn, ctx["platform_role"], "privacy.delete_account", "users", ctx["org_id"], ctx["user_id"])
            return {"deleted": True, "deleted_at": now}

    # ------------------------ 2. CLONES Y LABORATORIO (FASE 2) ---------------
    @app.post("/api/v1/clones", status_code=201)
    def create_clone(req: CloneCreateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        style_analysis = analyze_communication_style(
            owner_name=req.owner_display_name,
            pronoun_treatment=req.pronoun_treatment,
            formality=req.formality,
            emoji_usage=req.emoji_usage,
            sample_messages=req.sample_messages,
            preferred_words=req.preferred_words,
            forbidden_words=req.forbidden_words,
            greeting_templates=req.greeting_templates,
            farewell_templates=req.farewell_templates,
        )
        clone_id = new_id()
        now = utc_now_iso()
        with db.connection() as conn:
            sub = conn.execute(
                "SELECT max_clones FROM subscriptions WHERE organization_id = ? ORDER BY created_at DESC LIMIT 1",
                (ctx["org_id"],),
            ).fetchone()
            current_cnt = conn.execute(
                "SELECT COUNT(*) AS cnt FROM digital_clones WHERE organization_id = ?",
                (ctx["org_id"],),
            ).fetchone()["cnt"]
            if sub and int(current_cnt) >= int(sub["max_clones"]):
                raise HTTPException(status_code=403, detail="Límite de clones de su plan actual alcanzado.")

            conn.execute(
                """
                INSERT INTO digital_clones
                (id, organization_id, created_by, name, role_archetype, objective, autonomy_level, permissions_scope, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (clone_id, ctx["org_id"], ctx["user_id"], req.name, req.role_archetype, req.objective, req.autonomy_level, json.dumps(req.permissions_scope), now, now),
            )
            conn.execute(
                """
                INSERT INTO clone_profiles
                (id, clone_id, owner_display_name, profession, economic_activity,
                 formality, kindness, empathy, humor, seriousness, creativity, persuasion,
                 patience, detail_level, emoji_usage, response_length, negotiation_skill,
                 pronoun_treatment, greeting_templates, farewell_templates, preferred_words,
                 forbidden_words, sample_messages, extracted_style_summary, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id(),
                    clone_id,
                    req.owner_display_name,
                    req.profession,
                    req.economic_activity,
                    req.formality,
                    req.kindness,
                    req.empathy,
                    req.humor,
                    req.seriousness,
                    req.creativity,
                    req.persuasion,
                    req.patience,
                    req.detail_level,
                    req.emoji_usage,
                    req.response_length,
                    req.negotiation_skill,
                    req.pronoun_treatment,
                    json.dumps(req.greeting_templates, ensure_ascii=False),
                    json.dumps(req.farewell_templates, ensure_ascii=False),
                    json.dumps(req.preferred_words, ensure_ascii=False),
                    json.dumps(req.forbidden_words, ensure_ascii=False),
                    json.dumps(req.sample_messages, ensure_ascii=False),
                    style_analysis["extracted_style_summary"],
                    now,
                ),
            )
        return {"clone_id": clone_id, "name": req.name, "style_learning": style_analysis}

    @app.get("/api/v1/clones")
    def list_clones(ctx: Dict[str, Any] = Depends(get_current_context)) -> List[Dict[str, Any]]:
        with db.connection() as conn:
            rows = conn.execute(
                "SELECT id, name, role_archetype, objective, autonomy_level, active_mode, is_active, status_sphere FROM digital_clones WHERE organization_id = ?",
                (ctx["org_id"],),
            ).fetchall()
            return [dict(r) for r in rows]

    @app.post("/api/v1/clones/{clone_id}/revert-learning")
    def revert_clone_behavior(clone_id: str, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return revert_last_clone_learning(conn, ctx["org_id"], clone_id)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/training-lab/evaluate")
    def evaluate_clone_in_lab(req: TrainingLabRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return run_training_lab_evaluation(
                    conn=conn,
                    settings=settings,
                    organization_id=ctx["org_id"],
                    clone_id=req.clone_id,
                    scenario_code=req.scenario_code,
                    custom_prompt=req.custom_prompt,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ------------------------ 3. CATÁLOGO, CONOCIMIENTO Y MEMORIA ------------
    @app.post("/api/v1/products", status_code=201)
    def create_product(req: ProductCreateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        prod_id = new_id()
        now = utc_now_iso()
        with db.connection() as conn:
            conn.execute(
                """
                INSERT INTO products
                (id, organization_id, sku, name, description, category, unit_price, min_allowed_price, unit_cost, tax_rate_pct, clone_authorized, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prod_id,
                    ctx["org_id"],
                    req.sku,
                    req.name,
                    req.description,
                    req.category,
                    req.unit_price,
                    req.min_allowed_price,
                    req.unit_cost,
                    req.tax_rate_pct,
                    1 if req.clone_authorized else 0,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO inventory
                (id, organization_id, product_id, quantity_available, low_stock_threshold, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (new_id(), ctx["org_id"], prod_id, req.initial_stock, req.low_stock_threshold, now),
            )
        return {"product_id": prod_id, "sku": req.sku, "stock": req.initial_stock}

    @app.post("/api/v1/knowledge/documents", status_code=201)
    def upload_knowledge_document(req: KnowledgeUploadRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        raw_bytes = base64.b64decode(req.content_base64)
        with db.connection() as conn:
            try:
                return ingest_document(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    uploaded_by=ctx["user_id"],
                    folder=req.folder,
                    title=req.title,
                    file_format=req.file_format,
                    source_reference=req.source_reference,
                    raw_bytes=raw_bytes,
                    confidentiality_level=req.confidentiality_level,
                    authorized_clone_ids=req.authorized_clone_ids,
                    valid_from=req.valid_from,
                    valid_until=req.valid_until,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/knowledge/documents/{document_id}/versions", status_code=201)
    def upload_new_document_version(
        document_id: str,
        req: DocumentVersionUpdateRequest,
        ctx: Dict[str, Any] = Depends(get_current_context),
    ) -> Dict[str, Any]:
        raw_bytes = base64.b64decode(req.content_base64)
        with db.connection() as conn:
            try:
                return add_document_version(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    document_id=document_id,
                    updated_by=ctx["user_id"],
                    file_format=req.file_format,
                    raw_bytes=raw_bytes,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/v1/knowledge/documents/{document_id}/versions")
    def list_document_versions(document_id: str, ctx: Dict[str, Any] = Depends(get_current_context)) -> List[Dict[str, Any]]:
        with db.connection() as conn:
            doc = conn.execute("SELECT id FROM knowledge_documents WHERE id = ? AND organization_id = ?", (document_id, ctx["org_id"])).fetchone()
            if not doc:
                raise HTTPException(status_code=404, detail="Documento no encontrado.")
            rows = conn.execute(
                "SELECT version_number, checksum_sha256, storage_key, created_at FROM document_versions WHERE document_id = ? ORDER BY version_number ASC",
                (document_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    @app.post("/api/v1/knowledge/documents/{document_id}/resolve-conflict")
    def resolve_conflict_endpoint(document_id: str, keep_active: bool = True, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return resolve_document_conflict(conn, ctx["org_id"], document_id, keep_active=keep_active)
            except ValueError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/v1/knowledge/search")
    def search_knowledge(q: str, clone_id: Optional[str] = None, ctx: Dict[str, Any] = Depends(get_current_context)) -> List[Dict[str, Any]]:
        with db.connection() as conn:
            return semantic_search_knowledge(conn, ctx["org_id"], q, clone_id=clone_id)

    # ------------------------ 4. CRM Y MEMORIAS (FASES 2 Y 3) ----------------
    @app.post("/api/v1/contacts", status_code=201)
    def create_contact(req: ContactCreateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        cid = new_id()
        now = utc_now_iso()
        with db.connection() as conn:
            conn.execute(
                """
                INSERT INTO contacts
                (id, organization_id, full_name, email, phone, company_name, marketing_consent, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (cid, ctx["org_id"], req.full_name, req.email, req.phone, req.company_name, 1 if req.marketing_consent else 0, now, now),
            )
        return {"contact_id": cid, "full_name": req.full_name}

    @app.get("/api/v1/crm/funnel")
    def read_crm_funnel(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return get_crm_funnel_board(conn, ctx["org_id"])

    @app.patch("/api/v1/contacts/{contact_id}/stage")
    def change_contact_stage(contact_id: str, req: ContactStageUpdateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return update_contact_crm_stage(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    contact_id=contact_id,
                    funnel_stage=req.funnel_stage,
                    next_followup_at=req.next_followup_at,
                    satisfaction_score=req.satisfaction_score,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/memories", status_code=201)
    def add_memory(req: MemoryCreateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return save_memory(
                    conn,
                    organization_id=ctx["org_id"],
                    memory_scope=req.memory_scope,
                    memory_key=req.memory_key,
                    memory_value=req.memory_value,
                    contact_id=req.contact_id,
                    conversation_id=req.conversation_id,
                    expires_at=req.expires_at,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.patch("/api/v1/memories/{memory_id}")
    def modify_memory(memory_id: str, req: MemoryUpdateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return update_or_deactivate_memory(conn, ctx["org_id"], memory_id, new_value=req.memory_value, is_active=req.is_active)
            except ValueError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/v1/memories")
    def read_memories(contact_id: Optional[str] = None, conversation_id: Optional[str] = None, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return get_isolated_memories(conn, ctx["org_id"], contact_id=contact_id, conversation_id=conversation_id, include_personal_owner=True)

    # ------------------------ 5. CHAT IA Y WHATSAPP CLOUD API ----------------
    @app.post("/api/v1/chat/message")
    def process_chat_message(req: ChatMessageRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        now = utc_now_iso()
        with db.connection() as conn:
            if req.idempotency_key:
                existing_msg = conn.execute(
                    "SELECT id, conversation_id, content FROM messages WHERE organization_id = ? AND idempotency_key = ?",
                    (ctx["org_id"], req.idempotency_key),
                ).fetchone()
                if existing_msg:
                    return {
                        "deduplicated": True,
                        "message_id": existing_msg["id"],
                        "conversation_id": existing_msg["conversation_id"],
                        "note": "Mensaje duplicado interceptado mediante idempotency_key.",
                    }

            conv_id = req.conversation_id
            human_takeover = False
            if conv_id:
                conv = conn.execute(
                    "SELECT * FROM conversations WHERE id = ? AND organization_id = ?",
                    (conv_id, ctx["org_id"]),
                ).fetchone()
                if not conv:
                    raise HTTPException(status_code=404, detail="Conversación no encontrada en esta organización.")
                human_takeover = int(conv["human_takeover_active"]) == 1
            else:
                conv_id = new_id()
                conn.execute(
                    """
                    INSERT INTO conversations
                    (id, organization_id, contact_id, assigned_clone_id, status, last_message_at, created_at)
                    VALUES (?, ?, ?, ?, 'en_atencion', ?, ?)
                    """,
                    (conv_id, ctx["org_id"], req.contact_id, req.clone_id, now, now),
                )

            in_msg_id = new_id()
            conn.execute(
                """
                INSERT INTO messages
                (id, organization_id, conversation_id, sender_type, content, idempotency_key, created_at)
                VALUES (?, ?, ?, 'customer', ?, ?, ?)
                """,
                (in_msg_id, ctx["org_id"], conv_id, req.message, req.idempotency_key, now),
            )

            if human_takeover:
                return {
                    "deduplicated": False,
                    "conversation_id": conv_id,
                    "human_takeover_active": True,
                    "clone_reply": None,
                    "status": "paused_for_human_agent",
                }

            quota = check_subscription_quota_available(conn, ctx["org_id"])
            if not quota["allowed"]:
                raise HTTPException(
                    status_code=402,
                    detail=f"Cuota mensual de IA agotada ({quota['used']}/{quota['limit']} en plan {quota.get('plan_code')}). Adquiera créditos adicionales o actualice su suscripción.",
                )

            ai_out = generate_clone_reply(
                conn=conn,
                settings=settings,
                organization_id=ctx["org_id"],
                clone_id=req.clone_id,
                customer_message=req.message,
                contact_id=req.contact_id,
                conversation_id=conv_id,
                preferred_provider=req.preferred_provider,
            )

            if ai_out.get("dissatisfaction_detected"):
                conn.execute(
                    "UPDATE conversations SET priority = 'alta', dissatisfaction_detected = 1, status = 'transferido_a_humano', human_takeover_active = 1 WHERE id = ?",
                    (conv_id,),
                )

            clone_msg_id = None
            if ai_out.get("reply"):
                clone_msg_id = new_id()
                conn.execute(
                    """
                    INSERT INTO messages
                    (id, organization_id, conversation_id, sender_type, content, cited_document_ids, ai_provider_used, ai_model_used, tokens_used, created_at)
                    VALUES (?, ?, ?, 'clone', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clone_msg_id,
                        ctx["org_id"],
                        conv_id,
                        ai_out["reply"],
                        json.dumps(ai_out.get("cited_document_ids", [])),
                        ai_out.get("provider_used"),
                        ai_out.get("model_used"),
                        int(ai_out.get("tokens_used", 0)),
                        now,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO usage_records
                    (id, organization_id, clone_id, usage_type, units, provider_name, estimated_cost_mxn, recorded_at)
                    VALUES (?, ?, ?, 'ai_response', '1', ?, '0.0065', ?)
                    """,
                    (new_id(), ctx["org_id"], req.clone_id, ai_out.get("provider_used", "local"), now),
                )

            return {"deduplicated": False, "conversation_id": conv_id, "clone_message_id": clone_msg_id, **ai_out}

    @app.post("/api/v1/chat/messages/{message_id}/feedback")
    def submit_message_feedback(message_id: str, req: MessageFeedbackRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return apply_message_learning_feedback(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    clone_id=req.clone_id,
                    message_id=message_id,
                    rating=req.rating,
                    owner_correction=req.owner_correction,
                    ban_expression=req.ban_expression,
                    save_as_ideal=req.save_as_ideal,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/conversations/{conversation_id}/takeover")
    def toggle_human_takeover(conversation_id: str, active: bool = True, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            cur = conn.execute(
                """
                UPDATE conversations
                SET human_takeover_active = ?, assigned_human_id = ?, status = ?
                WHERE id = ? AND organization_id = ?
                """,
                (
                    1 if active else 0,
                    ctx["user_id"] if active else None,
                    "transferido_a_humano" if active else "en_atencion",
                    conversation_id,
                    ctx["org_id"],
                ),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Conversación no encontrada.")
            return {"conversation_id": conversation_id, "human_takeover_active": active}

    @app.get("/api/v1/webhooks/whatsapp")
    def whatsapp_webhook_verify(
        hub_mode: str = Query(default="", alias="hub.mode"),
        hub_verify_token: str = Query(default="", alias="hub.verify_token"),
        hub_challenge: str = Query(default="", alias="hub.challenge"),
    ) -> Response:
        if not settings.whatsapp_verify_token:
            raise HTTPException(status_code=503, detail="WHATSAPP_VERIFY_TOKEN no configurado en servidor.")
        if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
            return Response(content=hub_challenge, media_type="text/plain")
        raise HTTPException(status_code=403, detail="Token de verificación de WhatsApp inválido.")

    @app.post("/api/v1/webhooks/whatsapp/signature-check")
    async def whatsapp_signature_validate(request: Request, x_hub_signature_256: str = Header(default="")) -> Dict[str, Any]:
        raw = await request.body()
        if not settings.whatsapp_app_secret:
            raise HTTPException(status_code=503, detail="WHATSAPP_APP_SECRET requerido para validar webhooks reales de Meta.")
        ok = verify_whatsapp_webhook_signature(raw, x_hub_signature_256, settings.whatsapp_app_secret)
        if not ok:
            raise HTTPException(status_code=401, detail="Firma X-Hub-Signature-256 inválida.")
        return {"signature_verified": True}

    @app.post("/api/v1/channels/whatsapp/inbound")
    def whatsapp_authorized_inbound(req: WhatsAppInboundRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return process_whatsapp_inbound_event(
                conn=conn,
                settings=settings,
                organization_id=ctx["org_id"],
                clone_id=req.clone_id,
                wa_phone=req.wa_phone,
                wa_profile_name=req.wa_profile_name,
                wamid=req.wamid,
                text_body=req.text_body,
            )

    @app.post("/api/v1/channels/whatsapp/check-window")
    def whatsapp_check_window(req: WhatsAppWindowCheckRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return check_whatsapp_24h_window_and_consent(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    contact_id=req.contact_id,
                    is_marketing_message=req.is_marketing_message,
                    approved_template_name=req.approved_template_name,
                )
            except ValueError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ------------------------ 6. COTIZACIONES, APROBACIÓN Y PEDIDOS ----------
    @app.post("/api/v1/quotes", status_code=201)
    def generate_quote(req: QuoteCreateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return create_quote_with_limits(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    customer_name=req.customer_name,
                    items=req.items,
                    quotes_dir=settings.quotes_output_dir,
                    customer_email=req.customer_email,
                    customer_phone=req.customer_phone,
                    contact_id=req.contact_id,
                    clone_id=req.clone_id,
                    requested_by_ai=req.requested_by_ai,
                )
            except PermissionError as exc:
                raise HTTPException(status_code=423, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/quotes/{quote_id}/duplicate", status_code=201)
    def duplicate_quote_endpoint(quote_id: str, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return duplicate_existing_quote(conn, ctx["org_id"], quote_id, settings.quotes_output_dir)
            except ValueError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/quotes/{quote_id}/convert-to-order", status_code=201)
    def convert_quote_endpoint(quote_id: str, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return convert_quote_to_order(conn, ctx["org_id"], quote_id)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ------------------------ 7. AUTONOMÍA, APROBACIONES Y EMERGENCIA --------
    @app.post("/api/v1/autonomy/emergency-stop")
    def emergency_stop(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            out = trigger_emergency_stop(conn, ctx["org_id"], ctx["user_id"])
            write_audit_log(conn, ctx["platform_role"], "autonomy.emergency_stop", "organizations", ctx["org_id"], ctx["user_id"])
            return out

    @app.post("/api/v1/autonomy/check-action")
    def check_critical_action(
        clone_id: str,
        action_category: str,
        requested_action: str,
        recipient_display: str,
        amount_involved: Optional[str] = None,
        ctx: Dict[str, Any] = Depends(get_current_context),
    ) -> Dict[str, Any]:
        with db.connection() as conn:
            return evaluate_action_autonomy(
                conn,
                ctx["org_id"],
                clone_id,
                action_category,
                requested_action,
                recipient_display,
                amount_involved,
            )

    @app.get("/api/v1/approvals")
    def list_pending_approvals(ctx: Dict[str, Any] = Depends(get_current_context)) -> List[Dict[str, Any]]:
        with db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE organization_id = ? ORDER BY created_at DESC",
                (ctx["org_id"],),
            ).fetchall()
            return [dict(r) for r in rows]

    @app.post("/api/v1/approvals/{approval_id}/decide")
    def decide_approval_endpoint(
        approval_id: str,
        req: ApprovalDecisionRequest,
        ctx: Dict[str, Any] = Depends(get_current_context),
    ) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                out = decide_approval_request(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    approval_id=approval_id,
                    decided_by_user_id=ctx["user_id"],
                    decision=req.decision,
                    quotes_dir=settings.quotes_output_dir,
                    modified_discount_pct=req.modified_discount_pct,
                    decision_notes=req.decision_notes,
                )
                write_audit_log(conn, ctx["platform_role"], f"approvals.{req.decision}", "approvals", ctx["org_id"], ctx["user_id"], approval_id)
                return out
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/automations", status_code=201)
    def create_automation(req: AutomationCreateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        aid = new_id()
        with db.connection() as conn:
            conn.execute(
                """
                INSERT INTO automations
                (id, organization_id, clone_id, name, trigger_type, conditions_json, actions_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    aid,
                    ctx["org_id"],
                    req.clone_id,
                    req.name,
                    req.trigger_type,
                    json.dumps(req.conditions, ensure_ascii=False),
                    json.dumps(req.actions, ensure_ascii=False),
                    utc_now_iso(),
                ),
            )
        return {"automation_id": aid, "name": req.name}

    @app.post("/api/v1/automations/{automation_id}/trigger")
    def trigger_automation(automation_id: str, event_payload: Dict[str, Any], dry_run: bool = False, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return run_automation_flow(conn, ctx["org_id"], automation_id, event_payload, dry_run=dry_run)

    # ------------------------ 8. CHOFÍ, AUTOCEO, VOZ Y MÉTRICAS --------------
    @app.post("/api/v1/integrations/chofi/trips", status_code=201)
    def create_chofi_trip(req: ChofiTripRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return chofi_quote_and_register_trip(
                conn=conn,
                organization_id=ctx["org_id"],
                passenger_name=req.passenger_name,
                origin_address=req.origin_address,
                destination_address=req.destination_address,
                exact_distance_meters=req.exact_distance_meters,
                rate_per_km_mxn=settings.chofi_rate_per_km_mxn,
                accept_immediately=req.accept_immediately,
            )

    @app.post("/api/v1/integrations/chofi/trips/{trip_id}/accept")
    def accept_chofi_trip_endpoint(trip_id: str, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return chofi_accept_trip(conn, ctx["org_id"], trip_id)

    @app.get("/api/v1/integrations/autoceo/snapshot")
    def get_autoceo_snapshot(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return autoceo_operational_snapshot(conn, ctx["org_id"])

    @app.post("/api/v1/voice/profiles", status_code=201)
    def create_voice_profile(req: VoiceCloneRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return register_cloned_voice_profile(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    user_id=ctx["user_id"],
                    voice_name=req.voice_name,
                    explicit_consent_granted=req.explicit_consent_granted,
                    identity_verified=req.identity_verified,
                    is_third_party_voice=req.is_third_party_voice,
                    third_party_verifiable_consent_hash=req.third_party_verifiable_consent_hash,
                    intended_use=req.intended_use,
                )
            except PermissionError as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.get("/api/v1/analytics/dashboard")
    def executive_dashboard(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            org_id = ctx["org_id"]
            msg_in = conn.execute("SELECT COUNT(*) AS c FROM messages WHERE organization_id = ? AND sender_type = 'customer'", (org_id,)).fetchone()["c"]
            msg_out = conn.execute("SELECT COUNT(*) AS c FROM messages WHERE organization_id = ? AND sender_type = 'clone'", (org_id,)).fetchone()["c"]
            convs = conn.execute("SELECT COUNT(*) AS c FROM conversations WHERE organization_id = ?", (org_id,)).fetchone()["c"]
            quotes_cnt = conn.execute("SELECT COUNT(*) AS c FROM quotes WHERE organization_id = ? AND status IN ('emitida', 'convertida_pedido')", (org_id,)).fetchone()["c"]
            pending_approvals = conn.execute("SELECT COUNT(*) AS c FROM approvals WHERE organization_id = ? AND status = 'pendiente'", (org_id,)).fetchone()["c"]
            orders_rows = conn.execute("SELECT total_amount FROM orders WHERE organization_id = ? AND payment_status = 'confirmado'", (org_id,)).fetchall()
            revenue = sum((Decimal(str(r["total_amount"])) for r in orders_rows), Decimal("0.00"))
            estimated_minutes_saved = int(msg_out) * 3 + int(quotes_cnt) * 12

            return {
                "verified_metrics": {
                    "conversations_total": int(convs),
                    "messages_received": int(msg_in),
                    "messages_answered_by_ai": int(msg_out),
                    "quotes_generated": int(quotes_cnt),
                    "pending_approvals": int(pending_approvals),
                    "confirmed_sales_count": len(orders_rows),
                    "confirmed_revenue_mxn": str(revenue.quantize(Decimal("0.01"))),
                },
                "clearly_labeled_estimates": {
                    "estimated_minutes_saved": estimated_minutes_saved,
                    "estimation_formula": "3 min por respuesta IA + 12 min por cotización PDF verificada",
                },
            }

    @app.get("/api/v1/billing/plans-economics")
    def plans_and_economics() -> List[Dict[str, Any]]:
        return [estimate_plan_unit_economics(code) for code in SUBSCRIPTION_PLANS_MXN]

    @app.get("/api/v1/admin/overview")
    def admin_overview(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        allowed_roles = {"SUPERADMIN", "ADMIN", "FINANZAS", "SOPORTE", "OPERADOR"}
        if ctx["platform_role"] not in allowed_roles:
            raise HTTPException(status_code=403, detail="Acceso restringido a roles administrativos autorizados.")
        with db.connection() as conn:
            users_cnt = conn.execute("SELECT COUNT(*) AS c FROM users WHERE deleted_at IS NULL").fetchone()["c"]
            orgs_cnt = conn.execute("SELECT COUNT(*) AS c FROM organizations WHERE deleted_at IS NULL").fetchone()["c"]
            subs = conn.execute("SELECT plan_code, COUNT(*) AS c FROM subscriptions GROUP BY plan_code").fetchall()
            write_audit_log(
                conn,
                ctx["platform_role"],
                "admin.read_aggregate_overview",
                "platform_metrics",
                actor_user_id=ctx["user_id"],
                metadata={"privacy_guard": "private_messages_voices_docs_excluded"},
            )
            return {
                "active_users": int(users_cnt),
                "active_organizations": int(orgs_cnt),
                "subscriptions_by_plan": [dict(s) for s in subs],
                "privacy_enforcement": "Acceso a conversaciones privadas, grabaciones, documentos y modelos de voz bloqueado por diseño.",
            }


    # ------------------------ 9. FASE 4: HANDOFF, AGENDA E INFORME DIARIO ----
    @app.post("/api/v1/clones/handoff")
    def clone_handoff_endpoint(req: CloneHandoffRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                out = handoff_task_between_clones(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    source_clone_id=req.source_clone_id,
                    target_clone_id=req.target_clone_id,
                    required_permission=req.required_permission,
                    task_title=req.task_title,
                    conversation_id=req.conversation_id,
                    handoff_context=req.handoff_context,
                )
                write_audit_log(conn, ctx["platform_role"], "clones.handoff", "tasks", ctx["org_id"], ctx["user_id"], out["task_id"])
                return out
            except PermissionError as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/appointments", status_code=201)
    def create_appointment_endpoint(req: AppointmentCreateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return schedule_appointment_checked(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    title=req.title,
                    starts_at_iso=req.starts_at_iso,
                    ends_at_iso=req.ends_at_iso,
                    contact_id=req.contact_id,
                    clone_id=req.clone_id,
                    location_or_link=req.location_or_link,
                )
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/v1/briefing/daily")
    def daily_briefing_endpoint(hide_confidential: bool = False, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        first_name = ctx["full_name"].split()[0] if ctx["full_name"] else "Titular"
        with db.connection() as conn:
            return generate_personalized_daily_briefing(conn, ctx["org_id"], first_name, hide_confidential)

    @app.post("/api/v1/automations/install-templates", status_code=201)
    def install_automation_templates_endpoint(clone_id: Optional[str] = None, ctx: Dict[str, Any] = Depends(get_current_context)) -> List[Dict[str, str]]:
        with db.connection() as conn:
            return install_official_automation_templates(conn, ctx["org_id"], clone_id)

    # ------------------------ 10. FASE 5: TIEMPO REAL WS, MODOS, EXPORTACIÓN --
    @app.post("/api/v1/clones/{clone_id}/mode-execute")
    def execute_clone_mode_endpoint(clone_id: str, req: ModeExecuteRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return execute_premium_mode_action(conn, ctx["org_id"], ctx["user_id"], clone_id, req.mode, req.payload)
            except PermissionError as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/ai/translate")
    def translate_endpoint(req: TranslateRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        try:
            return translate_business_text(req.text, req.target_language)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/v1/analytics/report")
    def full_analytics_report(period: str = "mes", ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return build_executive_analytics_report(conn, ctx["org_id"], period=period)

    @app.get("/api/v1/analytics/export")
    def export_analytics_endpoint(format: str = "pdf", period: str = "mes", ctx: Dict[str, Any] = Depends(get_current_context)) -> Response:
        with db.connection() as conn:
            rep = build_executive_analytics_report(conn, ctx["org_id"], period=period)
            try:
                raw_bytes, mime, filename = export_analytics_binary(rep, format)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            return Response(
                content=raw_bytes,
                media_type=mime,
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )

    @app.websocket("/ws/v1/realtime-voice/{clone_id}")
    async def realtime_voice_websocket(websocket: WebSocket, clone_id: str, token: str = Query(default="")) -> None:
        try:
            payload = decode_jwt_token(token, settings.jwt_secret)
        except Exception:
            await websocket.close(code=1008)
            return

        await websocket.accept()
        transcript_turns: List[str] = []
        muted = False
        await websocket.send_json({
            "event": "session_started",
            "sphere_state": "listening",
            "synthetic_voice_disclosure": "Aviso obligatorio: Está conversando en tiempo real con una voz sintética de CLONIA AI.",
        })
        try:
            while True:
                msg = await websocket.receive_json()
                cmd = msg.get("type")
                if cmd == "mute":
                    muted = bool(msg.get("muted", True))
                    await websocket.send_json({"event": "mute_updated", "muted": muted})
                elif cmd == "interrupt":
                    await websocket.send_json({"event": "playback_interrupted", "sphere_state": "listening"})
                elif cmd == "utterance":
                    if muted:
                        await websocket.send_json({"event": "ignored_while_muted"})
                        continue
                    spoken = str(msg.get("text", "")).strip()
                    transcript_turns.append(f"Usuario: {spoken}")
                    with db.connection() as conn:
                        ai_out = generate_clone_reply(conn, settings, payload["org_id"], clone_id, spoken)
                    reply_txt = ai_out.get("reply") or "Operación suspendida o en modo observador."
                    transcript_turns.append(f"Clon: {reply_txt}")
                    await websocket.send_json({
                        "event": "spoken_response",
                        "sphere_state": "completed" if ai_out.get("reply") else "suspended",
                        "transcript_in": spoken,
                        "spoken_reply": reply_txt,
                        "cited_document_ids": ai_out.get("cited_document_ids", []),
                    })
                elif cmd == "end_session":
                    await websocket.send_json({
                        "event": "session_summary",
                        "turns_count": len(transcript_turns),
                        "auto_summary": " | ".join(transcript_turns[-4:]) if transcript_turns else "Sesión sin intervenciones.",
                    })
                    await websocket.close(code=1000)
                    break
        except WebSocketDisconnect:
            return

    # ------------------------ 11. FASE 6: SUSCRIPCIONES, CRÉDITOS Y ADMIN -----
    @app.get("/api/v1/billing/quota")
    def get_current_quota(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            return check_subscription_quota_available(conn, ctx["org_id"])

    @app.post("/api/v1/billing/subscribe", status_code=201)
    def subscribe_plan_endpoint(req: SubscriptionChangeRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                out = activate_or_change_subscription(
                    conn=conn,
                    organization_id=ctx["org_id"],
                    plan_code=req.plan_code,
                    billing_provider=req.billing_provider,
                    purchase_token=req.purchase_token,
                    coupon_code=req.coupon_code,
                )
                write_audit_log(conn, ctx["platform_role"], f"billing.subscribe.{req.plan_code}", "subscriptions", ctx["org_id"], ctx["user_id"], out["subscription_id"])
                return out
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/billing/buy-credits", status_code=201)
    def buy_extra_credits_endpoint(req: BuyCreditsRequest, ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            try:
                return purchase_extra_ai_credits(conn, ctx["org_id"], req.extra_responses, req.price_mxn)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/billing/cancel")
    def cancel_subscription_endpoint(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        with db.connection() as conn:
            conn.execute("UPDATE subscriptions SET status = 'cancelled' WHERE organization_id = ? AND status IN ('active', 'trial')", (ctx["org_id"],))
            return {"cancelled": True, "organization_id": ctx["org_id"]}

    @app.get("/api/v1/admin/audit-logs")
    def admin_read_audit_logs(ctx: Dict[str, Any] = Depends(get_current_context)) -> List[Dict[str, Any]]:
        if ctx["platform_role"] not in {"SUPERADMIN", "ADMIN"}:
            raise HTTPException(status_code=403, detail="Solo SUPERADMIN o ADMIN pueden auditar registros de seguridad.")
        with db.connection() as conn:
            rows = conn.execute(
                "SELECT id, actor_role, action, target_resource, created_at FROM audit_logs ORDER BY created_at DESC LIMIT 50"
            ).fetchall()
            return [dict(r) for r in rows]

    @app.get("/api/v1/admin/private-conversations-blocked")
    def admin_blocked_private_content(ctx: Dict[str, Any] = Depends(get_current_context)) -> Dict[str, Any]:
        raise HTTPException(
            status_code=403,
            detail="PROHIBIDO POR DISEÑO (Sección 27): Ningún administrador tiene acceso a conversaciones privadas, documentos ni voces de usuarios.",
        )

    return app


app = create_app()
