package com.clonia.ai.ui.adaptive

import androidx.compose.material3.windowsizeclass.WindowWidthSizeClass
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

enum class DevicePostureProfile(val sphereDiameter: Dp, val useDualPane: Boolean) {
    COMPACT_PHONE(220.dp, false),
    FLAGSHIP_LARGE_S26_ULTRA(256.dp, false),
    FOLDABLE_OR_TABLET_EXPANDED(280.dp, true)
}

@Composable
fun resolveDevicePosture(widthSizeClass: WindowWidthSizeClass, screenHeightDp: Int): DevicePostureProfile =
    when (widthSizeClass) {
        WindowWidthSizeClass.Expanded, WindowWidthSizeClass.Medium -> DevicePostureProfile.FOLDABLE_OR_TABLET_EXPANDED
        else -> if (screenHeightDp >= 860) DevicePostureProfile.FLAGSHIP_LARGE_S26_ULTRA else DevicePostureProfile.COMPACT_PHONE
    }
