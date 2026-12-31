package com.clonia.ai.data.local

import androidx.room.*
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "cached_conversations")
data class CachedConversationEntity(
    @PrimaryKey val id: String,
    val contactName: String,
    val channel: String,
    val lastMessage: String,
    val status: String,
    val humanTakeover: Boolean,
    val updatedAtEpochMs: Long
)

@Entity(tableName = "offline_outbox_drafts")
data class OfflineOutboxDraftEntity(
    @PrimaryKey val idempotencyKey: String,
    val conversationId: String,
    val messageBody: String,
    val createdAtEpochMs: Long,
    val validUntilEpochMs: Long,
    val syncStatus: String // PENDING, SYNCED, EXPIRED_REQUIRES_REVIEW
)

@Entity(tableName = "cached_quotes")
data class CachedQuoteEntity(
    @PrimaryKey val folio: String,
    val customerName: String,
    val grandTotalMxn: String,
    val status: String,
    val localPdfPath: String?,
    val createdAtIso: String
)

@Dao
interface CloniaOfflineDao {
    @Query("SELECT * FROM cached_conversations ORDER BY updatedAtEpochMs DESC")
    fun observeConversations(): Flow<List<CachedConversationEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertConversations(items: List<CachedConversationEntity>)

    @Query("SELECT * FROM offline_outbox_drafts WHERE syncStatus = 'PENDING'")
    suspend fun getPendingOutbox(): List<OfflineOutboxDraftEntity>

    @Query("UPDATE offline_outbox_drafts SET syncStatus = :newStatus WHERE idempotencyKey = :key")
    suspend fun updateOutboxStatus(key: String, newStatus: String)
}

@Database(
    entities = [CachedConversationEntity::class, OfflineOutboxDraftEntity::class, CachedQuoteEntity::class],
    version = 1,
    exportSchema = false
)
abstract class CloniaOfflineDatabase : RoomDatabase() {
    abstract fun offlineDao(): CloniaOfflineDao
}
