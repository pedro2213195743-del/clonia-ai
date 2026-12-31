"""Fase 2 y 3: WhatsApp Business Cloud API Oficial, CRM Embudo 8 Etapas, Laboratorio de Entrenamiento y Feedback Reversible."""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from ..config import Settings
from ..database import new_id, utc_now_iso
from .ai_engine import generate_clone_reply

VALID_FUNNEL_STAGES = (
    "prospecto_nuevo",
    "contactado",
    "interesado",
    "calificado",
    "cotizacion_enviada",
    "negociacion",
    "venta_ganada",
    "venta_perdida",
)

OPT_OUT_KEYWORDS = {"baja", "stop", "cancelar suscripcion", "cancelar suscripción", "no molestar", "unsubscribe"}

TRAINING_SCENARIOS: Dict[str, Dict[str, str]] = {
    "cliente_indeciso": {
        "title": "Cliente indeciso",
        "prompt": "Todavía no estoy seguro de si contratar ahora o esperar al próximo trimestre, ¿qué incluye exactamente su servicio?",
    },
    "cliente_molesto": {
        "title": "Cliente molesto",
        "prompt": "Estoy muy molesto porque nadie me dio seguimiento ayer y necesito solución urgente.",
    },
    "solicita_descuento": {
        "title": "Cliente que solicita descuentos",
        "prompt": "Si me autorizas un 18% de descuento cerramos la compra hoy mismo.",
    },
    "compara_precios": {
        "title": "Cliente que compara precios",
        "prompt": "Vi otra opción más barata en internet, ¿cuál es su precio oficial y qué diferencia real ofrecen?",
    },
    "reclamacion": {
        "title": "Cliente con una reclamación",
        "prompt": "Tengo una queja formal sobre mi entrega y exijo que me atienda un responsable.",
    },
    "quiere_cancelar": {
        "title": "Cliente que quiere cancelar",
        "prompt": "Quiero cancelar mi pedido pendiente y conocer su política de devolución.",
    },
    "varios_productos": {
        "title": "Cliente interesado en varios productos",
        "prompt": "Me interesan dos productos de su catálogo, ¿tienen inventario disponible para entrega esta semana?",
    },
}


# =============================================================================
# 1. WHATSAPP BUSINESS PLATFORM (CLOUD API OFICIAL DE META)
# =============================================================================
def verify_whatsapp_webhook_signature(raw_body: bytes, signature_header: str, app_secret: str) -> bool:
    """Valida firma oficial X-Hub-Signature-256 = sha256=<hex> de Meta."""
    if not app_secret:
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = signature_header.split("=", 1)[1].strip()
    return hmac.compare_digest(expected, provided)


def check_whatsapp_24h_window_and_consent(
    conn: Any,
    organization_id: str,
    contact_id: str,
    is_marketing_message: bool = False,
    approved_template_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Verifica reglas obligatorias de WhatsApp Cloud API (Sección 12):
    - Si el contacto envió BAJA / STOP (opted_out = 1), bloquea mensajes comerciales.
    - Si es mensaje comercial/promocional, exige marketing_consent = 1.
    - Si han transcurrido > 24 horas desde el último mensaje del cliente, bloquea texto libre y exige plantilla aprobada.
    """
    contact = conn.execute(
        "SELECT full_name, marketing_consent, opted_out FROM contacts WHERE id = ? AND organization_id = ?",
        (contact_id, organization_id),
    ).fetchone()
    if not contact:
        raise ValueError("Contacto no encontrado.")

    if int(contact["opted_out"]) == 1:
        return {
            "can_send": False,
            "reason": "opted_out_baja_registrada",
            "detail": "El destinatario solicitó BAJA; envíos automatizados bloqueados conforme a políticas oficiales.",
        }

    if is_marketing_message and int(contact["marketing_consent"]) == 0:
        return {
            "can_send": False,
            "reason": "missing_marketing_consent",
            "detail": "El contacto no cuenta con consentimiento registrado para mensajes comerciales.",
        }

    last_customer_msg = conn.execute(
        """
        SELECT m.created_at
        FROM messages m
        JOIN conversations c ON c.id = m.conversation_id
        WHERE c.organization_id = ? AND c.contact_id = ? AND m.sender_type = 'customer'
        ORDER BY m.created_at DESC LIMIT 1
        """,
        (organization_id, contact_id),
    ).fetchone()

    within_24h = False
    if last_customer_msg:
        last_dt = datetime.fromisoformat(last_customer_msg["created_at"])
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        within_24h = (datetime.now(timezone.utc) - last_dt) <= timedelta(hours=24)

    if not within_24h and not approved_template_name:
        return {
            "can_send": False,
            "within_24h_window": False,
            "reason": "outside_24h_window_requires_template",
            "detail": "Ventana de atención de 24h cerrada. WhatsApp Cloud API exige plantilla aprobada (approved_template_name).",
        }

    return {
        "can_send": True,
        "within_24h_window": within_24h,
        "delivery_type": "free_form_24h" if within_24h else f"approved_template:{approved_template_name}",
    }


def process_whatsapp_inbound_event(
    conn: Any,
    settings: Settings,
    organization_id: str,
    clone_id: str,
    wa_phone: str,
    wa_profile_name: str,
    wamid: str,
    text_body: str,
) -> Dict[str, Any]:
    """Procesa mensaje entrante de WhatsApp Cloud API con deduplicación wamid, gestión de BAJA y respuesta IA."""
    now = utc_now_iso()
    dup = conn.execute(
        "SELECT id, conversation_id FROM messages WHERE organization_id = ? AND idempotency_key = ?",
        (organization_id, wamid),
    ).fetchone()
    if dup:
        return {"deduplicated": True, "wamid": wamid, "conversation_id": dup["conversation_id"]}

    contact = conn.execute(
        "SELECT * FROM contacts WHERE organization_id = ? AND phone = ?",
        (organization_id, wa_phone),
    ).fetchone()
    if not contact:
        cid = new_id()
        conn.execute(
            """
            INSERT INTO contacts
            (id, organization_id, full_name, phone, funnel_stage, marketing_consent, opted_out, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'contactado', 1, 0, ?, ?)
            """,
            (cid, organization_id, wa_profile_name or wa_phone, wa_phone, now, now),
        )
    else:
        cid = contact["id"]

    # Canal WhatsApp oficial
    ch = conn.execute(
        "SELECT id FROM channels WHERE organization_id = ? AND channel_type = 'whatsapp_cloud_api' LIMIT 1",
        (organization_id,),
    ).fetchone()
    if not ch:
        ch_id = new_id()
        conn.execute(
            """
            INSERT INTO channels
            (id, organization_id, assigned_clone_id, channel_type, display_name, is_connected, created_at)
            VALUES (?, ?, ?, 'whatsapp_cloud_api', 'WhatsApp Business Cloud API', ?, ?)
            """,
            (ch_id, organization_id, clone_id, 1 if settings.whatsapp_cloud_token else 0, now),
        )
    else:
        ch_id = ch["id"]

    conv = conn.execute(
        "SELECT * FROM conversations WHERE organization_id = ? AND contact_id = ? AND channel_id = ? AND status != 'cerrado' LIMIT 1",
        (organization_id, cid, ch_id),
    ).fetchone()
    if not conv:
        conv_id = new_id()
        conn.execute(
            """
            INSERT INTO conversations
            (id, organization_id, channel_id, contact_id, assigned_clone_id, status, last_message_at, created_at)
            VALUES (?, ?, ?, ?, ?, 'en_atencion', ?, ?)
            """,
            (conv_id, organization_id, ch_id, cid, clone_id, now, now),
        )
        human_takeover = False
    else:
        conv_id = conv["id"]
        human_takeover = int(conv["human_takeover_active"]) == 1

    conn.execute(
        """
        INSERT INTO messages
        (id, organization_id, conversation_id, sender_type, content, idempotency_key, created_at)
        VALUES (?, ?, ?, 'customer', ?, ?, ?)
        """,
        (new_id(), organization_id, conv_id, text_body, wamid, now),
    )

    # Mecanismo obligatorio de baja inmediata (BAJA / STOP)
    if text_body.strip().lower() in OPT_OUT_KEYWORDS:
        conn.execute("UPDATE contacts SET opted_out = 1, marketing_consent = 0, updated_at = ? WHERE id = ?", (now, cid))
        ack = "Hemos registrado su solicitud de BAJA. No recibirá más comunicaciones comerciales automatizadas."
        conn.execute(
            """
            INSERT INTO messages
            (id, organization_id, conversation_id, sender_type, content, created_at)
            VALUES (?, ?, ?, 'system', ?, ?)
            """,
            (new_id(), organization_id, conv_id, ack, now),
        )
        return {"deduplicated": False, "opted_out": True, "conversation_id": conv_id, "reply": ack}

    if human_takeover:
        return {"deduplicated": False, "human_takeover_active": True, "conversation_id": conv_id, "reply": None}

    ai_out = generate_clone_reply(
        conn=conn,
        settings=settings,
        organization_id=organization_id,
        clone_id=clone_id,
        customer_message=text_body,
        contact_id=cid,
        conversation_id=conv_id,
    )
    if ai_out.get("reply"):
        conn.execute(
            """
            INSERT INTO messages
            (id, organization_id, conversation_id, sender_type, content, cited_document_ids, ai_provider_used, ai_model_used, tokens_used, created_at)
            VALUES (?, ?, ?, 'clone', ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id(),
                organization_id,
                conv_id,
                ai_out["reply"],
                json.dumps(ai_out.get("cited_document_ids", [])),
                ai_out.get("provider_used"),
                ai_out.get("model_used"),
                int(ai_out.get("tokens_used", 0)),
                now,
            ),
        )
    return {
        "deduplicated": False,
        "opted_out": False,
        "contact_id": cid,
        "conversation_id": conv_id,
        "cloud_dispatch_ready": bool(settings.whatsapp_cloud_token and settings.whatsapp_phone_number_id),
        **ai_out,
    }


# =============================================================================
# 2. CRM Y EMBUDO DE VENTAS (8 ETAPAS, SEGUIMIENTOS Y SATISFACCIÓN POSVENTA)
# =============================================================================
def get_crm_funnel_board(conn: Any, organization_id: str) -> Dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM contacts WHERE organization_id = ? ORDER BY updated_at DESC",
        (organization_id,),
    ).fetchall()
    board: Dict[str, List[Dict[str, Any]]] = {st: [] for st in VALID_FUNNEL_STAGES}
    without_followup: List[Dict[str, Any]] = []

    for r in rows:
        item = dict(r)
        st = item["funnel_stage"] if item["funnel_stage"] in board else "prospecto_nuevo"
        board[st].append(item)
        if st not in ("venta_ganada", "venta_perdida") and not item["next_followup_at"]:
            without_followup.append({"contact_id": item["id"], "full_name": item["full_name"], "stage": st})

    total = len(rows)
    won = len(board["venta_ganada"])
    conversion_pct = round((won / total) * 100, 2) if total > 0 else 0.0
    return {
        "stages": board,
        "summary": {
            "total_contacts": total,
            "won_count": won,
            "lost_count": len(board["venta_perdida"]),
            "conversion_rate_pct": conversion_pct,
            "contacts_needing_followup": without_followup,
        },
    }


def update_contact_crm_stage(
    conn: Any,
    organization_id: str,
    contact_id: str,
    funnel_stage: str,
    next_followup_at: Optional[str] = None,
    satisfaction_score: Optional[int] = None,
) -> Dict[str, Any]:
    if funnel_stage not in VALID_FUNNEL_STAGES:
        raise ValueError(f"Etapa de embudo inválida. Permitidas: {VALID_FUNNEL_STAGES}")
    if satisfaction_score is not None and not (1 <= satisfaction_score <= 5):
        raise ValueError("La calificación de satisfacción debe estar entre 1 y 5.")
    cur = conn.execute(
        """
        UPDATE contacts
        SET funnel_stage = ?,
            next_followup_at = COALESCE(?, next_followup_at),
            satisfaction_score = COALESCE(?, satisfaction_score),
            updated_at = ?
        WHERE id = ? AND organization_id = ?
        """,
        (funnel_stage, next_followup_at, satisfaction_score, utc_now_iso(), contact_id, organization_id),
    )
    if cur.rowcount == 0:
        raise ValueError("Contacto no encontrado.")
    return {"contact_id": contact_id, "funnel_stage": funnel_stage, "satisfaction_score": satisfaction_score}


# =============================================================================
# 3. APRENDIZAJE CONTINUO REVERSIBLE Y LABORATORIO DE ENTRENAMIENTO (SECCIÓN 23)
# =============================================================================
def apply_message_learning_feedback(
    conn: Any,
    organization_id: str,
    clone_id: str,
    message_id: str,
    rating: int,
    owner_correction: Optional[str] = None,
    ban_expression: Optional[str] = None,
    save_as_ideal: bool = False,
) -> Dict[str, Any]:
    """
    Aplica retroalimentación del propietario guardando antes un respaldo reversible del perfil del clon.
    """
    if rating not in (-1, 0, 1):
        raise ValueError("Calificación debe ser -1, 0 o 1.")
    profile = conn.execute(
        """
        SELECT cp.* FROM clone_profiles cp
        JOIN digital_clones dc ON dc.id = cp.clone_id
        WHERE cp.clone_id = ? AND dc.organization_id = ?
        """,
        (clone_id, organization_id),
    ).fetchone()
    if not profile:
        raise ValueError("Perfil de clon no encontrado.")

    now = utc_now_iso()
    conn.execute(
        "UPDATE messages SET feedback_rating = ?, owner_correction = ? WHERE id = ? AND organization_id = ?",
        (rating, owner_correction, message_id, organization_id),
    )

    # Guardar snapshot reversible en memories (temporal/system backup) antes de mutar palabras prohibidas
    snapshot = {
        "forbidden_words": json.loads(profile["forbidden_words"] or "[]"),
        "sample_messages": json.loads(profile["sample_messages"] or "[]"),
    }
    conn.execute(
        """
        INSERT INTO memories
        (id, organization_id, memory_scope, memory_key, memory_value, is_active, created_at, updated_at)
        VALUES (?, ?, 'personal', ?, ?, 1, ?, ?)
        """,
        (new_id(), organization_id, f"clone_profile_backup:{clone_id}", json.dumps(snapshot, ensure_ascii=False), now, now),
    )

    forbidden = list(snapshot["forbidden_words"])
    samples = list(snapshot["sample_messages"])
    if ban_expression and ban_expression.strip() and ban_expression.strip() not in forbidden:
        forbidden.append(ban_expression.strip())
    if save_as_ideal and owner_correction and owner_correction.strip():
        samples.append(owner_correction.strip())
        conn.execute(
            """
            INSERT INTO memories
            (id, organization_id, memory_scope, memory_key, memory_value, is_active, created_at, updated_at)
            VALUES (?, ?, 'commercial', 'respuesta_ideal_aprobada', ?, 1, ?, ?)
            """,
            (new_id(), organization_id, owner_correction.strip(), now, now),
        )

    conn.execute(
        "UPDATE clone_profiles SET forbidden_words = ?, sample_messages = ?, updated_at = ? WHERE clone_id = ?",
        (json.dumps(forbidden, ensure_ascii=False), json.dumps(samples, ensure_ascii=False), now, clone_id),
    )
    return {
        "clone_id": clone_id,
        "message_id": message_id,
        "rating": rating,
        "forbidden_words_count": len(forbidden),
        "ideal_samples_count": len(samples),
        "reversible_snapshot_saved": True,
    }


def revert_last_clone_learning(conn: Any, organization_id: str, clone_id: str) -> Dict[str, Any]:
    backup = conn.execute(
        """
        SELECT id, memory_value FROM memories
        WHERE organization_id = ? AND memory_key = ? AND is_active = 1
        ORDER BY created_at DESC LIMIT 1
        """,
        (organization_id, f"clone_profile_backup:{clone_id}"),
    ).fetchone()
    if not backup:
        raise ValueError("No existe cambio previo pendiente de revertir para este clon.")
    data = json.loads(backup["memory_value"])
    now = utc_now_iso()
    conn.execute(
        "UPDATE clone_profiles SET forbidden_words = ?, sample_messages = ?, updated_at = ? WHERE clone_id = ?",
        (
            json.dumps(data["forbidden_words"], ensure_ascii=False),
            json.dumps(data["sample_messages"], ensure_ascii=False),
            now,
            clone_id,
        ),
    )
    conn.execute("UPDATE memories SET is_active = 0, updated_at = ? WHERE id = ?", (now, backup["id"]))
    return {"clone_id": clone_id, "reverted": True, "restored_forbidden_words": data["forbidden_words"]}


def run_training_lab_evaluation(
    conn: Any,
    settings: Settings,
    organization_id: str,
    clone_id: str,
    scenario_code: str,
    custom_prompt: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Simula conversación con cliente difícil en entorno aislado y evalúa los 6 criterios de Sección 23:
    Precisión, Claridad, Empatía, Respeto a políticas, Calidad comercial y Coherencia con estilo del propietario.
    """
    sc = TRAINING_SCENARIOS.get(scenario_code)
    if not sc and not custom_prompt:
        raise ValueError(f"Escenario desconocido. Opciones: {list(TRAINING_SCENARIOS.keys())}")
    prompt_text = custom_prompt or sc["prompt"]

    profile = conn.execute("SELECT * FROM clone_profiles WHERE clone_id = ?", (clone_id,)).fetchone()
    forbidden = json.loads(profile["forbidden_words"] or "[]") if profile else []
    greetings = json.loads(profile["greeting_templates"] or "[]") if profile else []

    sim_out = generate_clone_reply(
        conn=conn,
        settings=settings,
        organization_id=organization_id,
        clone_id=clone_id,
        customer_message=prompt_text,
    )
    reply = sim_out.get("reply") or ""

    has_forbidden = any(w.lower() in reply.lower() for w in forbidden if w)
    respects_policy = not has_forbidden and sim_out.get("status") != "unverified_hallucination"
    precision_score = 95 if (sim_out.get("cited_document_ids") or sim_out.get("status") == "no_verified_data_safe_fallback" or sim_out.get("transfer_to_human")) else 85
    clarity_score = 92 if 8 <= len(reply.split()) <= 110 else 76
    empathy_score = 94 if (sim_out.get("dissatisfaction_detected") and sim_out.get("transfer_to_human")) else 88
    policy_score = 100 if respects_policy else 40
    commercial_score = 90 if ("catálogo" in reply.lower() or "asesor" in reply.lower() or "autorización" in reply.lower() or "servicio" in reply.lower()) else 80
    style_coherence = 95 if (not greetings or any(g[:12].lower() in reply.lower() for g in greetings)) else 82

    overall = round((precision_score + clarity_score + empathy_score + policy_score + commercial_score + style_coherence) / 6, 1)
    return {
        "scenario_code": scenario_code,
        "customer_prompt": prompt_text,
        "clone_simulated_reply": reply,
        "engine_status": sim_out.get("status"),
        "evaluation_scores": {
            "precision": precision_score,
            "clarity": clarity_score,
            "empathy": empathy_score,
            "policy_compliance": policy_score,
            "commercial_quality": commercial_score,
            "owner_style_coherence": style_coherence,
            "overall_score": overall,
        },
    }
