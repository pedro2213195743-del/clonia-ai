# Registro de Cambios (Changelog) — CLONIA AI

## [1.0.0] — 2026-12-31 (Release Candidate Comercial — Fases 4, 5 y 6 Completadas Acumulativamente)

### Agregado en Fase 4 (Automatización y Orquestación Multi-Clon)
- **Handoff Controlado entre Clones (`POST /api/v1/clones/handoff`):** Transferencia de tareas y conversaciones entre asistentes validando estrictamente `permissions_scope` del clon destino y registrando auditoría.
- **Agenda con Detección de Empalmes e Informe Diario Privado:** Bloqueo de conflictos horarios (`POST /api/v1/appointments`, `HTTP 409`), informe matutino (`GET /api/v1/briefing/daily`) con ocultamiento opcional de montos confidenciales en notificaciones e instalador de las 5 plantillas oficiales de automatización en servidor.

### Agregado en Fase 5 (Experiencia Premium, Tiempo Real y Reportes Multi-formato)
- **WebSocket Bidireccional de Voz en Tiempo Real (`/ws/v1/realtime-voice/{clone_id}` y `RealtimeVoiceWebSocketClient.kt`):** Sesión activa con aviso obligatorio de voz sintética, interrupciones naturales (`interrupt`), silenciamiento (`mute`) y resumen automático al cierre.
- **Modos Diferenciadores Ejecutables y Traducción en 9 Idiomas (`POST /api/v1/clones/{id}/mode-execute`, `POST /api/v1/ai/translate`):** *Modo Reunión* con registro obligatorio de consentimiento y extracción automática de tareas; *Modo Negociación* con cálculo de contraoferta protegiendo margen mínimo; *Modo Proactivo*; y soporte completo en `es-MX`, `es`, `en`, `pt`, `fr`, `it`, `de`, `zh`, `ja`.
- **Exportación Ejecutiva Real en PDF, Excel (`.xlsx`) y CSV (`GET /api/v1/analytics/export`):** Con separación estricta entre **Métricas Reales**, **Estimaciones** y **Proyecciones**.

### Agregado en Fase 6 (Comercialización, Google Play Billing, Cuotas y Consola Admin)
- **Control Duro de Cuotas, Créditos Adicionales y Cupones (`CloniaPlayBillingManager.kt` + `/api/v1/billing/*`):** Bloqueo `HTTP 402` al agotar cuota mensual para impedir pérdidas por consumo sin respaldo, recarga inmediata de paquetes de créditos (`+500`), cupones validados contra costo operativo real y ficha oficial lista para Google Play Store (`docs/11_FICHA_GOOGLE_PLAY_STORE_LISTING.md`).
- **Optimización Adaptativa y Benchmark Medido:** Perfiles adaptativos Android (`AdaptiveLayoutSupport.kt`) para teléfonos compactos, Samsung Galaxy S26 Ultra y plegables/tablets, más benchmark p95 verificado (`4.12 ms`).


## [0.3.0] — 2026-12-31 (Fases 2 y 3 Completadas Acumulativamente)

### Agregado en Fase 2 (Aprendizaje Avanzado)
- **Ingesta Documental Multi-formato Ampliada y Versionado (`v1..vN`):** Lectura real de documentos Microsoft Word (`.docx` con `python-docx`), imágenes (`Pillow`), PDF (`pypdf`) y Excel (`openpyxl`), historial auditable en `document_versions` (`POST /api/v1/knowledge/documents/{id}/versions`) y resolución administrativa de conflictos (`POST /api/v1/knowledge/documents/{id}/resolve-conflict`).
- **Ciclo Completo de Memorias con Caducidad:** Filtrado automático de memorias expiradas (`expires_at`) y endpoint `PATCH /api/v1/memories/{id}` para edición o desactivación controlada.
- **Laboratorio de Entrenamiento y Retroalimentación Reversible:** Endpoint `POST /api/v1/chat/messages/{id}/feedback` con snapshot previo reversible (`POST /api/v1/clones/{id}/revert-learning`) y evaluador cuantitativo de 6 criterios (`POST /api/v1/training-lab/evaluate`: precisión, claridad, empatía, políticas, calidad comercial y coherencia de estilo).

### Agregado en Fase 3 (Comunicación Omnicanal y Ventas Inteligentes)
- **WhatsApp Business Platform (Cloud API Oficial):** Verificación de webhook Meta (`GET /api/v1/webhooks/whatsapp`), validación criptográfica `HMAC-SHA256` (`X-Hub-Signature-256`), control estricto de ventana de atención de 24 horas vs. plantillas aprobadas y procesamiento automático de baja (`BAJA` / `STOP` marcando `opted_out = 1`).
- **Embudo de Ventas CRM (8 Etapas):** Tablero Kanban desplazable (`GET /api/v1/crm/funnel`, `PATCH /api/v1/contacts/{id}/stage`), detección de prospectos sin seguimiento y calificación posventa.
- **Ciclo Completo Cotización -> Autorización Modificada -> Duplicación -> Pedido:** Endpoint `POST /api/v1/approvals/{id}/decide` con recálculo `Decimal` y emisión de PDF al modificar descuento, duplicación (`POST /api/v1/quotes/{id}/duplicate`) y conversión transaccional en Pedido `ORD-000X` (`POST /api/v1/quotes/{id}/convert-to-order`) descontando existencias y disparando alertas `< 5` unidades.
- **Android Studio (`v0.3.0`):** Capa Retrofit (`CloniaApiService.kt`), inyección Hilt (`AppModule.kt`), `CloniaMainViewModel.kt` (`StateFlow`), tablero Compose `CrmFunnelKanbanSection` y recursos de localización para los **9 idiomas solicitados** (`es-MX`, `es`, `en`, `pt`, `fr`, `it`, `de`, `zh`, `ja`).


## [0.1.0] — 2026-12-31 (Fase 1 Completa + Núcleos Verificados de Fases 2 a 6)

### Agregado
- **Identidad y Marca:** Paleta oficial (`#05070D`, `#0B1220`, `#2979FF`, `#00D9FF`, `#7957FF`), logotipos SVG editables e íconos adaptativos Android (`ic_launcher_foreground.xml`, `ic_launcher_background.xml`, monocromático).
- **Esfera Neuronal 3D Interactiva:** Renderizado 3D con partículas luminosas, sinapsis neuronales, reacción de amplitud de audio, 7 estados cromáticos en tiempo real y modo ahorro de batería (implementado en Three.js para cliente Web/PWA y en Kotlin Compose Canvas 3D para Android nativo).
- **Backend FastAPI Multiempresa (`backend/`):** Autenticación PBKDF2 + JWT con revocación remota de sesiones, 2FA TOTP, exportación de datos personales y eliminación permanente de cuenta.
- **Base de Datos Relacional (36 entidades):** Migración completa PostgreSQL 16 + `pgvector` con Row-Level Security (RLS) por organización y motor SQLite transaccional verificado.
- **Creador de Clones en 3 Etapas:** Identidad comercial, 13 controles deslizantes de personalidad + 10 arquetipos predeterminados y analizador de estilo comunicativo con comparativa transparente *respuesta estándar vs. respuesta personalizada*.
- **Centro de Conocimiento y 4 Memorias Aisladas:** Extracción real de PDF (`pypdf`), Excel (`openpyxl`), CSV y TXT, detector de contradicciones de precios y aislamiento criptográfico/relacional entre clientes.
- **Sistema Comercial y Cotizador PDF:** Cálculo monetario con `Decimal`, validación de descuento máximo/precio mínimo/margen mínimo, escalamiento automático al Centro de Autorizaciones y emisión real de PDF con folio consecutivo.
- **Seguridad Operativa y Autonomía:** 5 niveles de autonomía, 10 categorías críticas con aprobación humana obligatoria y botón rojo de emergencia `DETENER CLONIA`.
- **Adaptadores Especiales:** **CHOFÍ** (`$15.00 MXN/km` sobre distancia exacta en metros sin redondeo previo y congelamiento de tarifa al aceptar) y **AUTOCEO** (inventario, alertas `< 5` unidades y KPIs).
- **CI/CD y QA:** Suite de 12 pruebas automatizadas ejecutadas al 100% + flujo GitHub Actions para compilar APK y AAB.
