# Documentación de APIs REST y Modelo Entidad-Relación (36 Entidades)

La especificación completa OpenAPI 3.1 generada directamente desde el código fuente se incluye en `docs/openapi_clonia_v0.1.0.json`.

## 1. Endpoints Principales (`/api/v1`)
- `GET /api/v1/health` — Estado del servidor y diagnóstico transparente de credenciales externas configuradas.
- `POST /api/v1/auth/register` | `POST /api/v1/auth/login` | `POST /api/v1/auth/sessions/revoke-all` — Registro multiempresa, JWT de corta duración, 2FA TOTP y cierre remoto de sesiones.
- `GET /api/v1/privacy/export` | `DELETE /api/v1/privacy/delete-account` — Portabilidad y eliminación permanente conforme a privacidad LFPDPPP.
- `POST /api/v1/clones` | `GET /api/v1/clones` — Creación de clones especializados con análisis de estilo comunicativo.
- `POST /api/v1/products` — Alta de catálogo e inventario con precio mínimo y autorización por IA.
- `POST /api/v1/knowledge/documents` | `GET /api/v1/knowledge/search` — Ingesta documental (PDF, XLSX, CSV, TXT), detección de contradicciones y búsqueda semántica.
- `POST /api/v1/contacts` | `POST /api/v1/memories` | `GET /api/v1/memories` — CRM y 4 memorias independientes con aislamiento por `contact_id` y `organization_id`.
- `POST /api/v1/chat/message` | `POST /api/v1/conversations/{id}/takeover` — Motor conversacional con deduplicación, detección de inconformidad y suspensión inmediata cuando interviene un humano.
- `POST /api/v1/quotes` — Motor de cotizaciones en PDF con aritmética `Decimal` exacta y validación de límites comerciales.
- `POST /api/v1/automations` | `POST /api/v1/automations/{id}/trigger` — Constructor `CUANDO + CONDICIÓN + ACCIÓN` con prevención de bucles y duplicados.
- `POST /api/v1/autonomy/emergency-stop` | `POST /api/v1/autonomy/check-action` | `GET /api/v1/approvals` — Botón rojo `DETENER CLONIA` y Centro de Autorizaciones.
- `POST /api/v1/integrations/chofi/trips` | `POST /api/v1/integrations/chofi/trips/{id}/accept` — Adaptador **CHOFÍ** con tarifa exacta en metros y precio congelado.
- `GET /api/v1/integrations/autoceo/snapshot` — Adaptador **AUTOCEO** con alertas de inventario `< 5` unidades.
- `POST /api/v1/voice/profiles` — Registro de perfiles de voz con verificación de consentimiento y bloqueo de usos bancarios/biométricos.
- `GET /api/v1/analytics/dashboard` | `GET /api/v1/billing/plans-economics` | `GET /api/v1/admin/overview` — Estadísticas verificables, economía unitaria y consola administrativa.

## 2. Modelo Entidad-Relación (36 Tablas en `001_postgresql_pgvector_schema.sql`)
- **Identidad y Gobernanza:** `users` (1:N) `organization_members` (N:1) `organizations`; `roles` (1:N) `permissions`; `consent_records`; `audit_logs`.
- **Clones y Voz:** `organizations` (1:N) `digital_clones` (1:1) `clone_profiles`; `voice_profiles` vinculada a `consent_records`.
- **Conocimiento y Memoria:** `knowledge_documents` (1:N) `document_versions` y `document_chunks` (`vector(1536)`); `memories` aislada por `organization_id` y `contact_id`.
- **Omnicanalidad y CRM:** `channels`, `contacts`, `conversations`, `messages` (con índice único `(organization_id, idempotency_key)`), `message_attachments`.
- **Comercial y Operaciones:** `products` (1:1) `inventory`, `promotions`, `quotes` (1:N) `quote_items`, `orders`, `tasks`, `appointments`.
- **Automatización y Control:** `automations` (1:N) `automation_runs`, `approvals`, `notifications`, `integration_connections`.
- **Monetización:** `subscriptions` (1:N) `payments`, `usage_records`, `ai_providers`.
