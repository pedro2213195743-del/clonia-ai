# Guía de Instalación Local y Despliegue en Nube — CLONIA AI

## 1. Requisitos Previos
- **Backend:** Python 3.11+, PostgreSQL 16 con extensión `pgvector` (o SQLite integrado para desarrollo local), Redis 7+.
- **Aplicación Android:** Android Studio Ladybug (2024.2.1+) con JDK 17 y Android SDK 35 (mínimo soportado: Android 10 / API 29).
- **Panel Web Admin:** Node.js 20+ y npm 10+.

## 2. Ejecución Rápida del Backend y Pruebas QA
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
# Ejecutar las 12 pruebas automatizadas de calidad y seguridad
PYTHONPATH=. python3 -m unittest discover -s tests -p "test_*.py" -v
# Iniciar servidor API en http://localhost:8000 (Documentación Swagger en /docs)
uvicorn app.main:app --reload --port 8000
```

## 3. Despliegue con Docker Compose (PostgreSQL 16 + pgvector + Redis + API)
```bash
cp .env.example .env
# Editar .env estableciendo CLONIA_JWT_SECRET y POSTGRES_PASSWORD seguros
docker compose up --build -d
```

## 4. Compilación de la Aplicación Android (`com.clonia.ai`)
### Opción A: En Android Studio
1. Abrir la carpeta `android-app/` en Android Studio.
2. Esperar sincronización de Gradle y ejecutar `Build > Build Bundle(s) / APK(s) > Build APK(s)`.

### Opción B: Compilación Automatizada en la Nube (GitHub Actions)
1. Subir el repositorio a GitHub.
2. Ir a la pestaña **Actions** y ejecutar `CLONIA AI — Compilación Automatizada Android APK & AAB`.
3. Descargar los artefactos generados `clonia-ai-v0.1.0-debug-apk` (instalable en teléfono para pruebas) y `clonia-ai-v0.1.0-release-aab`.

## 5. Separación de Entornos (Desarrollo, Pruebas y Producción)
- **Desarrollo (`CLONIA_ENV=development`):** Base local SQLite o contenedor Docker local, llaves sandbox.
- **Pruebas / Staging (`CLONIA_ENV=staging`):** Base PostgreSQL aislada con datos sintéticos, webhooks de prueba Meta.
- **Producción (`CLONIA_ENV=production`):** Google Cloud Run o AWS ECS Fargate detrás de HTTPS TLS 1.3, Cloud SQL / RDS PostgreSQL con `pgvector` y respaldos diarios cifrados, secretos administrados en Google Secret Manager o AWS Secrets Manager.
