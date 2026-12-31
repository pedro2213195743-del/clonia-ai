package com.clonia.ai

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.clonia.ai.ui.components.CloniaNeuralSphere
import com.clonia.ai.ui.components.SphereState
import com.clonia.ai.ui.theme.*
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            var themeMode by remember { mutableStateOf(CloniaThemeMode.DARK_PREMIUM) }
            CloniaTheme(themeMode = themeMode) {
                CloniaRootExperience(
                    themeMode = themeMode,
                    onToggleTheme = {
                        themeMode = when (themeMode) {
                            CloniaThemeMode.DARK_PREMIUM -> CloniaThemeMode.LIGHT
                            CloniaThemeMode.LIGHT -> CloniaThemeMode.SYSTEM_AUTO
                            CloniaThemeMode.SYSTEM_AUTO -> CloniaThemeMode.DARK_PREMIUM
                        }
                    }
                )
            }
        }
    }
}

@Composable
fun CloniaRootExperience(
    themeMode: CloniaThemeMode,
    onToggleTheme: () -> Unit
) {
    var selectedTab by remember { mutableIntStateOf(0) }
    var sphereState by remember { mutableStateOf(SphereState.AVAILABLE) }
    var emergencyStopped by remember { mutableStateOf(false) }
    var liteBatteryMode by remember { mutableStateOf(false) }

    Scaffold(
        bottomBar = {
            NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                val tabs = listOf(
                    "Inicio" to Icons.Default.Home,
                    "Conversaciones" to Icons.Default.Forum,
                    "Clonia" to Icons.Default.AutoAwesome,
                    "Automatizaciones" to Icons.Default.AccountTree,
                    "Estadísticas" to Icons.Default.Insights
                )
                tabs.forEachIndexed { index, (title, icon) ->
                    NavigationBarItem(
                        selected = selectedTab == index,
                        onClick = { selectedTab = index },
                        icon = { Icon(icon, contentDescription = title) },
                        label = { Text(title, fontSize = 11.sp) }
                    )
                }
            }
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.background)
                .padding(innerPadding)
                .padding(horizontal = 20.dp)
                .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Spacer(Modifier.height(16.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text(
                        text = "CLONIA AI",
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onBackground
                    )
                    Text(
                        text = "Clon activo: CLONIA EJECUTIVO • ${themeMode.name}",
                        style = MaterialTheme.typography.bodySmall,
                        color = SecondarySlate
                    )
                }
                Row {
                    IconButton(onClick = { liteBatteryMode = !liteBatteryMode }) {
                        Icon(Icons.Default.BatterySaver, contentDescription = "Modo ahorro batería", tint = LuminousCyan)
                    }
                    IconButton(onClick = onToggleTheme) {
                        Icon(Icons.Default.Contrast, contentDescription = "Cambiar tema", tint = ElectricBlue)
                    }
                }
            }

            Spacer(Modifier.height(20.dp))
            CloniaNeuralSphere(
                state = if (emergencyStopped) SphereState.SUSPENDED else sphereState,
                audioAmplitude = if (sphereState == SphereState.LISTENING) 0.65f else 0.08f,
                batterySaverLiteMode = liteBatteryMode,
                onSphereTapped = {
                    if (!emergencyStopped) {
                        sphereState = if (sphereState == SphereState.LISTENING) SphereState.AVAILABLE else SphereState.LISTENING
                    }
                }
            )
            Spacer(Modifier.height(10.dp))
            Text(
                text = if (emergencyStopped) SphereState.SUSPENDED.statusLabelEs else sphereState.statusLabelEs,
                fontWeight = FontWeight.SemiBold,
                color = if (emergencyStopped) AlertRed else sphereState.color
            )

            Spacer(Modifier.height(20.dp))
            // Botón Rojo de Emergencia Obligatorio
            Button(
                onClick = {
                    emergencyStopped = !emergencyStopped
                    sphereState = if (emergencyStopped) SphereState.SUSPENDED else SphereState.AVAILABLE
                },
                colors = ButtonDefaults.buttonColors(
                    containerColor = if (emergencyStopped) ConfirmGreen else AlertRed
                ),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Icon(Icons.Default.Warning, contentDescription = null, tint = Color.White)
                Spacer(Modifier.width(8.dp))
                Text(
                    text = if (emergencyStopped) "REACTIVAR OPERACIÓN AUTORIZADA" else "DETENER CLONIA (EMERGENCIA)",
                    fontWeight = FontWeight.Bold,
                    color = Color.White
                )
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}
