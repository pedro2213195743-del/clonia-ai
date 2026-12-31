package com.clonia.ai.data.local

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/**
 * Almacenamiento cifrado respaldado por Android Keystore.
 * Jamás guarda claves privadas de proveedores de IA en el APK; únicamente tokens JWT de corta duración.
 */
class SecureTokenStorage(context: Context) {
    private val masterKey = MasterKey.Builder(context)
        .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
        .build()

    private val prefs = EncryptedSharedPreferences.create(
        context,
        "clonia_secure_session",
        masterKey,
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )

    fun saveAccessToken(token: String) {
        prefs.edit().putString("jwt_access", token).apply()
    }

    fun getAccessToken(): String? = prefs.getString("jwt_access", null)

    fun clearSession() {
        prefs.edit().clear().apply()
    }
}
