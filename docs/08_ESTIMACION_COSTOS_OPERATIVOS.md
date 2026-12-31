# Estimación Verificada de Costos Operativos y Economía Unitaria (MXN)

Cálculo generado dinámicamente por el motor financiero del backend (`estimate_plan_unit_economics`, tipo de cambio de referencia `1 USD = $20.20 MXN`, promedio de `850 tokens` por interacción RAG y comisión reducida de Google Play del `15%` para el primer millón de USD anuales):

| Plan | Precio Mensual (MXN) | Comisión Google Play (15%) | Costo Operativo Máx. (100% cuota) | Margen Neto Mínimo (MXN) | Viabilidad |
| :--- | ---: | ---: | ---: | ---: | :--- |
| **FREE** | $0.00 | -$0.00 | -$2.72 | **$-2.72** | Viable (controlado) |
| **PERSONAL** | $149.00 | -$22.35 | -$27.04 | **$99.61** | Viable (controlado) |
| **PRO** | $299.00 | -$44.85 | -$54.87 | **$199.28** | Viable (controlado) |
| **BUSINESS** | $599.00 | -$89.85 | -$124.43 | **$384.72** | Viable (controlado) |
| **ENTERPRISE** | $1499.00 | -$224.85 | -$430.51 | **$843.64** | Viable (controlado) |

## Reglas Financieras Implementadas
1. **Cero planes "ilimitados" sin techo financiero:** Cada plan posee cuota mensual estricta de respuestas de IA y minutos de voz registrados en `usage_records`, con opción de adquirir paquetes de créditos adicionales prepagados.
2. **Enrutamiento inteligente de costos:** Consultas frecuentes, saludos y cálculos comerciales utilizan modelos eficientes (`gemini-2.5-flash` / `gpt-4o-mini` + motor determinista `Decimal`), reservando modelos de mayor costo únicamente para análisis gerenciales complejos.
