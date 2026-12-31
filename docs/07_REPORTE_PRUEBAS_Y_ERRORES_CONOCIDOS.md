# Reporte Real de Control de Calidad (QA), Compilación y Limitaciones Conocidas

## 1. Pruebas Automatizadas Ejecutadas y Verificadas (12/12 Aprobadas)
Comando ejecutado en entorno Python 3.11:
`PYTHONPATH=. python3 -m unittest discover -s tests -p "test_*.py" -v` — **Resultado: 12 tests ejecutados en 2.262s — OK (100% aprobados).**

1. `test_01_style_learning_transparency_and_comparison`: Verifica generación de perfil editable y comparativa estándar vs. personalizada sin afirmar reentrenamiento falso de pesos.
2. `test_02_anti_hallucination_never_invents_prices`: Verifica que ante un producto inexistente el clon jamás invente cifras y escale a aclaración/humano.
3. `test_03_excel_and_pdf_knowledge_extraction_and_conflict_detection`: Verifica lectura real de `.xlsx`, cita documental exacta y bloqueo con alerta al subir un documento con precio contradictorio.
4. `test_04_strict_customer_and_tenant_isolation`: Verifica que la memoria confidencial del Cliente 1 jamás sea visible para el Cliente 2 ni para otra empresa.
5. `test_05_quote_decimal_math_pdf_and_discount_limit_enforcement`: Verifica cálculo `Decimal` exacto (`$5,336.00 MXN`), generación y lectura real del archivo PDF `COT-0001` y retención automática en Autorizaciones cuando se pide `15%` sobre límite de `10%`.
6. `test_06_chofi_exact_meter_tariff_and_price_freeze`: Verifica tarifa de `4,735 m` a `$15.00 MXN/km` = `$71.03 MXN` sin redondear kilómetros previamente y congelamiento al aceptar.
7. `test_07_message_deduplication_prompt_injection_and_emergency_stop`: Verifica intercepción de mensajes duplicados, bloqueo de *prompt injection*, aprobación obligatoria en transferencias de dinero y suspensión total inmediata con el botón rojo `DETENER CLONIA`.
8. `test_08_voice_consent_and_admin_least_privilege`: Verifica bloqueo `HTTP 403` ante clonación vocal bancaria/de terceros sin consentimiento y bloqueo de acceso administrativo a usuarios regulares.
9. `test_09_totp_two_factor_verification_math`: Verifica generación RFC 6238 de códigos 2FA de 6 dígitos.
10. `test_10_human_takeover_automatically_suspends_clone_in_conversation`: Verifica que al intervenir el propietario humano en una conversación, el clon suspenda sus respuestas automáticas en ese hilo.
11. `test_11_pdf_document_ingestion_and_privacy_export`: Verifica extracción de texto desde PDF real con `pypdf` y exportación JSON de datos personales.
12. `test_12_remote_session_revocation_blocks_token_immediately`: Verifica que el cierre remoto de sesiones invalide inmediatamente los tokens emitidos (`HTTP 401`).

## 2. Hallazgos / Advertencias Detectadas Durante Ejecución
- **Advertencia observada:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead` emitida por la versión preinstalada de FastAPI/Starlette del contenedor al instanciar `TestClient`. No afecta la ejecución de producción con `uvicorn` ni la validez de las pruebas HTTP.

## 3. Estado Real de Compilación Android y Limitaciones del Entorno Actual
- **Estado real:** El contenedor Linux actual cuenta con `OpenJDK 17.0.21.1`, `Python 3.11.2` y `Node.js`, pero **no tiene preinstalado el Android SDK (`android.jar`, `aapt2`, `kotlinc`)** y opera sin descarga externa de paquetes Gradle.
- **Solución real implementada (sin simular binarios falsos):**
  1. Se entrega el proyecto Android Studio completo (`android-app/`, `com.clonia.ai`) con configuración limpia de Gradle Kotlin DSL y pruebas unitarias JUnit4 (`CloniaDomainUnitTest.kt`).
  2. Se entrega el flujo automatizado `.github/workflows/android-apk-aab-ci.yml` que descarga el Android SDK oficial en GitHub Actions, ejecuta `gradle testDebugUnitTest`, compila el `APK` instalable y el `AAB` de Google Play y los publica como artefactos descargables.
  3. Se entrega adicionalmente la aplicación interactiva Web/PWA móvil completa (`clonia_ai_app.html` y `pwa-mobile/`) lista para probarse de inmediato y empaquetarse en dispositivos Android.

## 4. Funciones Pendientes de Credenciales Externas para Activación en Vivo
- Webhooks bidireccionales reales con WhatsApp, Messenger, Instagram, Telegram, Gmail y Outlook requieren registrar las aplicaciones OAuth/Meta del propietario y colocar sus tokens en `.env`.
- Validación criptográfica real de recibos de Google Play Billing requiere dar de alta `com.clonia.ai` en Google Play Console y cargar el JSON de cuenta de servicio (`GOOGLE_PLAY_SERVICE_ACCOUNT_JSON`).
- Telefonía VoIP empresarial futura requiere contratar troncal SIP/WebRTC autorizada (ej. Twilio Programmable Voice / Telnyx).

## 5. Actualización Acumulativa v0.3.0 (Fases 2 y 3 — 20/20 Pruebas Aprobadas)
- **Ejecución real:** `Ran 20 tests in 3.474s — OK` (12 pruebas de Fase 1 conservadas + 8 nuevas pruebas de Fases 2 y 3: ingesta `.docx` y versionado `v1->v2`, caducidad/edición de memorias, feedback reversible y Laboratorio de 6 métricas, firma HMAC `X-Hub-Signature-256` de WhatsApp Cloud API, regla de ventana de 24h y comando `BAJA`, aprobación con descuento modificado al 10% generando PDF, conversión atómica de cotización a pedido `ORD-0001` descontando inventario y resolución de conflicto documental).
- **Auditoría acumulativa Web/Canvas:** `check_web_app.py --previous` ejecutado con **0 errores, 0 advertencias y 0 funciones eliminadas**.

## 6. Cierre Release Candidate v1.0.0 (Fases 4, 5 y 6 — 30/30 Pruebas Aprobadas + Benchmark Real)
- **Ejecución real:** `Ran 30 tests in 4.636s — OK` (100% aprobadas: suma validación de permisos en handoff multi-clon, detección de empalmes en agenda, plantillas de automatización en servidor, sesión WebSocket de voz en tiempo real con `mute`/`interrupt`/resumen, *Modo Reunión* con consentimiento y extracción de tareas, *Modo Negociación* con protección de margen, traducción en los 9 idiomas, exportación binaria PDF/XLSX/CSV, bloqueo de cuota agotada `HTTP 402` + reactivación por compra de créditos y bloqueo de acceso a chats privados incluso para `SUPERADMIN`).
- **Benchmark de rendimiento medido (30 turnos autenticados completos):** Promedio `3.92 ms` | Mediana (`p50`) `3.85 ms` | Percentil 95 (`p95`) `4.12 ms`.
- **Auditoría acumulativa Web/Canvas (`v0.3.0` → `v1.0.0`):** `check_web_app.py --previous` ejecutado con **0 errores, 0 advertencias y 0 funciones eliminadas**.
