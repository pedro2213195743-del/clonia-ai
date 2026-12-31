package com.clonia.ai.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

enum class CloniaThemeMode { DARK_PREMIUM, LIGHT, SYSTEM_AUTO }

private val PremiumDarkScheme = darkColorScheme(
    primary = ElectricBlue,
    secondary = LuminousCyan,
    tertiary = TechViolet,
    background = DeepBlack,
    surface = MidnightBlue,
    onPrimary = PureWhite,
    onSecondary = DeepBlack,
    onBackground = PureWhite,
    onSurface = PureWhite,
    error = AlertRed
)

private val CleanLightScheme = lightColorScheme(
    primary = ElectricBlue,
    secondary = TechViolet,
    tertiary = ConfirmGreen,
    background = Color(0xFFF8FAFC),
    surface = PureWhite,
    onPrimary = PureWhite,
    onBackground = MidnightBlue,
    onSurface = MidnightBlue,
    error = AlertRed
)

@Composable
fun CloniaTheme(
    themeMode: CloniaThemeMode = CloniaThemeMode.DARK_PREMIUM,
    content: @Composable () -> Unit
) {
    val useDark = when (themeMode) {
        CloniaThemeMode.DARK_PREMIUM -> true
        CloniaThemeMode.LIGHT -> false
        CloniaThemeMode.SYSTEM_AUTO -> isSystemInDarkTheme()
    }
    MaterialTheme(
        colorScheme = if (useDark) PremiumDarkScheme else CleanLightScheme,
        content = content
    )
}
