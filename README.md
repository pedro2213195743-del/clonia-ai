# CLONIA AI — Plataforma Multiempresa de Asistentes y Clones Digitales

> **"Una versión de ti que nunca duerme"**
> *Tu inteligencia. Tu esencia. Tu asistente digital.*

- **Identificación de aplicación:** `CLONIA AI`
- **Package Name Android:** `com.clonia.ai`
- **Versión actual Release Candidate:** `1.0.0` (Fases 1 a 6 completadas y verificadas con 30 pruebas QA) ( Objetivo comercial: `1.0.0`)
- **Idioma principal:** Español de México (`es-MX`) con arquitectura multilingüe (`en`, `es`, `pt`, `fr`, `it`, `de`, `zh`, `ja`).

## Estructura del Repositorio

- `android-app/` — Proyecto nativo Android Studio (Kotlin 2.0, Jetpack Compose, Material 3 personalizado `#05070D`/`#0B1220`/`#2979FF`/`#00D9FF`/`#7957FF`, Clean Architecture, MVVM, Hilt, Room Offline-First, Android Keystore, BiometricPrompt, Esfera Neuronal 3D `CloniaNeuralSphere.kt` a 60/120 FPS y modo ahorro de batería).
- `backend/` — API REST modular en Python 3.11 + FastAPI, migración PostgreSQL 16 + `pgvector` con las 36 entidades multiempresa, motor SQLite local para desarrollo/pruebas inmediatas, generación real de cotizaciones PDF (`reportlab`) con aritmética `Decimal`, ingesta real de PDF (`pypdf`) y Excel (`openpyxl`), firewall anti-prompt-injection, guardrails anti-alucinación de precios, botón rojo `DETENER CLONIA` y adaptadores **CHOFÍ** y **AUTOCEO**.
- `admin-web/` — Panel Web Privado de Administrador General (Next.js 14 + TypeScript + Tailwind CSS) con matriz RBAC de 6 roles bajo principio de mínimo privilegio y auditoría de accesos.
- `pwa-mobile/` — Versión Web/PWA móvil autónoma lista para publicación automática en **GitHub Pages** (`deploy-github-pages.yml`).
- `assets/brand/` — Logotipos vectoriales originales editables (`.svg`) para fondo oscuro, fondo claro e ícono monocromático.
- `.github/workflows/` — Integración y compilación continua (GitHub Actions) que ejecuta pruebas unitarias y compila automáticamente el `APK` instalable de pruebas y el `Android App Bundle (AAB)`.
- `docs/` — Manuales técnicos, comerciales, operativos, OpenAPI 3.1 JSON, muestra PDF verificada (`COT-0001_Clonia_Demo_Verificada.pdf`) y borrador legal LFPDPPP.
