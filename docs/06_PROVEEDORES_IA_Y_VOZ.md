# Conexión de Proveedores de Inteligencia Artificial y Clonación de Voz

## 1. Modelos de Lenguaje (Multiproveedor con Respaldo Automático)
Nunca incruste claves privadas dentro del APK de Android. Todas las llamadas de producción transitan por el backend de CLONIA AI configurando `.env`:
- **Google Gemini (Prioridad 1):** Obtener clave en Google AI Studio / Vertex AI y asignar `GEMINI_API_KEY=...` (modelo predeterminado: `gemini-2.5-flash`).
- **OpenAI (Prioridad 2):** Asignar `OPENAI_API_KEY=...` (modelo predeterminado: `gpt-4o-mini`).
- **Anthropic Claude (Prioridad 3):** Asignar `ANTHROPIC_API_KEY=...` (modelo predeterminado: `claude-3-5-haiku-latest`).
- **Modelos Locales Compatibles (Prioridad 4):** Instalar Ollama o vLLM en servidor propio y definir `OLLAMA_BASE_URL=http://servidor-gpu:11434`.

*Nota transparente:* Mientras no se configure ninguna clave externa en `.env`, el backend informa `configured_integrations: false` en `/api/v1/health` y responde usando el motor determinista local (`clonia_grounded_rag_local`) basado exclusivamente en catálogo, documentos y memorias verificadas.

## 2. Clonación de Voz con Consentimiento Verificable
- Configurar `ELEVENLABS_API_KEY` (o proveedor empresarial equivalente como Azure Custom Neural Voice).
- El endpoint `/api/v1/voice/profiles` exige `explicit_consent_granted = true`, `identity_verified = true`, evidencia SHA-256 registrada en `consent_records`, aviso obligatorio de voz sintética al destinatario y bloquea cualquier solicitud destinada a verificaciones bancarias o biométricas.
