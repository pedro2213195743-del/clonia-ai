# Guía Rápida de Publicación y Compilación en GitHub — CLONIA AI (`v1.0.0`)

Este paquete está estructurado en la **raíz exacta del repositorio** (sin carpetas intermedias ni archivos de Netlify) para que **GitHub Pages**, **GitHub Actions** y **GitHub Releases** funcionen automáticamente en cuanto subas los archivos.

## Paso 1. Crear el repositorio y subir el proyecto a GitHub
1. Entra a [github.com/new](https://github.com/new) y crea un repositorio llamado `clonia-ai` (rama principal `main`).
2. Descomprime `clonia_ai_v1.0.0_github_repository.zip` en una carpeta de tu computadora o teléfono.
3. Sube todos los archivos conservando las carpetas ocultas `.github/workflows/` y `.gitignore`:
   - **Con Git en terminal (recomendado para incluir `.github`):**
     ```bash
     git init -b main
     git add .
     git commit -m "Release inicial CLONIA AI v1.0.0"
     git remote add origin https://github.com/TU_USUARIO/clonia-ai.git
     git push -u origin main
     ```
   - **Con GitHub Desktop:** Selecciona *Add Existing Repository*, elige la carpeta descomprimida, haz *Commit to main* y pulsa *Publish repository*.

## Paso 2. Activar la App Web/PWA Instalable en GitHub Pages
1. En tu repositorio de GitHub, abre **Settings > Pages** (en el menú lateral izquierdo).
2. En **Build and deployment > Source**, cambia `Deploy from a branch` por **`GitHub Actions`**.
3. Ve a la pestaña **Actions**, selecciona **`CLONIA AI — Despliegue Web/PWA en GitHub Pages`** y pulsa **Run workflow** (si ya se disparó al hacer push, espera ~40 segundos).
4. Tu aplicación quedará publicada en:
   `https://TU_USUARIO.github.io/clonia-ai/`
   *(Al abrir ese enlace en Chrome en tu Samsung Android podrás pulsar "Instalar aplicación" gracias a su `manifest.webmanifest` y `sw.js` con rutas relativas `./`).*

## Paso 3. Descargar tu APK Nativo Android Compilado por GitHub
1. En tu repositorio de GitHub, ve a **Settings > Actions > General > Workflow permissions** y verifica que esté marcada la opción **`Read and write permissions`** (para permitir que el flujo cree el Release con tu APK).
2. Abre la pestaña **Actions**: verás ejecutándose **`CLONIA AI — Compilar APK Android y Publicar Release en GitHub`**, además de las **30 pruebas automatizadas del Backend FastAPI**.
3. Al terminar (~3 a 5 minutos), podrás descargar **`CLONIA-AI-v1.0.0-Android-Instalable.apk`** directamente desde:
   - La sección **Releases** en la página principal de tu repositorio GitHub (`v1.0.0-latest`), o
   - Los **Artifacts** al final de la ejecución en la pestaña **Actions**.
