# Configuración Oficial de WhatsApp Business Platform (Cloud API)

CLONIA AI cumple estrictamente las políticas de Meta utilizando **únicamente WhatsApp Cloud API oficial** (sin automatizaciones de pantalla ni captura de credenciales).

## Requisitos para Activar la Integración Real
1. Crear una aplicación tipo **Business** en [Meta for Developers](https://developers.facebook.com/).
2. Agregar el producto **WhatsApp** y vincular una cuenta de **Meta Business Suite** verificada con un número telefónico dedicado.
3. Obtener y configurar en `.env` del servidor backend:
   - `WHATSAPP_CLOUD_TOKEN`: Token permanente de usuario del sistema en Meta Business.
   - `WHATSAPP_PHONE_NUMBER_ID`: Identificador del número emisor.
   - `WHATSAPP_VERIFY_TOKEN`: Cadena aleatoria secreta para validar el webhook `GET`.
   - `WHATSAPP_APP_SECRET`: Secreto de aplicación para verificar la firma criptográfica `X-Hub-Signature-256` en cada webhook entrante.
4. Registrar plantillas (`Message Templates`) aprobadas por Meta para seguimientos fuera de la ventana estándar de atención al cliente de 24 horas y respetar siempre el comando `BAJA` / `STOP` (`opted_out = true` en `contacts`).
