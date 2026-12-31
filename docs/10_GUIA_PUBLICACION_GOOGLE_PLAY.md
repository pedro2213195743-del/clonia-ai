# Guía de Preparación y Publicación en Google Play — CLONIA AI (`com.clonia.ai`)

## 1. Requisitos de Cuenta y Firma Segura
1. Registrar cuenta de desarrollador en **Google Play Console** (personal con verificación de identidad o empresarial con número D-U-N-S).
2. Activar **Play App Signing** y generar su llave de subida (`upload-keystore.jks`) fuera del repositorio:
   ```bash
   keytool -genkey -v -keystore clonia-upload.jks -keyalg RSA -keysize 2048 -validity 10000 -alias clonia_upload
   ```
   *Jamás agregue archivos `.jks` o contraseñas a Git; cárguelos como GitHub Encrypted Secrets para el flujo CI/CD.*

## 2. Formulario de Seguridad de los Datos (Data Safety) en Play Console
- **Cifrado en tránsito:** Sí (HTTPS/TLS obligatorio en `network_security_config.xml`).
- **Eliminación de cuenta y datos:** Sí, disponible dentro de la app (`Configuración > Privacidad > Eliminar cuenta permanentemente`) y mediante enlace web.
- **Permiso `RECORD_AUDIO`:** Declarar uso exclusivo en primer plano cuando el usuario pulsa hablar con su clon o graba muestras vocales voluntarias.
- **Política de Contenido Generado por IA (Google Play AI Policy):** Mantener activos los mecanismos de reporte/calificación (`Me gusta / No me gusta / Corregir / Bloquear expresión`) en cada mensaje generado por IA y el filtro contra instrucciones maliciosas.

## 3. Flujo de Lanzamiento Recomendado
1. **Prueba Interna (Internal Testing):** Subir el `AAB` (`versionCode 1`, `0.1.0`) para hasta 100 evaluadores internos y validar Google Play Billing con cuentas licenciadas de prueba.
2. **Prueba Cerrada (Closed Testing):** Validar métricas de estabilidad (Crash-free users > 99.5% en Android Vitals, pruebas en gama media y Samsung Galaxy S26 Ultra / plegables).
3. **Producción (`1.0.0`):** Publicar ficha en `es-MX` e idiomas adicionales con capturas reales, aviso de privacidad publicado en URL HTTPS y precios de suscripción configurados en MXN.
