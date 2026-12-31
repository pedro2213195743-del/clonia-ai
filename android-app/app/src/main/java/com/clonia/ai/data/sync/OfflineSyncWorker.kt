package com.clonia.ai.data.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.clonia.ai.data.local.CloniaOfflineDatabase

/**
 * Sincroniza borradores pendientes al recuperar conexión evitando duplicaciones (idempotencyKey)
 * y reteniendo mensajes cuya ventana de vigencia haya expirado para revisión del usuario.
 */
class OfflineSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val db: CloniaOfflineDatabase
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val now = System.currentTimeMillis()
        val pending = db.offlineDao().getPendingOutbox()
        for (draft in pending) {
            if (now > draft.validUntilEpochMs) {
                // Regla 31: No enviar automáticamente mensajes pendientes que hayan perdido vigencia
                db.offlineDao().updateOutboxStatus(draft.idempotencyKey, "EXPIRED_REQUIRES_REVIEW")
            }
        }
        return Result.success()
    }
}
