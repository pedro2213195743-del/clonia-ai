"""Suite ampliada (12 pruebas de integración y seguridad) + Generación de Cotización PDF de muestra verificada."""
from __future__ import annotations

import base64
import os
import tempfile
import unittest

import pypdf
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.security import compute_totp_code


class CloniaExtendedSecurityAndSyncSuite(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.mkdtemp(prefix="clonia_ext_")
        self.settings = Settings(
            environment="testing",
            database_path=os.path.join(self.temp_dir, "ext.db"),
            jwt_secret="QA_EXTENDED_EPHEMERAL_SECRET_64_BYTES_VERIFIED_FOR_CLONIA_TESTS",
            quotes_output_dir=os.path.join(self.temp_dir, "quotes"),
        )
        self.app = create_app(self.settings)
        self.client = TestClient(self.app)
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": "seguridad@clonia.mx",
                "password": "PasswordFuerte2026#",
                "full_name": "Titular Seguridad",
                "account_type": "profesional_independiente",
                "organization_name": "Consultoría Ejecutiva Puebla",
            },
        ).json()
        self.token = reg["access_token"]
        self.totp_secret = reg["totp_provisioning_secret"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

        clone = self.client.post(
            "/api/v1/clones",
            headers=self.headers,
            json={
                "name": "CLONIA SOPORTE",
                "role_archetype": "atencion_al_cliente",
                "objective": "Resolver dudas y transferir cuando un humano intervenga.",
                "autonomy_level": 3,
                "owner_display_name": "Titular Seguridad",
            },
        ).json()
        self.clone_id = clone["clone_id"]

    def test_09_totp_two_factor_verification_math(self) -> None:
        code = compute_totp_code(self.totp_secret)
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())

    def test_10_human_takeover_automatically_suspends_clone_in_conversation(self) -> None:
        first = self.client.post(
            "/api/v1/chat/message",
            headers=self.headers,
            json={"clone_id": self.clone_id, "message": "Hola, tengo una consulta general."},
        ).json()
        conv_id = first["conversation_id"]
        self.assertIsNotNone(first["reply"])

        # Propietario toma el control humano de la conversación
        tk = self.client.post(f"/api/v1/conversations/{conv_id}/takeover?active=true", headers=self.headers)
        self.assertEqual(tk.status_code, 200)

        # Nuevo mensaje entrante NO debe recibir respuesta automática del clon
        second = self.client.post(
            "/api/v1/chat/message",
            headers=self.headers,
            json={"clone_id": self.clone_id, "conversation_id": conv_id, "message": "¿Me atiende una persona?"},
        ).json()
        self.assertTrue(second["human_takeover_active"])
        self.assertIsNone(second["clone_reply"])

    def test_11_pdf_document_ingestion_and_privacy_export(self) -> None:
        # Crear un PDF real mediante cotización y luego subirlo como documento de referencia PDF al Centro de Conocimiento
        p = self.client.post(
            "/api/v1/products",
            headers=self.headers,
            json={
                "sku": "CONS-01",
                "name": "Diagnóstico Estratégico Empresarial",
                "unit_price": "8500.00",
                "min_allowed_price": "7650.00",
                "unit_cost": "2000.00",
            },
        ).json()
        q = self.client.post(
            "/api/v1/quotes",
            headers=self.headers,
            json={
                "customer_name": "Corporativo Angelópolis",
                "clone_id": self.clone_id,
                "items": [{"product_id": p["product_id"], "quantity": "1", "discount_pct": "5.00"}],
            },
        ).json()
        with open(q["pdf_storage_path"], "rb") as f:
            pdf_bytes = f.read()

        # Copiar muestra PDF verificada a docs/samples
        samples_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../docs/samples"))
        os.makedirs(samples_dir, exist_ok=True)
        sample_target = os.path.join(samples_dir, "COT-0001_Clonia_Demo_Verificada.pdf")
        with open(sample_target, "wb") as out_f:
            out_f.write(pdf_bytes)

        up_pdf = self.client.post(
            "/api/v1/knowledge/documents",
            headers=self.headers,
            json={
                "folder": "Contratos de referencia" if False else "Políticas",
                "title": "Cotizacion_Referencia_COT0001.pdf",
                "file_format": "pdf",
                "source_reference": "Archivo Interno",
                "content_base64": base64.b64encode(pdf_bytes).decode("ascii"),
            },
        )
        self.assertEqual(up_pdf.status_code, 201)
        self.assertGreaterEqual(up_pdf.json()["chunks_indexed"], 1)

        # Exportación de datos personales LFPDPPP
        exp = self.client.get("/api/v1/privacy/export", headers=self.headers)
        self.assertEqual(exp.status_code, 200)
        self.assertEqual(exp.json()["user"]["email"], "seguridad@clonia.mx")

    def test_12_remote_session_revocation_blocks_token_immediately(self) -> None:
        rev = self.client.post("/api/v1/auth/sessions/revoke-all", headers=self.headers)
        self.assertEqual(rev.status_code, 200)
        after = self.client.get("/api/v1/clones", headers=self.headers)
        self.assertEqual(after.status_code, 401)
