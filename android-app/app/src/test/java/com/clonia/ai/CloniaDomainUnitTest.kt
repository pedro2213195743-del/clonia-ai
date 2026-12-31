package com.clonia.ai

import com.clonia.ai.domain.model.CloniaCommercialRules
import com.clonia.ai.domain.model.QuoteLineInput
import org.junit.Assert.*
import org.junit.Test
import java.math.BigDecimal

class CloniaDomainUnitTest {

    @Test
    fun quoteWithinLimitsCalculatesExactDecimalTotals() {
        val line = QuoteLineInput(
            sku = "CRM-01",
            description = "Licencia Suite Empresarial",
            quantity = BigDecimal("2"),
            unitPrice = BigDecimal("2500.00"),
            minAllowedPrice = BigDecimal("2200.00"),
            discountPct = BigDecimal("8.00"),
            taxPct = BigDecimal("16.00")
        )
        val res = CloniaCommercialRules.evaluateQuote(
            lines = listOf(line),
            maxAllowedDiscountPct = BigDecimal("10.00"),
            emergencyStopActive = false
        )
        assertFalse(res.requiresHumanApproval)
        assertEquals(BigDecimal("4600.00"), res.netSubtotal)
        assertEquals(BigDecimal("736.00"), res.taxTotal)
        assertEquals(BigDecimal("5336.00"), res.grandTotal)
    }

    @Test
    fun quoteExceedingDiscountLimitRequiresHumanApproval() {
        val line = QuoteLineInput(
            sku = "CRM-01",
            description = "Licencia Suite Empresarial",
            quantity = BigDecimal("1"),
            unitPrice = BigDecimal("2500.00"),
            minAllowedPrice = BigDecimal("2200.00"),
            discountPct = BigDecimal("15.00")
        )
        val res = CloniaCommercialRules.evaluateQuote(
            lines = listOf(line),
            maxAllowedDiscountPct = BigDecimal("10.00"),
            emergencyStopActive = false
        )
        assertTrue(res.requiresHumanApproval)
        assertTrue(res.policyViolations.isNotEmpty())
    }

    @Test
    fun chofiFareUsesUnroundedMeters() {
        // 4,735 m * $15.00 / 1000 = $71.025 -> $71.03 MXN
        val fare = CloniaCommercialRules.calculateChofiFareMxn(4735L, BigDecimal("15.00"))
        assertEquals(BigDecimal("71.03"), fare)
    }

    @Test
    fun whatsappCloudApiEnforces24hWindowAndOptOut() {
        // Baja comercial bloquea incluso con plantilla
        assertFalse(CloniaCommercialRules.canSendWhatsAppMessage(optedOut = true, hoursSinceLastCustomerMessage = 2L, approvedTemplateName = "promo_v1"))
        // Fuera de 24h sin plantilla -> bloqueado
        assertFalse(CloniaCommercialRules.canSendWhatsAppMessage(optedOut = false, hoursSinceLastCustomerMessage = 30L, approvedTemplateName = null))
        // Fuera de 24h con plantilla aprobada -> permitido
        assertTrue(CloniaCommercialRules.canSendWhatsAppMessage(optedOut = false, hoursSinceLastCustomerMessage = 30L, approvedTemplateName = "seguimiento_v1"))
        // Dentro de 24h sin plantilla -> permitido
        assertTrue(CloniaCommercialRules.canSendWhatsAppMessage(optedOut = false, hoursSinceLastCustomerMessage = 6L, approvedTemplateName = null))
    }
}
