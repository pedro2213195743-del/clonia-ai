"""Niveles de Autonomía, Botón Rojo DETENER CLONIA, Automatizaciones, CHOFÍ, AUTOCEO, Voz y Suscripciones."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from ..database import new_id, utc_now_iso

# Las 10 categorías que SIEMPRE exigen confirmación humana específica incluso en Nivel 5
ALWAYS_HUMAN_APPROVAL_CATEGORIES = {
    "money_transfer": "Transferencias de dinero",
    "banking_operation": "Operaciones bancarias",
    "sensitive_purchase": "Compras y pagos sensibles",
    "contract_signing": "Firma de contratos",
    "bulk_deletion": "Eliminación masiva de información",
    "critical_security_change": "Cambios críticos de seguridad",
    "confidential_disclosure": "Divulgación de información confidencial",
    "out_of_bounds_commercial": "Compromisos comerciales fuera de límites establecidos",
    "permission_change": "Cambios de permisos",
    "irreversible_action": "Acciones irreversibles",
}

SUBSCRIPTION_PLANS_MXN: Dict[str, Dict[str, Any]] = {
    "FREE": {
        "name": "Plan Free",
        "price_mxn": Decimal("0.00"),
        "max_clones": 1,
        "monthly_ai_responses_limit": 50,
        "voice_minutes_limit": 0,
        "custom_voice_allowed": False,
        "automations_allowed": False,
    },
    "PERSONAL": {
        "name": "Plan Personal",
        "price_mxn": Decimal("149.00"),
        "max_clones": 1,
        "monthly_ai_responses_limit": 500,
        "voice_minutes_limit": 30,
        "custom_voice_allowed": False,
        "automations_allowed": False,
    },
    "PRO": {
        "name": "Plan Pro",
        "price_mxn": Decimal("299.00"),
        "max_clones": 3,
        "monthly_ai_responses_limit": 1500,
        "voice_minutes_limit": 90,
        "custom_voice_allowed": False,
        "automations_allowed": True,
    },
    "BUSINESS": {
        "name": "Plan Business",
        "price_mxn": Decimal("599.00"),
        "max_clones": 10,
        "monthly_ai_responses_limit": 4000,
        "voice_minutes_limit": 240,
        "custom_voice_allowed": True,
        "automations_allowed": True,
    },
    "ENTERPRISE": {
        "name": "Plan Enterprise",
        "price_mxn": Decimal("1499.00"),
        "max_clones": 50,
        "monthly_ai_responses_limit": 15000,
        "voice_minutes_limit": 900,
        "custom_voice_allowed": True,
        "automations_allowed": True,
    },
}


def trigger_emergency_stop(conn: Any, organization_id: str, actor_user_id: str) -> Dict[str, Any]:
    """
    Botón rojo de emergencia 'DETENER CLONIA':
    Suspende inmediatamente todas las automatizaciones, pone los clones en estado suspendido
    y cancela todas las ejecuciones y autorizaciones automáticas pendientes.
    """
    now = utc_now_iso()
    conn.execute(
        "UPDATE organizations SET emergency_stop_active = 1, emergency_stopped_at = ?, updated_at = ? WHERE id = ?",
        (now, now, organization_id),
    )
    clones_cur = conn.execute(
        "UPDATE digital_clones SET is_active = 0, status_sphere = 'suspended', updated_at = ? WHERE organization_id = ?",
        (now, organization_id),
    )
    autos_cur = conn.execute(
        "UPDATE automations SET is_paused = 1 WHERE organization_id = ?",
        (organization_id,),
    )
    runs_cur = conn.execute(
        """
        UPDATE automation_runs
        SET status = 'bloqueada_emergencia', finished_at = ?
        WHERE organization_id = ? AND status IN ('en_cola', 'ejecutando')
        """,
        (now, organization_id),
    )
    return {
        "emergency_stop_active": True,
        "stopped_at": now,
        "clones_suspended": clones_cur.rowcount,
        "automations_paused": autos_cur.rowcount,
        "pending_runs_cancelled": runs_cur.rowcount,
        "triggered_by": actor_user_id,
    }


def evaluate_action_autonomy(
    conn: Any,
    organization_id: str,
    clone_id: str,
    action_category: str,
    requested_action: str,
    recipient_display: str,
    amount_involved: Optional[str] = None,
) -> Dict[str, Any]:
    org = conn.execute("SELECT emergency_stop_active, currency FROM organizations WHERE id = ?", (organization_id,)).fetchone()
    clone = conn.execute("SELECT autonomy_level, is_active FROM digital_clones WHERE id = ? AND organization_id = ?", (clone_id, organization_id)).fetchone()
    if not org or not clone:
        raise ValueError("Clon u organización inválidos.")

    if int(org["emergency_stop_active"]) == 1 or int(clone["is_active"]) == 0:
        return {"allowed": False, "reason": "DETENER CLONIA activo.", "requires_approval": False}

    level = int(clone["autonomy_level"])
    must_approve = (action_category in ALWAYS_HUMAN_APPROVAL_CATEGORIES) or (level <= 2)

    if must_approve:
        approval_id = new_id()
        now = utc_now_iso()
        exp = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
        reason_label = ALWAYS_HUMAN_APPROVAL_CATEGORIES.get(
            action_category,
            f"Nivel de autonomía {level} requiere confirmación humana.",
        )
        conn.execute(
            """
            INSERT INTO approvals
            (id, organization_id, clone_id, action_category, requested_action, reason,
             recipient_display, consequences, amount_involved, currency, status, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendiente', ?, ?)
            """,
            (
                approval_id,
                organization_id,
                clone_id,
                action_category,
                requested_action,
                f"Política de seguridad crítica: {reason_label}",
                recipient_display,
                "La acción no se ejecutará hasta recibir autorización humana explícita.",
                amount_involved,
                org["currency"],
                exp,
                now,
            ),
        )
        conn.execute(
            "UPDATE digital_clones SET status_sphere = 'auth_required', updated_at = ? WHERE id = ?",
            (now, clone_id),
        )
        return {
            "allowed": False,
            "requires_approval": True,
            "approval_id": approval_id,
            "reason": reason_label,
        }

    return {"allowed": True, "requires_approval": False, "autonomy_level": level}


def run_automation_flow(
    conn: Any,
    organization_id: str,
    automation_id: str,
    event_payload: Dict[str, Any],
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Ejecuta flujo CUANDO + CONDICIÓN + ACCIÓN con prevención de bucles y duplicados."""
    org = conn.execute("SELECT emergency_stop_active FROM organizations WHERE id = ?", (organization_id,)).fetchone()
    auto = conn.execute("SELECT * FROM automations WHERE id = ? AND organization_id = ?", (automation_id, organization_id)).fetchone()
    if not org or not auto:
        raise ValueError("Automatización no encontrada.")

    if not dry_run and (int(org["emergency_stop_active"]) == 1 or int(auto["is_paused"]) == 1):
        return {"executed": False, "status": "bloqueada_emergencia_o_pausada"}

    event_hash = hashlib.sha256(
        json.dumps({"automation_id": automation_id, "event": event_payload}, sort_keys=True).encode("utf-8")
    ).hexdigest()

    if not dry_run:
        dup = conn.execute(
            """
            SELECT id FROM automation_runs
            WHERE organization_id = ? AND automation_id = ? AND trigger_event_hash = ?
              AND status = 'completada'
            """,
            (organization_id, automation_id, event_hash),
        ).fetchone()
        if dup:
            return {"executed": False, "status": "duplicado_prevenido", "existing_run_id": dup["id"]}

        one_hour_ago = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        recent_cnt = conn.execute(
            "SELECT COUNT(*) AS cnt FROM automation_runs WHERE automation_id = ? AND started_at >= ?",
            (automation_id, one_hour_ago),
        ).fetchone()["cnt"]
        if int(recent_cnt) >= int(auto["max_executions_per_hour"]):
            return {"executed": False, "status": "bucle_prevenido_limite_horario"}

    conditions = json.loads(auto["conditions_json"] or "[]")
    for cond in conditions:
        field = cond.get("field", "")
        op = cond.get("operator", "equals")
        target = cond.get("value")
        actual = event_payload.get(field)
        if op == "equals" and actual != target:
            return {"executed": False, "status": "condicion_no_cumplida", "failed_condition": cond}
        if op == "lt" and (actual is None or Decimal(str(actual)) >= Decimal(str(target))):
            return {"executed": False, "status": "condicion_no_cumplida", "failed_condition": cond}
        if op == "contains" and (not actual or str(target).lower() not in str(actual).lower()):
            return {"executed": False, "status": "condicion_no_cumplida", "failed_condition": cond}

    actions = json.loads(auto["actions_json"] or "[]")
    executed_actions: List[str] = []
    now = utc_now_iso()

    for act in actions:
        act_type = act.get("type")
        if act_type == "create_alert" and not dry_run:
            owner_id = conn.execute("SELECT owner_user_id FROM organizations WHERE id = ?", (organization_id,)).fetchone()["owner_user_id"]
            conn.execute(
                """
                INSERT INTO notifications
                (id, organization_id, user_id, category, priority, title, body, created_at)
                VALUES (?, ?, ?, 'automation_alert', 'alta', ?, ?, ?)
                """,
                (new_id(), organization_id, owner_id, act.get("title", "Alerta automática"), act.get("body", ""), now),
            )
        executed_actions.append(act_type or "noop")

    run_id = new_id()
    if not dry_run:
        conn.execute(
            """
            INSERT INTO automation_runs
            (id, organization_id, automation_id, trigger_event_hash, status, execution_log, started_at, finished_at)
            VALUES (?, ?, ?, ?, 'completada', ?, ?, ?)
            """,
            (
                run_id,
                organization_id,
                automation_id,
                event_hash,
                json.dumps({"actions": executed_actions}, ensure_ascii=False),
                now,
                now,
            ),
        )
    return {"executed": True, "dry_run": dry_run, "run_id": run_id, "actions_executed": executed_actions}


# =============================================================================
# ADAPTADOR ESPECIAL 1: CHOFÍ (Movilidad — $15 MXN/km sobre metros exactos)
# =============================================================================
def chofi_quote_and_register_trip(
    conn: Any,
    organization_id: str,
    passenger_name: str,
    origin_address: str,
    destination_address: str,
    exact_distance_meters: int,
    rate_per_km_mxn: Decimal = Decimal("15.00"),
    accept_immediately: bool = False,
) -> Dict[str, Any]:
    """
    Calcula tarifa con la distancia real en metros SIN redondear la distancia antes del cálculo:
    Tarifa = (exact_distance_meters / 1000) * rate_per_km_mxn.
    Si el pasajero acepta, congela el precio (price_frozen = 1).
    """
    if exact_distance_meters <= 0:
        raise ValueError("La distancia en metros debe ser mayor a cero.")
    meters_dec = Decimal(exact_distance_meters)
    exact_km = meters_dec / Decimal("1000")  # Sin redondeo intermedio
    raw_fare = exact_km * rate_per_km_mxn
    final_fare = raw_fare.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    trip_id = new_id()
    now = utc_now_iso()
    frozen = 1 if accept_immediately else 0
    status = "confirmado_precio_congelado" if accept_immediately else "cotizado"

    conn.execute(
        """
        INSERT INTO chofi_trips
        (id, organization_id, passenger_name, origin_address, destination_address,
         exact_distance_meters, rate_per_km_mxn, calculated_fare_mxn, price_frozen, frozen_at, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            trip_id,
            organization_id,
            passenger_name,
            origin_address,
            destination_address,
            exact_distance_meters,
            str(rate_per_km_mxn),
            str(final_fare),
            frozen,
            now if accept_immediately else None,
            status,
            now,
        ),
    )
    return {
        "trip_id": trip_id,
        "passenger_name": passenger_name,
        "origin_address": origin_address,
        "destination_address": destination_address,
        "exact_distance_meters": exact_distance_meters,
        "exact_distance_km_unrounded": str(exact_km),
        "rate_per_km_mxn": str(rate_per_km_mxn),
        "fare_mxn": str(final_fare),
        "price_frozen": bool(frozen),
        "status": status,
    }


def chofi_accept_trip(conn: Any, organization_id: str, trip_id: str, route_recalculation_meters: Optional[int] = None) -> Dict[str, Any]:
    """Congela el precio al aceptar el viaje; rechaza cualquier intento posterior de alterar el precio congelado."""
    trip = conn.execute(
        "SELECT * FROM chofi_trips WHERE id = ? AND organization_id = ?",
        (trip_id, organization_id),
    ).fetchone()
    if not trip:
        raise ValueError("Viaje CHOFÍ no encontrado.")
    if int(trip["price_frozen"]) == 1:
        return {
            "trip_id": trip_id,
            "fare_mxn": trip["calculated_fare_mxn"],
            "price_frozen": True,
            "note": "El precio ya estaba congelado; no sufre variaciones aunque cambie el tráfico o ruta.",
        }
    now = utc_now_iso()
    conn.execute(
        "UPDATE chofi_trips SET price_frozen = 1, frozen_at = ?, status = 'confirmado_precio_congelado' WHERE id = ?",
        (now, trip_id),
    )
    return {
        "trip_id": trip_id,
        "fare_mxn": trip["calculated_fare_mxn"],
        "price_frozen": True,
        "frozen_at": now,
    }


# =============================================================================
# ADAPTADOR ESPECIAL 2: AUTOCEO (Gestión Empresarial, Inventarios y Alertas < 5)
# =============================================================================
def autoceo_operational_snapshot(conn: Any, organization_id: str) -> Dict[str, Any]:
    low_stock_rows = conn.execute(
        """
        SELECT p.sku, p.name, i.quantity_available, i.low_stock_threshold
        FROM inventory i
        JOIN products p ON p.id = i.product_id
        WHERE i.organization_id = ? AND i.quantity_available < i.low_stock_threshold
        ORDER BY i.quantity_available ASC
        """,
        (organization_id,),
    ).fetchall()

    sales_rows = conn.execute(
        "SELECT total_amount FROM orders WHERE organization_id = ? AND payment_status != 'reembolsado'",
        (organization_id,),
    ).fetchall()
    total_sales = sum((Decimal(str(r["total_amount"])) for r in sales_rows), Decimal("0.00"))

    prospects_cnt = conn.execute(
        "SELECT COUNT(*) AS cnt FROM contacts WHERE organization_id = ?",
        (organization_id,),
    ).fetchone()["cnt"]

    action_plan: List[str] = []
    for item in low_stock_rows:
        action_plan.append(
            f"Reabastecer SKU {item['sku']} ({item['name']}): quedan {item['quantity_available']} uds (umbral mínimo: {item['low_stock_threshold']})."
        )
    if not action_plan:
        action_plan.append("Inventario saludable sobre umbral mínimo. Priorizar seguimiento de cotizaciones abiertas.")

    return {
        "connector": "AUTOCEO_ADAPTER_V1",
        "verified_sales_total_mxn": str(total_sales.quantize(Decimal("0.01"))),
        "orders_count": len(sales_rows),
        "registered_prospects": int(prospects_cnt),
        "low_inventory_alerts": [dict(r) for r in low_stock_rows],
        "recommended_action_plan": action_plan,
    }


# =============================================================================
# VOZ PERSONALIZADA CON CONSENTIMIENTO VERIFICABLE Y ANTI-SUPLANTACIÓN
# =============================================================================
def register_cloned_voice_profile(
    conn: Any,
    organization_id: str,
    user_id: str,
    voice_name: str,
    explicit_consent_granted: bool,
    identity_verified: bool,
    is_third_party_voice: bool = False,
    third_party_verifiable_consent_hash: Optional[str] = None,
    intended_use: str = "customer_service",
) -> Dict[str, Any]:
    forbidden_uses = {"bank_authorization", "biometric_bypass", "identity_verification_bypass"}
    if intended_use in forbidden_uses:
        raise PermissionError("Prohibido utilizar voces clonadas para verificaciones bancarias o mecanismos biométricos.")
    if not explicit_consent_granted or not identity_verified:
        raise PermissionError("La clonación de voz requiere consentimiento expreso e identidad verificada.")
    if is_third_party_voice and not third_party_verifiable_consent_hash:
        raise PermissionError("Prohibido clonar voces de terceros sin evidencia verificable de consentimiento.")

    now = utc_now_iso()
    consent_id = new_id()
    evidence = third_party_verifiable_consent_hash or hashlib.sha256(f"{user_id}|{voice_name}|{now}".encode()).hexdigest()
    conn.execute(
        """
        INSERT INTO consent_records
        (id, organization_id, user_id, consent_type, policy_version, granted, verification_evidence_hash, recorded_at)
        VALUES (?, ?, ?, 'voice_cloning_biometric', 'v1.0-MX', 1, ?, ?)
        """,
        (consent_id, organization_id, user_id, evidence, now),
    )

    voice_id = new_id()
    conn.execute(
        """
        INSERT INTO voice_profiles
        (id, organization_id, owner_user_id, name, provider, is_cloned, consent_record_id,
         identity_verified, synthetic_disclosure_enabled, status, created_at)
        VALUES (?, ?, ?, ?, 'elevenlabs_or_azure_neural_adapter', 1, ?, 1, 1, 'active', ?)
        """,
        (voice_id, organization_id, user_id, voice_name, consent_id, now),
    )
    return {
        "voice_profile_id": voice_id,
        "consent_record_id": consent_id,
        "synthetic_disclosure_mandatory": True,
        "disclosure_banner": "Aviso: Está interactuando con una voz sintética autorizada de CLONIA AI.",
    }


# =============================================================================
# CALCULADORA REAL DE COSTOS OPERATIVOS POR PLAN (MXN)
# =============================================================================
def estimate_plan_unit_economics(
    plan_code: str,
    usd_to_mxn: Decimal = Decimal("20.20"),
    avg_tokens_per_reply: int = 850,
    google_play_fee_pct: Decimal = Decimal("15.00"),
) -> Dict[str, Any]:
    plan = SUBSCRIPTION_PLANS_MXN[plan_code]
    price_mxn: Decimal = plan["price_mxn"]
    replies = Decimal(plan["monthly_ai_responses_limit"])
    voice_mins = Decimal(plan["voice_minutes_limit"])

    # Costo medio ponderado LLM (Gemini 2.5 Flash / GPT-4o-mini ~$0.35 USD por 1M tokens combinados)
    llm_cost_usd = (replies * Decimal(avg_tokens_per_reply) / Decimal("1000000")) * Decimal("0.35")
    # Costo síntesis/reconocimiento de voz (~$0.018 USD / min en planes con voz)
    voice_cost_usd = voice_mins * Decimal("0.018")
    # Infraestructura base prorrateada (DB + Redis + S3) por cuenta activa
    infra_usd = Decimal("0.12") if plan_code == "FREE" else Decimal("0.65")

    operating_cost_mxn = ((llm_cost_usd + voice_cost_usd + infra_usd) * usd_to_mxn).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    store_commission_mxn = (price_mxn * google_play_fee_pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    net_contribution_mxn = price_mxn - store_commission_mxn - operating_cost_mxn

    return {
        "plan_code": plan_code,
        "price_mxn": str(price_mxn),
        "google_play_fee_15pct_mxn": str(store_commission_mxn),
        "estimated_max_operating_cost_mxn": str(operating_cost_mxn),
        "net_margin_at_100pct_quota_mxn": str(net_contribution_mxn),
        "commercially_viable": net_contribution_mxn >= Decimal("0.00") or plan_code == "FREE",
    }
