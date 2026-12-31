"""Suite QA Acumulativa — Fases 2 y 3 (Aprendizaje Avanzado, WhatsApp Cloud API, CRM Kanban y Ciclo Cotización->Pedido)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
import shutil
import tempfile
import unittest

import docx
import pypdf
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class CloniaPhase2And3QualitySuite(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.mkdtemp(prefix="clonia_p23_")
        self.settings = Settings(
            environment="testing",
            database_path=os.path.join(self.temp_dir, "p23.db"),
            jwt_secret="QA_PHASE_2_3_EPHEMERAL_SECRET_64_BYTES_VERIFIED_FOR_CLONIA_SUITE",
            whatsapp_verify_token="meta_verify_token_clonia_2026",
            whatsapp_app_secret="meta_app_secret_hmac_2026",
            quotes_output_dir=os.path.join(self.temp_dir, "quotes"),
        )
        self.app = create_app(self.settings)
        self.client = TestClient(self.app)

        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": "comercial@clonia-p23.mx",
                "password": "ClaveComercial2026!",
                "full_name": "Director Comercial",
                "account_type": "empresa",
                "organization_name": "Soluciones Industriales Puebla S.A.",
            },
        ).json()
        self.headers = {"Authorization": f"Bearer {reg['access_token']}"}

        clone = self.client.post(
            "/api/v1/clones",
            headers=self.headers,
            json={
                "name": "CLONIA VENTAS OMNICANAL",
                "role_archetype": "vendedor_experto",
                "objective": "Atender WhatsApp Cloud API, consultar DOCX/XLSX y gestionar embudo CRM.",
                "autonomy_level": 4,
                "owner_display_name": "Director Comercial",
                "greeting_templates": ["Estimado cliente, le atiende Soluciones Industriales Puebla."],
            },
        ).json()
        self.clone_id = clone["clone_id"]

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_13_word_docx_ingestion_and_version_history_v1_to_v2(self) -> None:
        """Fase 2: Ingesta real de Word (.docx) + actualización a versión 2 conservando historial auditable."""
        doc_v1 = docx.Document()
        doc_v1.add_paragraph("Manual de Garantías Comerciales 2026")
        doc_v1.add_paragraph("Cobertura estándar: 12 meses en planta Puebla.")
        buf1 = io.BytesIO()
        doc_v1.save(buf1)

        up1 = self.client.post(
            "/api/v1/knowledge/documents",
            headers=self.headers,
            json={
                "folder": "Garantías",
                "title": "Poliza_Garantia_Oficial.docx",
                "file_format": "docx",
                "source_reference": "Jurídico",
                "content_base64": base64.b64encode(buf1.getvalue()).decode("ascii"),
            },
        )
        self.assertEqual(up1.status_code, 201, up1.text)
        doc_id = up1.json()["document_id"]
        self.assertEqual(up1.json()["version_number"], 1)

        # Subir versión 2 ampliando garantía a 24 meses
        doc_v2 = docx.Document()
        doc_v2.add_paragraph("Manual de Garantías Comerciales 2026 - Revisión 2")
        doc_v2.add_paragraph("Cobertura extendida actualizada: 24 meses en toda la República Mexicana.")
        buf2 = io.BytesIO()
        doc_v2.save(buf2)

        up2 = self.client.post(
            f"/api/v1/knowledge/documents/{doc_id}/versions",
            headers=self.headers,
            json={
                "file_format": "docx",
                "content_base64": base64.b64encode(buf2.getvalue()).decode("ascii"),
            },
        )
        self.assertEqual(up2.status_code, 201, up2.text)
        self.assertEqual(up2.json()["version_number"], 2)

        versions = self.client.get(f"/api/v1/knowledge/documents/{doc_id}/versions", headers=self.headers).json()
        self.assertEqual(len(versions), 2)

        # La búsqueda semántica debe reflejar la versión vigente (v2: 24 meses)
        hits = self.client.get("/api/v1/knowledge/search?q=cobertura+garantia+meses", headers=self.headers).json()
        self.assertGreaterEqual(len(hits), 1)
        self.assertIn("24 meses", hits[0]["content"])

    def test_14_memory_expiration_and_lifecycle_edit_deactivate(self) -> None:
        """Fase 2: Memorias expiradas no se exponen y las activas pueden editarse y desactivarse."""
        # Memoria con fecha expirada en el pasado
        self.client.post(
            "/api/v1/memories",
            headers=self.headers,
            json={
                "memory_scope": "commercial",
                "memory_key": "promo_vencida",
                "memory_value": "Promo Buen Fin expirada",
                "expires_at": "2020-01-01T00:00:00+00:00",
            },
        )
        m_active = self.client.post(
            "/api/v1/memories",
            headers=self.headers,
            json={
                "memory_scope": "commercial",
                "memory_key": "horario_bodega",
                "memory_value": "Lunes a Viernes 9 a 18h",
            },
        ).json()

        read1 = self.client.get("/api/v1/memories", headers=self.headers).json()
        keys = [m["memory_key"] for m in read1["commercial"]]
        self.assertNotIn("promo_vencida", keys)
        self.assertIn("horario_bodega", keys)

        # Editar y luego desactivar
        self.client.patch(
            f"/api/v1/memories/{m_active['id']}",
            headers=self.headers,
            json={"memory_value": "Lunes a Sábado 8 a 19h", "is_active": False},
        )
        read2 = self.client.get("/api/v1/memories", headers=self.headers).json()
        self.assertEqual(len(read2["commercial"]), 0)

    def test_15_reversible_learning_feedback_and_training_lab_6_metrics(self) -> None:
        """Fase 2: Feedback prohíbe expresión, guarda respuesta ideal, permite revertir y evalúa 6 métricas en Laboratorio."""
        chat = self.client.post(
            "/api/v1/chat/message",
            headers=self.headers,
            json={"clone_id": self.clone_id, "message": "Hola, buenas tardes."},
        ).json()
        msg_id = chat["clone_message_id"]

        fb = self.client.post(
            f"/api/v1/chat/messages/{msg_id}/feedback",
            headers=self.headers,
            json={
                "clone_id": self.clone_id,
                "rating": 1,
                "owner_correction": "Estimado cliente, es un placer atenderle desde Puebla.",
                "ban_expression": "chao",
                "save_as_ideal": True,
            },
        )
        self.assertEqual(fb.status_code, 200)
        self.assertTrue(fb.json()["reversible_snapshot_saved"])

        # Revertir aprendizaje al estado anterior
        rev = self.client.post(f"/api/v1/clones/{self.clone_id}/revert-learning", headers=self.headers)
        self.assertEqual(rev.status_code, 200)
        self.assertTrue(rev.json()["reverted"])

        # Evaluar en Laboratorio de Entrenamiento con cliente difícil
        lab = self.client.post(
            "/api/v1/training-lab/evaluate",
            headers=self.headers,
            json={"clone_id": self.clone_id, "scenario_code": "cliente_molesto"},
        )
        self.assertEqual(lab.status_code, 200)
        scores = lab.json()["evaluation_scores"]
        for metric in ("precision", "clarity", "empathy", "policy_compliance", "commercial_quality", "owner_style_coherence"):
            self.assertIn(metric, scores)
            self.assertGreaterEqual(scores[metric], 70)

    def test_16_whatsapp_cloud_api_webhook_hmac_signature_verify(self) -> None:
        """Fase 3: Verificación GET de Meta y firma criptográfica X-Hub-Signature-256."""
        ver = self.client.get(
            "/api/v1/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=meta_verify_token_clonia_2026&hub.challenge=987654321"
        )
        self.assertEqual(ver.status_code, 200)
        self.assertEqual(ver.text, "987654321")

        payload = b'{"object":"whatsapp_business_account","entry":[]}'
        valid_sig = "sha256=" + hmac.new(b"meta_app_secret_hmac_2026", payload, hashlib.sha256).hexdigest()
        sig_ok = self.client.post(
            "/api/v1/webhooks/whatsapp/signature-check",
            content=payload,
            headers={"X-Hub-Signature-256": valid_sig},
        )
        self.assertEqual(sig_ok.status_code, 200)

        sig_bad = self.client.post(
            "/api/v1/webhooks/whatsapp/signature-check",
            content=payload,
            headers={"X-Hub-Signature-256": "sha256=0000invalid"},
        )
        self.assertEqual(sig_bad.status_code, 401)

    def test_17_whatsapp_24h_window_template_rule_and_opt_out_baja(self) -> None:
        """Fase 3: Ventana 24h exige plantilla aprobada si no hay mensaje reciente, y BAJA bloquea envíos futuros."""
        # Contacto nuevo sin mensajes entrantes -> ventana de 24h cerrada
        c = self.client.post(
            "/api/v1/contacts",
            headers=self.headers,
            json={"full_name": "Prospecto Frío", "phone": "+522221112233", "marketing_consent": True},
        ).json()

        win_closed = self.client.post(
            "/api/v1/channels/whatsapp/check-window",
            headers=self.headers,
            json={"contact_id": c["contact_id"], "is_marketing_message": True},
        ).json()
        self.assertFalse(win_closed["can_send"])
        self.assertEqual(win_closed["reason"], "outside_24h_window_requires_template")

        # Con plantilla aprobada por Meta sí permite envío
        win_tpl = self.client.post(
            "/api/v1/channels/whatsapp/check-window",
            headers=self.headers,
            json={
                "contact_id": c["contact_id"],
                "is_marketing_message": True,
                "approved_template_name": "seguimiento_cotizacion_v1",
            },
        ).json()
        self.assertTrue(win_tpl["can_send"])

        # Cliente envía mensaje entrante por WhatsApp -> abre ventana 24h, luego envía "BAJA" -> bloquea todo
        in1 = self.client.post(
            "/api/v1/channels/whatsapp/inbound",
            headers=self.headers,
            json={
                "clone_id": self.clone_id,
                "wa_phone": "+522221112233",
                "wa_profile_name": "Prospecto Frío",
                "wamid": "wamid.HBgNNTIxMjIyMTExMjIzMxUCABIYFDNB",
                "text_body": "BAJA",
            },
        ).json()
        self.assertTrue(in1["opted_out"])

        win_opted_out = self.client.post(
            "/api/v1/channels/whatsapp/check-window",
            headers=self.headers,
            json={
                "contact_id": c["contact_id"],
                "approved_template_name": "seguimiento_cotizacion_v1",
            },
        ).json()
        self.assertFalse(win_opted_out["can_send"])
        self.assertEqual(win_opted_out["reason"], "opted_out_baja_registrada")

    def test_18_approval_with_modified_discount_generates_pdf(self) -> None:
        """Fase 3: Cotización retenida por 15% de descuento es autorizada con modificación al 10% y emite su PDF."""
        prod = self.client.post(
            "/api/v1/products",
            headers=self.headers,
            json={
                "sku": "IND-BOMBA-10",
                "name": "Bomba Centrífuga Industrial",
                "unit_price": "10000.00",
                "min_allowed_price": "8800.00",
                "unit_cost": "5000.00",
                "initial_stock": 6,
            },
        ).json()

        q_pending = self.client.post(
            "/api/v1/quotes",
            headers=self.headers,
            json={
                "customer_name": "Manufacturas del Valle",
                "clone_id": self.clone_id,
                "items": [{"product_id": prod["product_id"], "quantity": "1", "discount_pct": "15.00"}],
                "requested_by_ai": True,
            },
        ).json()
        self.assertEqual(q_pending["status"], "pendiente_aprobacion")

        # Propietario decide "autorizada_modificada" ajustando descuento a 10.00% -> Neto 9000 + IVA 1440 = 10440.00
        dec = self.client.post(
            f"/api/v1/approvals/{q_pending['approval_id']}/decide",
            headers=self.headers,
            json={
                "decision": "autorizada_modificada",
                "modified_discount_pct": "10.00",
                "decision_notes": "Ajustado al tope corporativo del 10%.",
            },
        )
        self.assertEqual(dec.status_code, 200, dec.text)
        body = dec.json()
        self.assertEqual(body["updated_grand_total"], "10440.00")
        self.assertTrue(os.path.exists(body["pdf_storage_path"]))
        pdf_txt = pypdf.PdfReader(body["pdf_storage_path"]).pages[0].extract_text()
        self.assertIn("10440.00", pdf_txt)

    def test_19_quote_duplication_and_conversion_to_order_deducts_stock_and_updates_crm(self) -> None:
        """Fase 3: Duplicar cotización y convertirla en Pedido descuenta stock, actualiza CRM a venta_ganada y alerta < 5 uds."""
        contact = self.client.post(
            "/api/v1/contacts",
            headers=self.headers,
            json={"full_name": "Constructora Angelópolis"},
        ).json()
        prod = self.client.post(
            "/api/v1/products",
            headers=self.headers,
            json={
                "sku": "GEN-500",
                "name": "Generador Eléctrico 5000W",
                "unit_price": "12000.00",
                "min_allowed_price": "10800.00",
                "initial_stock": 6,
                "low_stock_threshold": 5,
            },
        ).json()

        q1 = self.client.post(
            "/api/v1/quotes",
            headers=self.headers,
            json={
                "customer_name": "Constructora Angelópolis",
                "contact_id": contact["contact_id"],
                "clone_id": self.clone_id,
                "items": [{"product_id": prod["product_id"], "quantity": "2", "discount_pct": "5.00"}],
            },
        ).json()
        self.assertEqual(q1["status"], "emitida")

        # Duplicar cotización
        q_dup = self.client.post(f"/api/v1/quotes/{q1['quote_id']}/duplicate", headers=self.headers)
        self.assertEqual(q_dup.status_code, 201)
        self.assertNotEqual(q_dup.json()["folio"], q1["folio"])

        # Convertir q1 (2 unidades de 6 disponibles -> quedan 4 uds < umbral de 5 -> dispara alerta!)
        order = self.client.post(f"/api/v1/quotes/{q1['quote_id']}/convert-to-order", headers=self.headers)
        self.assertEqual(order.status_code, 201, order.text)
        od = order.json()
        self.assertEqual(od["order_number"], "ORD-0001")
        self.assertEqual(len(od["low_stock_alerts_triggered"]), 1)

        # Verificar embudo CRM: Constructora Angelópolis está en venta_ganada y el ingreso está en dashboard
        funnel = self.client.get("/api/v1/crm/funnel", headers=self.headers).json()
        self.assertEqual(funnel["summary"]["won_count"], 1)

        dash = self.client.get("/api/v1/analytics/dashboard", headers=self.headers).json()
        self.assertEqual(dash["verified_metrics"]["confirmed_sales_count"], 1)
        self.assertEqual(dash["verified_metrics"]["confirmed_revenue_mxn"], q1["grand_total"])

    def test_20_conflict_resolution_unblocks_knowledge_document(self) -> None:
        """Fase 2: Resolver conflicto documental reactiva el documento para consultas verificadas."""
        b1 = base64.b64encode("Servicio Mantenimiento Anual: $3200.00".encode()).decode()
        b2 = base64.b64encode("Servicio Mantenimiento Anual: $2900.00".encode()).decode()
        self.client.post(
            "/api/v1/knowledge/documents",
            headers=self.headers,
            json={"folder": "Servicios", "title": "Tarifa_A.txt", "file_format": "txt", "source_reference": "A", "content_base64": b1},
        )
        d2 = self.client.post(
            "/api/v1/knowledge/documents",
            headers=self.headers,
            json={"folder": "Servicios", "title": "Tarifa_B.txt", "file_format": "txt", "source_reference": "B", "content_base64": b2},
        ).json()
        self.assertEqual(d2["processing_status"], "conflict_detected")

        res = self.client.post(
            f"/api/v1/knowledge/documents/{d2['document_id']}/resolve-conflict?keep_active=true",
            headers=self.headers,
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["processing_status"], "indexed")
