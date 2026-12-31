package com.clonia.ai.domain.model

import java.math.BigDecimal
import java.math.RoundingMode

enum class AutonomyLevel(val level: Int, val titleEs: String) {
    OBSERVER(1, "Observador"),
    COPILOT(2, "Copiloto"),
    ASSISTANT(3, "Asistente"),
    EXECUTIVE(4, "Ejecutivo"),
    ADVANCED_AUTOMATION(5, "Automatización Avanzada")
}

data class QuoteLineInput(
    val sku: String,
    val description: String,
    val quantity: BigDecimal,
    val unitPrice: BigDecimal,
    val minAllowedPrice: BigDecimal,
    val discountPct: BigDecimal,
    val taxPct: BigDecimal = BigDecimal("16.00"),
    val cloneAuthorized: Boolean = true
)

data class QuoteComputationResult(
    val grossSubtotal: BigDecimal,
    val discountTotal: BigDecimal,
    val netSubtotal: BigDecimal,
    val taxTotal: BigDecimal,
    val grandTotal: BigDecimal,
    val requiresHumanApproval: Boolean,
    val policyViolations: List<String>
)

object CloniaCommercialRules {
    private val HUNDRED = BigDecimal("100")

    /**
     * Calcula cotización con aritmética BigDecimal exacta (ROUND_HALF_UP a 2 decimales)
     * y verifica que la IA jamás supere el descuento máximo ni baje del precio mínimo.
     */
    fun evaluateQuote(
        lines: List<QuoteLineInput>,
        maxAllowedDiscountPct: BigDecimal,
        emergencyStopActive: Boolean
    ): QuoteComputationResult {
        require(!emergencyStopActive) { "DETENER CLONIA activo: ejecución comercial bloqueada." }
        require(lines.isNotEmpty()) { "La cotización requiere al menos una partida." }

        val violations = mutableListOf<String>()
        var gross = BigDecimal.ZERO.setScale(2)
        var disc = BigDecimal.ZERO.setScale(2)
        var tax = BigDecimal.ZERO.setScale(2)

        for (line in lines) {
            if (!line.cloneAuthorized) {
                violations += "SKU ${line.sku} no autorizado para cotización autónoma."
            }
            if (line.discountPct > maxAllowedDiscountPct) {
                violations += "Descuento ${line.discountPct}% en ${line.sku} excede límite (${maxAllowedDiscountPct}%)."
            }
            val effectiveUnit = line.unitPrice
                .multiply(HUNDRED.subtract(line.discountPct))
                .divide(HUNDRED, 6, RoundingMode.HALF_UP)
            if (effectiveUnit < line.minAllowedPrice) {
                violations += "Precio neto en ${line.sku} inferior al mínimo autorizado (${line.minAllowedPrice})."
            }

            val lineGross = line.quantity.multiply(line.unitPrice).setScale(2, RoundingMode.HALF_UP)
            val lineDisc = lineGross.multiply(line.discountPct).divide(HUNDRED, 2, RoundingMode.HALF_UP)
            val lineNet = lineGross.subtract(lineDisc)
            val lineTax = lineNet.multiply(line.taxPct).divide(HUNDRED, 2, RoundingMode.HALF_UP)

            gross = gross.add(lineGross)
            disc = disc.add(lineDisc)
            tax = tax.add(lineTax)
        }

        val net = gross.subtract(disc)
        val total = net.add(tax)
        return QuoteComputationResult(
            grossSubtotal = gross,
            discountTotal = disc,
            netSubtotal = net,
            taxTotal = tax,
            grandTotal = total,
            requiresHumanApproval = violations.isNotEmpty(),
            policyViolations = violations
        )
    }

    /**
     * Regla CHOFÍ: Tarifa exacta en metros sin redondear la distancia antes del cálculo.
     */
    fun calculateChofiFareMxn(
        exactDistanceMeters: Long,
        ratePerKmMxn: BigDecimal = BigDecimal("15.00")
    ): BigDecimal {
        require(exactDistanceMeters > 0) { "La distancia en metros debe ser positiva." }
        val exactKm = BigDecimal(exactDistanceMeters).divide(BigDecimal("1000"), 6, RoundingMode.UNNECESSARY)
        return exactKm.multiply(ratePerKmMxn).setScale(2, RoundingMode.HALF_UP)
    }

    /**
     * Regla WhatsApp Business Cloud API (Fase 3):
     * Bloquea envíos si el contacto solicitó BAJA; fuera de ventana de 24h exige plantilla aprobada.
     */
    fun canSendWhatsAppMessage(
        optedOut: Boolean,
        hoursSinceLastCustomerMessage: Long?,
        approvedTemplateName: String?
    ): Boolean {
        if (optedOut) return false
        val within24h = hoursSinceLastCustomerMessage != null && hoursSinceLastCustomerMessage <= 24L
        return within24h || !approvedTemplateName.isNullOrBlank()
    }
}
