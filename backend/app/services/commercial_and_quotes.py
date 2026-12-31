"""Módulo Comercial Fase 3: Límites, Aprobaciones con Modificación, Duplicación, Conversión a Pedido y PDF Decimal."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from ..database import new_id, utc_now_iso

TWOPLACES = Decimal("0.01")


def to_money(val: Decimal) -> Decimal:
    return val.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def next_quote_folio(conn: Any, organization_id: str) -> str:
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM quotes WHERE organization_id = ?",
        (organization_id,),
    ).fetchone()
    seq = int(row["cnt"]) + 1
    return f"COT-{seq:04d}"


def next_order_number(conn: Any, organization_id: str) -> str:
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM orders WHERE organization_id = ?",
        (organization_id,),
    ).fetchone()
    seq = int(row["cnt"]) + 1
    return f"ORD-{seq:04d}"


def create_quote_with_limits(
    conn: Any,
    organization_id: str,
    customer_name: str,
    items: List[Dict[str, Any]],
    quotes_dir: str,
    customer_email: Optional[str] = None,
    customer_phone: Optional[str] = None,
    contact_id: Optional[str] = None,
    clone_id: Optional[str] = None,
    valid_days: int = 15,
    requested_by_ai: bool = True,
) -> Dict[str, Any]:
    org = conn.execute("SELECT * FROM organizations WHERE id = ?", (organization_id,)).fetchone()
    if not org:
        raise ValueError("Organización no encontrada.")

    if int(org["emergency_stop_active"]) == 1 and requested_by_ai:
        raise PermissionError("DETENER CLONIA activo: las ejecuciones automáticas están suspendidas.")

    max_discount_org = Decimal(str(org["max_discount_pct"]))
    min_margin_org = Decimal(str(org["min_margin_pct"]))
    default_tax_org = Decimal(str(org["default_tax_pct"]))

    if not items:
        raise ValueError("La cotización debe incluir al menos un producto o servicio.")

    violations: List[str] = []
    computed_lines: List[Dict[str, Any]] = []
    gross_subtotal = Decimal("0.00")
    discount_total = Decimal("0.00")
    tax_total = Decimal("0.00")

    for raw_item in items:
        qty = Decimal(str(raw_item["quantity"]))
        if qty <= Decimal("0"):
            raise ValueError("La cantidad debe ser mayor a cero.")
        discount_pct = Decimal(str(raw_item.get("discount_pct", "0.00")))
        if discount_pct < Decimal("0") or discount_pct > Decimal("100"):
            raise ValueError("Porcentaje de descuento fuera de rango [0, 100].")

        product_id = raw_item.get("product_id")
        if product_id:
            prod = conn.execute(
                "SELECT * FROM products WHERE id = ? AND organization_id = ?",
                (product_id, organization_id),
            ).fetchone()
            if not prod:
                raise ValueError(f"Producto {product_id} no existe en el catálogo de esta empresa.")
            if requested_by_ai and int(prod["clone_authorized"]) == 0:
                violations.append(f"El producto '{prod['name']}' no está autorizado para cotización por IA.")
            unit_price = Decimal(str(prod["unit_price"]))
            min_allowed_price = Decimal(str(prod["min_allowed_price"]))
            unit_cost = Decimal(str(prod["unit_cost"]))
            tax_pct = Decimal(str(prod["tax_rate_pct"]))
            description = raw_item.get("description") or prod["name"]
        else:
            if requested_by_ai:
                raise ValueError("La IA jamás puede cotizar conceptos libres sin SKU verificado en catálogo.")
            unit_price = Decimal(str(raw_item["unit_price"]))
            min_allowed_price = unit_price
            unit_cost = Decimal("0.00")
            tax_pct = Decimal(str(raw_item.get("tax_pct", str(default_tax_org))))
            description = raw_item["description"]

        if discount_pct > max_discount_org:
            violations.append(
                f"Descuento solicitado ({discount_pct}%) en '{description}' supera el límite autorizado ({max_discount_org}%)."
            )

        effective_unit_price = unit_price * (Decimal("100") - discount_pct) / Decimal("100")
        if effective_unit_price < min_allowed_price:
            violations.append(
                f"Precio unitario neto (${to_money(effective_unit_price)}) en '{description}' es inferior al precio mínimo permitido (${to_money(min_allowed_price)})."
            )

        if effective_unit_price > Decimal("0") and unit_cost > Decimal("0"):
            margin_pct = ((effective_unit_price - unit_cost) / effective_unit_price) * Decimal("100")
            if margin_pct < min_margin_org:
                violations.append(
                    f"Margen resultante ({to_money(margin_pct)}%) en '{description}' es inferior al margen mínimo ({min_margin_org}%)."
                )

        line_gross = to_money(qty * unit_price)
        line_discount = to_money(line_gross * discount_pct / Decimal("100"))
        line_net = line_gross - line_discount
        line_tax = to_money(line_net * tax_pct / Decimal("100"))
        line_total = line_net + line_tax

        gross_subtotal += line_gross
        discount_total += line_discount
        tax_total += line_tax

        computed_lines.append(
            {
                "product_id": product_id,
                "description": description,
                "quantity": str(qty),
                "unit_price": str(to_money(unit_price)),
                "discount_pct": str(to_money(discount_pct)),
                "tax_pct": str(to_money(tax_pct)),
                "line_subtotal": str(line_net),
                "line_total": str(line_total),
            }
        )

    net_subtotal = gross_subtotal - discount_total
    grand_total = net_subtotal + tax_total
    folio = next_quote_folio(conn, organization_id)
    valid_until = (date.today() + timedelta(days=valid_days)).isoformat()
    now = utc_now_iso()
    quote_id = new_id()
    terms = f"{org['delivery_terms']} {org['return_policy']}".strip()
    qr_hash = hashlib.sha256(f"{organization_id}|{folio}|{grand_total}|{now}".encode("utf-8")).hexdigest()[:24]

    quote_status = "pendiente_aprobacion" if (violations and requested_by_ai) else "emitida"
    pdf_path: Optional[str] = None

    if quote_status == "emitida":
        os.makedirs(quotes_dir, exist_ok=True)
        pdf_path = os.path.abspath(os.path.join(quotes_dir, f"{folio}_{organization_id[:8]}.pdf"))
        _render_quote_pdf(
            pdf_path=pdf_path,
            org_name=org["commercial_name"] or org["name"],
            org_city=f"{org['city']}, {org['country']}",
            folio=folio,
            created_date=date.today().isoformat(),
            valid_until=valid_until,
            customer_name=customer_name,
            customer_email=customer_email or "",
            customer_phone=customer_phone or "",
            currency=org["currency"],
            lines=computed_lines,
            gross_subtotal=str(gross_subtotal),
            discount_total=str(discount_total),
            net_subtotal=str(net_subtotal),
            tax_total=str(tax_total),
            grand_total=str(grand_total),
            terms=terms,
            qr_hash=qr_hash,
        )

    conn.execute(
        """
        INSERT INTO quotes
        (id, organization_id, folio, contact_id, created_by_clone_id, customer_name, customer_email,
         customer_phone, currency, subtotal, discount_total, tax_total, grand_total, valid_until,
         commercial_terms, qr_verification_hash, pdf_storage_path, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            quote_id,
            organization_id,
            folio,
            contact_id,
            clone_id,
            customer_name,
            customer_email,
            customer_phone,
            org["currency"],
            str(net_subtotal),
            str(discount_total),
            str(tax_total),
            str(grand_total),
            valid_until,
            terms,
            qr_hash,
            pdf_path,
            quote_status,
            now,
        ),
    )

    for ln in computed_lines:
        conn.execute(
            """
            INSERT INTO quote_items
            (id, quote_id, product_id, description, quantity, unit_price, discount_pct, tax_pct, line_subtotal, line_total)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id(),
                quote_id,
                ln["product_id"],
                ln["description"],
                ln["quantity"],
                ln["unit_price"],
                ln["discount_pct"],
                ln["tax_pct"],
                ln["line_subtotal"],
                ln["line_total"],
            ),
        )

    if contact_id and quote_status == "emitida":
        conn.execute(
            "UPDATE contacts SET funnel_stage = 'cotizacion_enviada', updated_at = ? WHERE id = ? AND organization_id = ?",
            (now, contact_id, organization_id),
        )

    approval_id = None
    if quote_status == "pendiente_aprobacion":
        approval_id = new_id()
        conn.execute(
            """
            INSERT INTO approvals
            (id, organization_id, clone_id, action_category, requested_action, reason,
             recipient_display, consequences, amount_involved, currency, context_snapshot,
             status, expires_at, created_at)
            VALUES (?, ?, ?, 'commercial_limit_exceeded', ?, ?, ?, ?, ?, ?, ?, 'pendiente', ?, ?)
            """,
            (
                approval_id,
                organization_id,
                clone_id,
                f"Aprobar cotización {folio} fuera de límites automáticos",
                " | ".join(violations),
                customer_name,
                f"Se retiene envío de PDF por ${grand_total} {org['currency']} hasta autorización expresa del propietario.",
                str(grand_total),
                org["currency"],
                json.dumps({"quote_id": quote_id, "folio": folio, "violations": violations}, ensure_ascii=False),
                valid_until,
                now,
            ),
        )

    return {
        "quote_id": quote_id,
        "folio": folio,
        "status": quote_status,
        "currency": org["currency"],
        "gross_subtotal": str(gross_subtotal),
        "discount_total": str(discount_total),
        "subtotal": str(net_subtotal),
        "tax_total": str(tax_total),
        "grand_total": str(grand_total),
        "valid_until": valid_until,
        "qr_verification_hash": qr_hash,
        "pdf_storage_path": pdf_path,
        "policy_violations": violations,
        "approval_id": approval_id,
    }


def decide_approval_request(
    conn: Any,
    organization_id: str,
    approval_id: str,
    decided_by_user_id: str,
    decision: str,
    quotes_dir: str,
    modified_discount_pct: Optional[str] = None,
    decision_notes: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Ejecuta decisión del Centro de Autorizaciones (Sección 20):
    - autorizada_una_vez
    - autorizada_modificada (recalcula cotización con modified_discount_pct y emite PDF)
    - rechazada
    - atendida_humano
    """
    valid_decisions = {"autorizada_una_vez", "autorizada_modificada", "rechazada", "atendida_humano"}
    if decision not in valid_decisions:
        raise ValueError(f"Decisión inválida. Opciones: {valid_decisions}")

    appr = conn.execute(
        "SELECT * FROM approvals WHERE id = ? AND organization_id = ?",
        (approval_id, organization_id),
    ).fetchone()
    if not appr:
        raise ValueError("Solicitud de autorización no encontrada.")
    if appr["status"] != "pendiente":
        raise ValueError("Esta solicitud ya fue procesada.")

    now = utc_now_iso()
    conn.execute(
        "UPDATE approvals SET status = ?, decided_by = ?, decision_notes = ?, decided_at = ? WHERE id = ?",
        (decision, decided_by_user_id, decision_notes, now, approval_id),
    )

    ctx = json.loads(appr["context_snapshot"] or "{}")
    quote_id = ctx.get("quote_id")
    emitted_quote_pdf = None
    updated_grand_total = None

    if quote_id:
        if decision in ("rechazada", "atendida_humano"):
            conn.execute("UPDATE quotes SET status = 'rechazada' WHERE id = ? AND organization_id = ?", (quote_id, organization_id))
        elif decision in ("autorizada_una_vez", "autorizada_modificada"):
            org = conn.execute("SELECT * FROM organizations WHERE id = ?", (organization_id,)).fetchone()
            quote = conn.execute("SELECT * FROM quotes WHERE id = ? AND organization_id = ?", (quote_id, organization_id)).fetchone()
            items = conn.execute("SELECT * FROM quote_items WHERE quote_id = ?", (quote_id,)).fetchall()

            gross_sub = Decimal("0.00")
            disc_tot = Decimal("0.00")
            tax_tot = Decimal("0.00")
            rendered_lines: List[Dict[str, Any]] = []

            for it in items:
                qty = Decimal(str(it["quantity"]))
                up = Decimal(str(it["unit_price"]))
                dp = Decimal(modified_discount_pct) if (decision == "autorizada_modificada" and modified_discount_pct is not None) else Decimal(str(it["discount_pct"]))
                tp = Decimal(str(it["tax_pct"]))

                lg = to_money(qty * up)
                ld = to_money(lg * dp / Decimal("100"))
                ln = lg - ld
                lt = to_money(ln * tp / Decimal("100"))
                ltot = ln + lt

                gross_sub += lg
                disc_tot += ld
                tax_tot += lt

                conn.execute(
                    "UPDATE quote_items SET discount_pct = ?, line_subtotal = ?, line_total = ? WHERE id = ?",
                    (str(to_money(dp)), str(ln), str(ltot), it["id"]),
                )
                rendered_lines.append(
                    {
                        "description": it["description"],
                        "quantity": str(qty),
                        "unit_price": str(to_money(up)),
                        "discount_pct": str(to_money(dp)),
                        "line_subtotal": str(ln),
                    }
                )

            net_sub = gross_sub - disc_tot
            grand_tot = net_sub + tax_tot
            updated_grand_total = str(grand_tot)

            os.makedirs(quotes_dir, exist_ok=True)
            emitted_quote_pdf = os.path.abspath(os.path.join(quotes_dir, f"{quote['folio']}_{organization_id[:8]}.pdf"))
            _render_quote_pdf(
                pdf_path=emitted_quote_pdf,
                org_name=org["commercial_name"] or org["name"],
                org_city=f"{org['city']}, {org['country']}",
                folio=quote["folio"],
                created_date=date.today().isoformat(),
                valid_until=quote["valid_until"],
                customer_name=quote["customer_name"],
                customer_email=quote["customer_email"] or "",
                customer_phone=quote["customer_phone"] or "",
                currency=quote["currency"],
                lines=rendered_lines,
                gross_subtotal=str(gross_sub),
                discount_total=str(disc_tot),
                net_subtotal=str(net_sub),
                tax_total=str(tax_tot),
                grand_total=str(grand_tot),
                terms=quote["commercial_terms"] or "",
                qr_hash=quote["qr_verification_hash"] or "",
            )
            conn.execute(
                """
                UPDATE quotes
                SET subtotal = ?, discount_total = ?, tax_total = ?, grand_total = ?, pdf_storage_path = ?, status = 'emitida'
                WHERE id = ?
                """,
                (str(net_sub), str(disc_tot), str(tax_tot), str(grand_tot), emitted_quote_pdf, quote_id),
            )

    return {
        "approval_id": approval_id,
        "status": decision,
        "quote_id": quote_id,
        "updated_grand_total": updated_grand_total,
        "pdf_storage_path": emitted_quote_pdf,
    }


def duplicate_existing_quote(conn: Any, organization_id: str, quote_id: str, quotes_dir: str) -> Dict[str, Any]:
    orig = conn.execute("SELECT * FROM quotes WHERE id = ? AND organization_id = ?", (quote_id, organization_id)).fetchone()
    if not orig:
        raise ValueError("Cotización original no encontrada.")
    orig_items = conn.execute("SELECT * FROM quote_items WHERE quote_id = ?", (quote_id,)).fetchall()
    payload_items = [
        {
            "product_id": it["product_id"],
            "description": it["description"],
            "quantity": it["quantity"],
            "unit_price": it["unit_price"],
            "discount_pct": it["discount_pct"],
            "tax_pct": it["tax_pct"],
        }
        for it in orig_items
    ]
    return create_quote_with_limits(
        conn=conn,
        organization_id=organization_id,
        customer_name=orig["customer_name"],
        items=payload_items,
        quotes_dir=quotes_dir,
        customer_email=orig["customer_email"],
        customer_phone=orig["customer_phone"],
        contact_id=orig["contact_id"],
        clone_id=orig["created_by_clone_id"],
        requested_by_ai=False,
    )


def convert_quote_to_order(conn: Any, organization_id: str, quote_id: str) -> Dict[str, Any]:
    """
    Convierte una cotización emitida/aceptada en Pedido oficial (ORD-000X),
    verifica inventario real, descuenta existencias atómicamente, mueve el contacto CRM
    a 'venta_ganada' y dispara alerta automática si el stock restante cae bajo el umbral (< 5).
    """
    quote = conn.execute("SELECT * FROM quotes WHERE id = ? AND organization_id = ?", (quote_id, organization_id)).fetchone()
    if not quote:
        raise ValueError("Cotización no encontrada.")
    if quote["status"] not in ("emitida", "aceptada"):
        raise ValueError(f"Solo pueden convertirse cotizaciones emitidas o aceptadas (estado actual: {quote['status']}).")

    items = conn.execute("SELECT * FROM quote_items WHERE quote_id = ?", (quote_id,)).fetchall()
    low_stock_alerts: List[str] = []
    now = utc_now_iso()

    # 1. Verificar existencias suficientes antes de descontar
    for it in items:
        if it["product_id"]:
            qty_int = int(Decimal(str(it["quantity"])))
            inv = conn.execute(
                """
                SELECT i.quantity_available, i.low_stock_threshold, p.sku, p.name
                FROM inventory i
                JOIN products p ON p.id = i.product_id
                WHERE i.product_id = ? AND i.organization_id = ?
                """,
                (it["product_id"], organization_id),
            ).fetchone()
            if inv and int(inv["quantity_available"]) < qty_int:
                raise ValueError(
                    f"Inventario insuficiente para SKU {inv['sku']}: disponibles {inv['quantity_available']}, requeridas {qty_int}."
                )

    # 2. Descontar inventario y verificar umbral de alerta (< 5 unidades)
    owner_id = conn.execute("SELECT owner_user_id FROM organizations WHERE id = ?", (organization_id,)).fetchone()["owner_user_id"]
    for it in items:
        if it["product_id"]:
            qty_int = int(Decimal(str(it["quantity"])))
            conn.execute(
                "UPDATE inventory SET quantity_available = quantity_available - ?, updated_at = ? WHERE product_id = ? AND organization_id = ?",
                (qty_int, now, it["product_id"], organization_id),
            )
            inv_after = conn.execute(
                """
                SELECT i.quantity_available, i.low_stock_threshold, p.sku, p.name
                FROM inventory i JOIN products p ON p.id = i.product_id
                WHERE i.product_id = ?
                """,
                (it["product_id"],),
            ).fetchone()
            if inv_after and int(inv_after["quantity_available"]) < int(inv_after["low_stock_threshold"]):
                alert_msg = f"SKU {inv_after['sku']} ({inv_after['name']}) quedó en {inv_after['quantity_available']} uds."
                low_stock_alerts.append(alert_msg)
                conn.execute(
                    """
                    INSERT INTO notifications
                    (id, organization_id, user_id, category, priority, title, body, created_at)
                    VALUES (?, ?, ?, 'low_inventory', 'alta', 'Alerta de Inventario Crítico', ?, ?)
                    """,
                    (new_id(), organization_id, owner_id, alert_msg, now),
                )

    order_id = new_id()
    order_number = next_order_number(conn, organization_id)
    conn.execute(
        """
        INSERT INTO orders
        (id, organization_id, quote_id, contact_id, order_number, total_amount, currency, payment_status, fulfillment_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'confirmado', 'registrado', ?)
        """,
        (order_id, organization_id, quote_id, quote["contact_id"], order_number, quote["grand_total"], quote["currency"], now),
    )
    conn.execute("UPDATE quotes SET status = 'convertida_pedido' WHERE id = ?", (quote_id,))

    if quote["contact_id"]:
        conn.execute(
            "UPDATE contacts SET funnel_stage = 'venta_ganada', updated_at = ? WHERE id = ? AND organization_id = ?",
            (now, quote["contact_id"], organization_id),
        )

    return {
        "order_id": order_id,
        "order_number": order_number,
        "quote_id": quote_id,
        "total_amount": quote["grand_total"],
        "currency": quote["currency"],
        "low_stock_alerts_triggered": low_stock_alerts,
    }


def _render_quote_pdf(
    pdf_path: str,
    org_name: str,
    org_city: str,
    folio: str,
    created_date: str,
    valid_until: str,
    customer_name: str,
    customer_email: str,
    customer_phone: str,
    currency: str,
    lines: List[Dict[str, Any]],
    gross_subtotal: str,
    discount_total: str,
    net_subtotal: str,
    tax_total: str,
    grand_total: str,
    terms: str,
    qr_hash: str,
) -> None:
    c = canvas.Canvas(pdf_path, pagesize=letter)
    width, height = letter

    c.setFillColor(colors.HexColor("#0B1220"))
    c.rect(0, height - 38 * mm, width, 38 * mm, fill=1, stroke=0)

    c.setStrokeColor(colors.HexColor("#00D9FF"))
    c.setLineWidth(2.4)
    c.arc(16 * mm, height - 28 * mm, 32 * mm, height - 12 * mm, 45, 270)
    c.setStrokeColor(colors.HexColor("#7957FF"))
    c.setLineWidth(1.6)
    c.arc(19 * mm, height - 25 * mm, 29 * mm, height - 15 * mm, 45, 270)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(37 * mm, height - 19 * mm, org_name[:42])
    c.setFont("Helvetica", 9.5)
    c.setFillColor(colors.HexColor("#94A3B8"))
    c.drawString(37 * mm, height - 25 * mm, f"{org_city}  |  Generado mediante CLONIA AI Commercial Engine")

    c.setFillColor(colors.HexColor("#00D9FF"))
    c.setFont("Helvetica-Bold", 13)
    c.drawRightString(width - 18 * mm, height - 18 * mm, f"COTIZACIÓN {folio}")
    c.setFillColor(colors.white)
    c.setFont("Helvetica", 9)
    c.drawRightString(width - 18 * mm, height - 24 * mm, f"Emisión: {created_date}")
    c.drawRightString(width - 18 * mm, height - 29 * mm, f"Vigencia: {valid_until}")

    y = height - 50 * mm
    c.setFillColor(colors.HexColor("#0B1220"))
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(18 * mm, y, "DATOS DEL CLIENTE")
    y -= 6 * mm
    c.setFont("Helvetica", 10)
    c.drawString(18 * mm, y, f"Cliente: {customer_name}")
    if customer_email or customer_phone:
        y -= 5 * mm
        c.setFillColor(colors.HexColor("#475569"))
        c.drawString(18 * mm, y, f"Contacto: {customer_email}   {customer_phone}".strip())

    y -= 12 * mm
    c.setFillColor(colors.HexColor("#0B1220"))
    c.rect(18 * mm, y - 2 * mm, width - 36 * mm, 8 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(21 * mm, y + 0.5 * mm, "CONCEPTO / PRODUCTO")
    c.drawRightString(115 * mm, y + 0.5 * mm, "CANT.")
    c.drawRightString(142 * mm, y + 0.5 * mm, "P. UNIT.")
    c.drawRightString(163 * mm, y + 0.5 * mm, "DESC %")
    c.drawRightString(width - 21 * mm, y + 0.5 * mm, f"IMPORTE ({currency})")

    y -= 9 * mm
    c.setFont("Helvetica", 9)
    for idx, ln in enumerate(lines):
        if idx % 2 == 1:
            c.setFillColor(colors.HexColor("#F8FAFC"))
            c.rect(18 * mm, y - 2.5 * mm, width - 36 * mm, 7.5 * mm, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.drawString(21 * mm, y, str(ln["description"])[:48])
        c.drawRightString(115 * mm, y, ln["quantity"])
        c.drawRightString(142 * mm, y, f"${ln['unit_price']}")
        c.drawRightString(163 * mm, y, f"{ln['discount_pct']}%")
        c.drawRightString(width - 21 * mm, y, f"${ln['line_subtotal']}")
        y -= 8 * mm

    y -= 6 * mm
    c.setStrokeColor(colors.HexColor("#CBD5E1"))
    c.line(118 * mm, y + 8 * mm, width - 18 * mm, y + 8 * mm)
    totals_rows = [
        ("Subtotal Bruto:", f"${gross_subtotal} {currency}"),
        ("Descuento Aplicado:", f"-${discount_total} {currency}"),
        ("Subtotal Neto:", f"${net_subtotal} {currency}"),
        ("Impuestos (IVA):", f"${tax_total} {currency}"),
    ]
    for label, val in totals_rows:
        c.setFont("Helvetica", 9.5)
        c.setFillColor(colors.HexColor("#334155"))
        c.drawString(120 * mm, y, label)
        c.drawRightString(width - 20 * mm, y, val)
        y -= 6 * mm

    c.setFillColor(colors.HexColor("#2979FF"))
    c.rect(118 * mm, y - 3 * mm, width - 136 * mm, 9 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(121 * mm, y - 0.3 * mm, "TOTAL:")
    c.drawRightString(width - 20 * mm, y - 0.3 * mm, f"${grand_total} {currency}")

    y -= 18 * mm
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 9)
    c.drawString(18 * mm, y, "CONDICIONES COMERCIALES Y VERIFICACIÓN")
    y -= 5 * mm
    c.setFont("Helvetica", 8.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(18 * mm, y, terms[:115])
    y -= 5 * mm
    c.drawString(18 * mm, y, f"Código verificador criptográfico (QR Hash): {qr_hash}")

    c.showPage()
    c.save()
