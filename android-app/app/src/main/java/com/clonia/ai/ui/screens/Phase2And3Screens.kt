package com.clonia.ai.ui.screens

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.clonia.ai.ui.theme.*
import com.clonia.ai.ui.viewmodel.CrmContactCard

private val CRM_STAGES = listOf(
    "prospecto_nuevo" to "Prospecto nuevo",
    "contactado" to "Contactado",
    "interesado" to "Interesado",
    "calificado" to "Calificado",
    "cotizacion_enviada" to "Cotización enviada",
    "negociacion" to "Negociación",
    "venta_ganada" to "Venta ganada",
    "venta_perdida" to "Venta perdida"
)

/**
 * Tablero Embudo de Ventas Kanban Desplazable (Fase 3 - Sección 13).
 */
@Composable
fun CrmFunnelKanbanSection(
    contacts: List<CrmContactCard>,
    onAdvanceStage: (String, String) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        CRM_STAGES.forEachIndexed { idx, (code, label) ->
            val stageContacts = contacts.filter { it.stage == code }
            Surface(
                shape = RoundedCornerShape(20.dp),
                color = MaterialTheme.colorScheme.surface,
                tonalElevation = 3.dp,
                modifier = Modifier.width(240.dp).padding(vertical = 4.dp)
            ) {
                Column(modifier = Modifier.padding(14.dp)) {
                    Text(
                        text = "$label (${stageContacts.size})",
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.Bold,
                        color = LuminousCyan
                    )
                    Spacer(Modifier.height(8.dp))
                    stageContacts.forEach { c ->
                        Card(
                            shape = RoundedCornerShape(14.dp),
                            modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp)
                        ) {
                            Column(modifier = Modifier.padding(10.dp)) {
                                Text(c.fullName, fontWeight = FontWeight.SemiBold)
                                Text(
                                    text = if (c.optedOut) "BAJA registrada"
                                    else if (c.within24hWindow) "${c.channel} • Ventana 24h activa"
                                    else "${c.channel} • Requiere plantilla Meta",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = if (c.optedOut) AlertRed else SecondarySlate
                                )
                                if (idx + 1 < CRM_STAGES.size) {
                                    TextButton(
                                        onClick = { onAdvanceStage(c.id, CRM_STAGES[idx + 1].first) }
                                    ) {
                                        Text("Avanzar etapa →", color = ElectricBlue)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
