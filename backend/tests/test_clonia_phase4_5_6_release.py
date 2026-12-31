"""Suite QA Final Release Candidate v1.0.0 — Fases 4, 5 y 6 (30 pruebas acumulativas + Benchmark real de latencia)."""
from __future__ import annotations

import io
import os
import shutil
import tempfile
import time
import unittest

import openpyxl
import pypdf
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class CloniaPhase456ReleaseSuite(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.mkdtemp(prefix="clonia_rc1_")
        self.settings = Settings(
            environment="testing",
            database_path=os.path.join(self.temp_dir, "rc1.db"),
            jwt_secret="QA_RELEASE_CANDIDATE_1_0_0_EPHEMERAL_SECRET_64_BYTES_VERIFIED",
            quotes_output_dir=os.path.join(self.temp_dir, "quotes"),
        )
        self.app = create_app(self.settings)
        self.client = TestClient(self.app)

        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": "ceo@clonia-rc1.mx",
                "password": "ClaveRelease2026!",
                "full_name": "Pedro Ejecutivo",
                "account_type": "empresa",
                "organization_name": "Corporativo Tecnológico Puebla S.A.",
            },
        ).json()
        self.token = reg["access_token"]
        self.user_id = reg["user_id"]
        self.org_id = reg["organization_id"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

        # Subir a plan BUSINESS (hasta 10 clones) para probar orquestación multi-clon
        self.client.post(
            "/api/v1/billing/subscribe",
            headers=self.headers,
            json={"plan_code": "BUSINESS", "coupon_code": "PUEBLAPRO15"},
        )

        c_rec = self.client.post(
            "/api/v1/clones",
            headers=self.headers,
            json={
                "name": "CLONIA RECEPCIÓN",
                "role_archetype": "recepcionista",
                "objective": "Recibir prospectos y agendar citas (sin permiso de cotizar).",
                "autonomy_level": 3,
                "owner_display_name": "Pedro Ejecutivo",
                "permissions_scope": ["chat", "tasks"],
            },
        ).json()
        self.clone_reception_id = c_rec["clone_id"]

        c_sales = self.client.post(
            "/api/v1/clones",
            headers=self.headers,
            json={
                "name": "CLONIA VENTAS",
                "role_archetype": "vendedor_experto",
                "objective": "Emitir cotizaciones oficiales y cerrar pedidos.",
                "autonomy_level": 4,
                "owner_display_name": "Pedro Ejecutivo",
                "permissions_scope": ["chat", "quotes", "tasks"],
            },
        ).json()
        self.clone_sales_id = c_sales["clone_id"]

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_21_multi_clone_handoff_enforces_target_permissions(self) -> None:
        """Fase 4: Transferencia entre clones respeta permissions_scope (rechaza si destino no tiene 'quotes')."""
        # Intentar transferir tarea de 'quotes' a CLONIA RECEPCIÓN (solo tiene chat, tasks) -> HTTP 403
        denied = self.client.post(
            "/api/v1/clones/handoff",
            headers=self.headers,
            json={
                "source_clone_id": self.clone_sales_id,
                "target_clone_id": self.clone_reception_id,
                "required_permission": "quotes",
                "task_title": "Emitir cotización industrial",
            },
        )
        self.assertEqual(denied.status_code, 403)

        # Transferir de CLONIA RECEPCIÓN a CLONIA VENTAS (sí tiene 'quotes') -> Éxito
        allowed = self.client.post(
            "/api/v1/clones/handoff",
            headers=self.headers,
            json={
                "source_clone_id": self.clone_reception_id,
                "target_clone_id": self.clone_sales_id,
                "required_permission": "quotes",
                "task_title": "Preparar propuesta comercial para cliente calificado",
            },
        )
        self.assertEqual(allowed.status_code, 200)
        self.assertTrue(allowed.json()["handoff_completed"])

    def test_22_appointments_overlap_detection_and_daily_briefing_privacy(self) -> None:
        """Fase 4: Agenda bloquea citas empalmadas y el informe diario oculta importes si se solicita privacidad."""
        a1 = self.client.post(
            "/api/v1/appointments",
            headers=self.headers,
            json={
                "title": "Junta Comité Comercial",
                "starts_at_iso": "2027-01-05T10:00:00+00:00",
                "ends_at_iso": "2027-01-05T11:00:00+00:00",
            },
        )
        self.assertEqual(a1.status_code, 201)

        # Empalme 10:30 - 11:30 -> HTTP 409
        overlap = self.client.post(
            "/api/v1/appointments",
            headers=self.headers,
            json={
                "title": "Otra reunión empalmada",
                "starts_at_iso": "2027-01-05T10:30:00+00:00",
                "ends_at_iso": "2027-01-05T11:30:00+00:00",
            },
        )
        self.assertEqual(overlap.status_code, 409)

        brief_redacted = self.client.get("/api/v1/briefing/daily?hide_confidential=true", headers=self.headers).json()
        self.assertTrue(brief_redacted["confidential_redacted"])
        self.assertIn("ocultos en notificación", brief_redacted["written_briefing"])

    def test_23_install_5_official_server_automation_templates(self) -> None:
        """Fase 4: Instala las 5 plantillas oficiales de automatización en servidor."""
        res = self.client.post(
            f"/api/v1/automations/install-templates?clone_id={self.clone_sales_id}",
            headers=self.headers,
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(len(res.json()), 5)

    def test_24_realtime_voice_websocket_interrupt_mute_and_summary(self) -> None:
        """Fase 5: Sesión WebSocket de voz en tiempo real con aviso sintético, interrupción, mute y resumen."""
        with self.client.websocket_connect(f"/ws/v1/realtime-voice/{self.clone_sales_id}?token={self.token}") as ws:
            hello = ws.receive_json()
            self.assertEqual(hello["event"], "session_started")
            self.assertIn("voz sintética", hello["synthetic_voice_disclosure"])

            # Activar silencio y comprobar que ignora audio mientras está silenciado
            ws.send_json({"type": "mute", "muted": True})
            self.assertTrue(ws.receive_json()["muted"])
            ws.send_json({"type": "utterance", "text": "prueba en silencio"})
            self.assertEqual(ws.receive_json()["event"], "ignored_while_muted")

            # Quitar silencio, enviar consulta e interrumpir
            ws.send_json({"type": "mute", "muted": False})
            ws.receive_json()
            ws.send_json({"type": "utterance", "text": "Hola, buen día equipo comercial"})
            turn = ws.receive_json()
            self.assertEqual(turn["event"], "spoken_response")
            self.assertTrue(len(turn["spoken_reply"]) > 5)

            ws.send_json({"type": "interrupt"})
            self.assertEqual(ws.receive_json()["event"], "playback_interrupted")

            ws.send_json({"type": "end_session"})
            summary = ws.receive_json()
            self.assertEqual(summary["event"], "session_summary")
            self.assertGreaterEqual(summary["turns_count"], 2)

    def test_25_premium_modes_reunion_consent_and_negociacion_margin_guard(self) -> None:
        """Fase 5: Modo Reunión exige consentimiento y crea tareas; Modo Negociación defiende margen y tope 10%."""
        # Sin consentimiento de grabación -> HTTP 403
        no_consent = self.client.post(
            f"/api/v1/clones/{self.clone_sales_id}/mode-execute",
            headers=self.headers,
            json={"mode": "reunion", "payload": {"recording_consent_granted": False, "transcript": "Texto"}},
        )
        self.assertEqual(no_consent.status_code, 403)

        # Con consentimiento -> extrae acuerdos y registra tareas
        with_consent = self.client.post(
            f"/api/v1/clones/{self.clone_sales_id}/mode-execute",
            headers=self.headers,
            json={
                "mode": "reunion",
                "payload": {
                    "recording_consent_granted": True,
                    "transcript": "Iniciamos sesión. Acuerdo enviar cotización actualizada el martes. Compromiso llamar a logística.",
                },
            },
        )
        self.assertEqual(with_consent.status_code, 200)
        self.assertEqual(len(with_consent.json()["tasks_created_ids"]), 2)

        # Modo Negociación: cliente pide 18%, tope corporativo es 10% -> contraoferta segura <= 10%
        neg = self.client.post(
            f"/api/v1/clones/{self.clone_sales_id}/mode-execute",
            headers=self.headers,
            json={
                "mode": "negociacion",
                "payload": {"unit_price": "2000.00", "unit_cost": "1000.00", "requested_discount_pct": "18.00"},
            },
        ).json()
        self.assertEqual(neg["authorized_counter_discount_pct"], "10.00")
        self.assertTrue(neg["requires_human_escalation"])

    def test_26_multilingual_translation_across_9_languages(self) -> None:
        """Fase 5: Traducción funcional en los 9 idiomas previstos y rechazo de códigos no válidos."""
        for lang in ("es-MX", "es", "en", "pt", "fr", "it", "de", "zh", "ja"):
            tr = self.client.post(
                "/api/v1/ai/translate",
                headers=self.headers,
                json={"text": "Hola, su cotización y precio están disponibles. Gracias.", "target_language": lang},
            )
            self.assertEqual(tr.status_code, 200)
        self.assertIn("quotation", self.client.post("/api/v1/ai/translate", headers=self.headers, json={"text": "cotización", "target_language": "en"}).json()["translated_text"])

    def test_27_executive_analytics_export_pdf_xlsx_and_csv(self) -> None:
        """Fase 5: Exportación binaria verificada en PDF, Excel (.xlsx) y CSV separando reales, estimaciones y proyecciones."""
        pdf_r = self.client.get("/api/v1/analytics/export?format=pdf&period=trimestre", headers=self.headers)
        self.assertEqual(pdf_r.status_code, 200)
        pdf_txt = pypdf.PdfReader(io.BytesIO(pdf_r.content)).pages[0].extract_text()
        self.assertIn("CLONIA AI", pdf_txt)

        xlsx_r = self.client.get("/api/v1/analytics/export?format=xlsx&period=mes", headers=self.headers)
        self.assertEqual(xlsx_r.status_code, 200)
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_r.content))
        self.assertEqual(wb.active.title, "Dashboard_Ejecutivo")

        csv_r = self.client.get("/api/v1/analytics/export?format=csv&period=semana", headers=self.headers)
        self.assertEqual(csv_r.status_code, 200)
        self.assertIn("Métrica Real", csv_r.text)
        self.assertIn("Proyección", csv_r.text)

    def test_28_subscription_hard_quota_protection_and_extra_credits_topup(self) -> None:
        """Fase 6: Agotar cuota mensual bloquea consumo sin respaldo (HTTP 402) y compra de créditos lo reactiva."""
        # Cambiar a plan FREE (50 respuestas) y reducir límite a 1 en DB para probar bloqueo inmediato en la 2da llamada
        self.client.post("/api/v1/billing/subscribe", headers=self.headers, json={"plan_code": "FREE"})
        with self.app.state.db.connection() as conn:
            conn.execute("UPDATE subscriptions SET monthly_ai_responses_limit = 1 WHERE organization_id = ? AND status = 'active'", (self.org_id,))

        ok1 = self.client.post("/api/v1/chat/message", headers=self.headers, json={"clone_id": self.clone_sales_id, "message": "Primer mensaje dentro de cuota"})
        self.assertEqual(ok1.status_code, 200)

        blocked2 = self.client.post("/api/v1/chat/message", headers=self.headers, json={"clone_id": self.clone_sales_id, "message": "Segundo mensaje excede cuota"})
        self.assertEqual(blocked2.status_code, 402)

        # Comprar paquete de 100 créditos adicionales -> reactiva inmediatamente
        topup = self.client.post("/api/v1/billing/buy-credits", headers=self.headers, json={"extra_responses": 100, "price_mxn": "49.00"})
        self.assertEqual(topup.status_code, 201)

        ok3 = self.client.post("/api/v1/chat/message", headers=self.headers, json={"clone_id": self.clone_sales_id, "message": "Tercer mensaje respaldado por créditos"})
        self.assertEqual(ok3.status_code, 200)

    def test_29_superadmin_audit_logs_allowed_but_private_chats_always_forbidden(self) -> None:
        """Fase 6: Incluso elevando rol a SUPERADMIN, el acceso a conversaciones privadas está bloqueado por diseño."""
        with self.app.state.db.connection() as conn:
            conn.execute("UPDATE users SET platform_role = 'SUPERADMIN' WHERE id = ?", (self.user_id,))

        overview = self.client.get("/api/v1/admin/overview", headers=self.headers)
        self.assertEqual(overview.status_code, 200)

        logs = self.client.get("/api/v1/admin/audit-logs", headers=self.headers)
        self.assertEqual(logs.status_code, 200)
        self.assertGreaterEqual(len(logs.json()), 1)

        # Intento de acceder a conversaciones privadas -> HTTP 403 siempre
        priv = self.client.get("/api/v1/admin/private-conversations-blocked", headers=self.headers)
        self.assertEqual(priv.status_code, 403)

    def test_30_measured_performance_latency_benchmark(self) -> None:
        """Sección 32 y 33: Mide latencia real p95 de procesamiento conversacional RAG + validación de seguridad."""
        latencies_ms = []
        for i in range(15):
            t0 = time.perf_counter()
            r = self.client.post(
                "/api/v1/chat/message",
                headers=self.headers,
                json={"clone_id": self.clone_sales_id, "message": f"Consulta rápida de atención {i}"},
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertEqual(r.status_code, 200)
            latencies_ms.append(elapsed_ms)

        latencies_ms.sort()
        p95_ms = latencies_ms[int(len(latencies_ms) * 0.95) - 1]
        # El motor local debe responder holgadamente por debajo de 80 ms en p95
        self.assertLess(p95_ms, 80.0, f"Latencia p95 demasiado alta: {p95_ms:.2f} ms")
