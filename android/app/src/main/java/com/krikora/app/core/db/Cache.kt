package com.krikora.app.core.db

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase

/**
 * Offline-first cache: every API payload the app has loaded is stored as JSON
 * keyed by request. When the network fails the repository serves the stored copy.
 */
@Entity(tableName = "cache_entries")
data class CacheEntity(
    @PrimaryKey val cacheKey: String,
    val payload: String,
    val updatedAt: Long,
)

@Dao
interface CacheDao {
    @Query("SELECT * FROM cache_entries WHERE cacheKey = :key")
    suspend fun get(key: String): CacheEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun put(entry: CacheEntity)

    @Query("DELETE FROM cache_entries WHERE updatedAt < :cutoff")
    suspend fun evictOlderThan(cutoff: Long)

    @Query("DELETE FROM cache_entries")
    suspend fun clear()

    @Query("SELECT MAX(updatedAt) FROM cache_entries")
    suspend fun lastUpdatedAt(): Long?
}

@Database(entities = [CacheEntity::class], version = 1, exportSchema = false)
abstract class KrikoraDatabase : RoomDatabase() {
    abstract fun cacheDao(): CacheDao
}
