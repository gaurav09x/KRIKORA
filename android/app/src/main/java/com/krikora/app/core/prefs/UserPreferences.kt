package com.krikora.app.core.prefs

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.krikora.app.core.AppConfig
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

private val Context.dataStore: DataStore<Preferences> by preferencesDataStore(name = "krikora_prefs")

@Serializable
data class FollowedTeam(val id: Int, val name: String)

@Serializable
data class FollowedPlayer(val id: Int, val name: String)

/** User settings and follows, stored on device. No account, no cloud. */
class UserPreferences(private val context: Context) {

    private val themeKey = stringPreferencesKey("theme_mode")
    private val baseUrlKey = stringPreferencesKey("api_base_url")
    private val teamsKey = stringPreferencesKey("followed_teams")
    private val playersKey = stringPreferencesKey("followed_players")
    private val scorerKeysKey = stringPreferencesKey("community_scorer_keys")

    private val json = Json { ignoreUnknownKeys = true }

    val themeMode: Flow<String> = context.dataStore.data.map { it[themeKey] ?: "system" }
    val baseUrl: Flow<String> = context.dataStore.data.map { it[baseUrlKey] ?: AppConfig.DEFAULT_API_BASE_URL }
    val followedTeams: Flow<List<FollowedTeam>> = context.dataStore.data.map { prefs ->
        val raw = prefs[teamsKey] ?: return@map emptyList()
        runCatching { json.decodeFromString<List<FollowedTeam>>(raw) }.getOrDefault(emptyList())
    }
    val followedPlayers: Flow<List<FollowedPlayer>> = context.dataStore.data.map { prefs ->
        val raw = prefs[playersKey] ?: return@map emptyList()
        runCatching { json.decodeFromString<List<FollowedPlayer>>(raw) }.getOrDefault(emptyList())
    }
    private val scorerKeys: Flow<Map<String, String>> = context.dataStore.data.map { prefs ->
        val raw = prefs[scorerKeysKey] ?: return@map emptyMap()
        runCatching { json.decodeFromString<Map<String, String>>(raw) }.getOrDefault(emptyMap())
    }

    suspend fun themeModeNow(): String = themeMode.first()

    suspend fun setThemeMode(mode: String) {
        context.dataStore.edit { it[themeKey] = mode }
    }

    suspend fun setBaseUrl(url: String) {
        val trimmed = url.trim()
        if (trimmed.isNotEmpty()) context.dataStore.edit { it[baseUrlKey] = trimmed }
    }

    /** Scorer key for a community match, kept only on this device. */
    suspend fun scorerKey(matchId: Int): String? = scorerKeys.first()[matchId.toString()]

    suspend fun setScorerKey(matchId: Int, key: String) {
        val clean = key.trim()
        if (clean.isEmpty()) return
        context.dataStore.edit { prefs ->
            val current = prefs[scorerKeysKey]?.let { runCatching { json.decodeFromString<Map<String, String>>(it) }.getOrDefault(emptyMap()) } ?: emptyMap()
            prefs[scorerKeysKey] = json.encodeToString(current + (matchId.toString() to clean))
        }
    }

    suspend fun clearScorerKey(matchId: Int) {
        context.dataStore.edit { prefs ->
            val current = prefs[scorerKeysKey]?.let { runCatching { json.decodeFromString<Map<String, String>>(it) }.getOrDefault(emptyMap()) } ?: emptyMap()
            prefs[scorerKeysKey] = json.encodeToString(current - matchId.toString())
        }
    }

    suspend fun toggleTeam(team: FollowedTeam) {
        context.dataStore.edit { prefs ->
            val current = prefs[teamsKey]?.let { runCatching { json.decodeFromString<List<FollowedTeam>>(it) }.getOrDefault(emptyList()) } ?: emptyList()
            val next = if (current.any { it.id == team.id }) current.filterNot { it.id == team.id } else current + team
            prefs[teamsKey] = json.encodeToString(next)
        }
    }

    suspend fun togglePlayer(player: FollowedPlayer) {
        context.dataStore.edit { prefs ->
            val current = prefs[playersKey]?.let { runCatching { json.decodeFromString<List<FollowedPlayer>>(it) }.getOrDefault(emptyList()) } ?: emptyList()
            val next = if (current.any { it.id == player.id }) current.filterNot { it.id == player.id } else current + player
            prefs[playersKey] = json.encodeToString(next)
        }
    }
}
