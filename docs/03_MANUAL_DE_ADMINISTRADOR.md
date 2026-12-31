# Manual de Administrador General — Panel Web CLONIA AI

## 1. Gobernanza y Principio de Mínimo Privilegio
El panel administrativo (`admin-web/`) implementa seis roles estrictos:
- **Superadministrador:** Configuración global de planes, precios MXN, proveedores IA y auditoría completa.
- **Administrador:** Gestión operativa de empresas, cuotas, versiones e incidencias.
- **Finanzas:** Consulta de pagos confirmados, ingresos recurrentes (MRR), cupones y costos operativos de APIs.
- **Soporte:** Atención de tickets e incidencias técnicas sin acceso a secretos ni finanzas.
- **Operador:** Monitoreo de colas, salud de webhooks e integraciones.
- **Usuario:** Sin acceso alguno al panel administrativo (`HTTP 403`).

## 2. Privacidad por Diseño (Bloqueo de Acceso Indiscriminado)
Ningún rol administrativo dispone de endpoints ni vistas para leer conversaciones privadas, grabaciones de voz, modelos vocales o documentos confidenciales de las organizaciones clientes. Toda consulta administrativa genera un registro inmutable en la tabla `audit_logs` con IP, marca de tiempo y metadatos sanitizados.
