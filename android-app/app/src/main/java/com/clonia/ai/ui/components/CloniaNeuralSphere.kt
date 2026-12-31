package com.clonia.ai.ui.components

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.clonia.ai.ui.theme.*
import kotlin.math.PI
import kotlin.math.acos
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

enum class SphereState(val color: Color, val statusLabelEs: String) {
    AVAILABLE(ElectricBlue, "Estoy disponible"),
    LISTENING(LuminousCyan, "Escuchando en tiempo real..."),
    PROCESSING(TechViolet, "Procesando con memoria contextual..."),
    COMPLETED(ConfirmGreen, "Tarea completada"),
    AUTH_REQUIRED(AuthAmber, "Necesito tu autorización"),
    ERROR(AlertRed, "Alerta o atención requerida"),
    SUSPENDED(SecondarySlate, "Automatización suspendida")
}

private data class Vec3(val x: Float, val y: Float, val z: Float)

/**
 * Esfera tridimensional neuronal de CLONIA AI optimizada a 60/120 FPS (Samsung S26 Ultra)
 * con modo ligero (batterySaverLiteMode) para gama media/baja y reacción a intensidad de voz.
 */
@Composable
fun CloniaNeuralSphere(
    state: SphereState,
    audioAmplitude: Float = 0f, // 0.0f .. 1.0f
    batterySaverLiteMode: Boolean = false,
    diameter: Dp = 230.dp,
    onSphereTapped: () -> Unit
) {
    val particleCount = if (batterySaverLiteMode) 56 else 148
    val baseNodes = remember(particleCount) {
        val goldenRatio = (1f + sqrt(5f)) / 2f
        List(particleCount) { i ->
            val theta = (2.0 * PI * i / goldenRatio).toFloat()
            val phi = acos(1f - 2f * (i + 0.5f) / particleCount)
            Vec3(
                x = cos(theta) * sin(phi),
                y = cos(phi),
                z = sin(theta) * sin(phi)
            )
        }
    }

    val transition = rememberInfiniteTransition(label = "clonia_sphere_rotation")
    val phase by transition.animateFloat(
        initialValue = 0f,
        targetValue = (2f * PI).toFloat(),
        animationSpec = infiniteRepeatable(
            animation = tween(
                durationMillis = if (batterySaverLiteMode) 18000 else 10000,
                easing = LinearEasing
            ),
            repeatMode = RepeatMode.Restart
        ),
        label = "phase"
    )

    val activePhase = if (state == SphereState.SUSPENDED) 0.4f else phase
    val pulse = 1f + (audioAmplitude.coerceIn(0f, 1f) * 0.24f)

    Canvas(
        modifier = Modifier
            .size(diameter)
            .semantics { contentDescription = "Esfera inteligente CLONIA AI: ${state.statusLabelEs}" }
            .clickable(
                interactionSource = remember { MutableInteractionSource() },
                indication = null,
                onClick = onSphereTapped
            )
    ) {
        val cx = size.width / 2f
        val cy = size.height / 2f
        val radius = (size.minDimension * 0.36f) * pulse

        // Halo volumétrico central
        drawCircle(
            brush = Brush.radialGradient(
                colors = listOf(
                    state.color.copy(alpha = 0.34f),
                    state.color.copy(alpha = 0.08f),
                    Color.Transparent
                ),
                center = Offset(cx, cy),
                radius = radius * 1.45f
            ),
            radius = radius * 1.45f,
            center = Offset(cx, cy)
        )

        val cosY = cos(activePhase)
        val sinY = sin(activePhase)
        val projected = baseNodes.mapIndexed { idx, p ->
            val wave = if (batterySaverLiteMode) 1f else 1f + 0.05f * sin(activePhase * 3f + idx * 0.3f)
            val rx = (p.x * cosY - p.z * sinY) * wave
            val rz = (p.x * sinY + p.z * cosY) * wave
            val ry = p.y * wave
            val perspective = 2.4f / (2.4f - rz * 0.7f)
            Triple(
                Offset(cx + rx * radius * perspective, cy + ry * radius * perspective),
                rz,
                perspective
            )
        }

        // Conexiones neuronales sinápticas (omitidas en modo ultra-ahorro si está suspendido)
        if (!batterySaverLiteMode) {
            val maxDistSq = (radius * 0.42f) * (radius * 0.42f)
            for (i in projected.indices step 2) {
                val (p1, z1, _) = projected[i]
                if (z1 < -0.25f) continue
                for (j in i + 1 until minOf(i + 12, projected.size)) {
                    val (p2, z2, _) = projected[j]
                    val dx = p1.x - p2.x
                    val dy = p1.y - p2.y
                    val dSq = dx * dx + dy * dy
                    if (dSq < maxDistSq && z2 > -0.35f) {
                        val alpha = ((1f - dSq / maxDistSq) * 0.32f).coerceIn(0.03f, 0.35f)
                        drawLine(
                            color = state.color.copy(alpha = alpha),
                            start = p1,
                            end = p2,
                            strokeWidth = 1.4f
                        )
                    }
                }
            }
        }

        // Partículas luminosas ordenadas por profundidad
        projected.sortedBy { it.second }.forEach { (pt, z, persp) ->
            val alpha = ((z + 1.2f) / 2.2f).coerceIn(0.18f, 0.98f)
            val dotRadius = (2.4f * persp) * (1f + audioAmplitude * 0.45f)
            drawCircle(
                color = state.color.copy(alpha = alpha),
                radius = dotRadius,
                center = pt
            )
        }
    }
}
