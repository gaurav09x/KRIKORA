package com.krikora.app.feature.profile

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.AppConfig
import com.krikora.app.core.prefs.FollowedPlayer
import com.krikora.app.core.prefs.FollowedTeam
import com.krikora.app.core.prefs.UserPreferences
import com.krikora.app.core.sync.SyncScheduler
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.formatTimestamp
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch

data class ProfileUiState(
    val themeMode: String = "system",
    val baseUrlInput: String = AppConfig.DEFAULT_API_BASE_URL,
    val followedTeams: List<FollowedTeam> = emptyList(),
    val followedPlayers: List<FollowedPlayer> = emptyList(),
    val lastSyncAt: Long? = null,
    val message: String? = null,
)

class ProfileViewModel(
    private val preferences: UserPreferences,
    private val repository: CricketRepository,
) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(ProfileUiState())
    val state = _state.asStateFlow()

    init {
        viewModelScope.launch {
            preferences.themeMode.collect { mode -> _state.value = _state.value.copy(themeMode = mode) }
        }
        viewModelScope.launch {
            preferences.baseUrl.collect { url -> _state.value = _state.value.copy(baseUrlInput = url) }
        }
        viewModelScope.launch {
            preferences.followedTeams.collect { teams -> _state.value = _state.value.copy(followedTeams = teams) }
        }
        viewModelScope.launch {
            preferences.followedPlayers.collect { players -> _state.value = _state.value.copy(followedPlayers = players) }
        }
        refreshSyncTime()
    }

    fun setTheme(mode: String) {
        viewModelScope.launch { preferences.setThemeMode(mode) }
    }

    fun onBaseUrlChange(value: String) {
        _state.value = _state.value.copy(baseUrlInput = value, message = null)
    }

    fun saveBaseUrl() {
        viewModelScope.launch {
            preferences.setBaseUrl(_state.value.baseUrlInput)
            _state.value = _state.value.copy(
                baseUrlInput = preferences.baseUrl.first(),
                message = "Server address saved. Data will refresh from the new address.",
            )
        }
    }

    fun removeTeam(id: Int) {
        viewModelScope.launch { preferences.toggleTeam(FollowedTeam(id, "")) }
    }

    fun removePlayer(id: Int) {
        viewModelScope.launch { preferences.togglePlayer(FollowedPlayer(id, "")) }
    }

    fun syncNow() {
        viewModelScope.launch {
            _state.value = _state.value.copy(message = "Syncing…")
            runCatching { repository.prefetchHome() }
            refreshSyncTime()
            _state.value = _state.value.copy(message = "Sync finished. Saved data is up to date if the server was reachable.")
        }
    }

    private fun refreshSyncTime() {
        viewModelScope.launch {
            val last = runCatching { repository.lastSyncAt() }.getOrNull()
            _state.value = _state.value.copy(lastSyncAt = last)
        }
    }
}

@Composable
fun ProfileScreen(viewModel: ProfileViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Profile", subtitle = "Free forever · No account · No ads", onBack = onBack) }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Appearance")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SelectablePill("System", state.themeMode == "system") { viewModel.setTheme("system") }
                    SelectablePill("Dark", state.themeMode == "dark") { viewModel.setTheme("dark") }
                    SelectablePill("Light", state.themeMode == "light") { viewModel.setTheme("light") }
                }
                Spacer(Modifier.height(4.dp))
                Text(text = "Dark is the default design. The choice is saved on this device.", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Server")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    OutlinedTextField(
                        value = state.baseUrlInput,
                        onValueChange = { viewModel.onBaseUrlChange(it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("API base URL") },
                        singleLine = true,
                    )
                    Spacer(Modifier.height(8.dp))
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        SecondaryActionButton(text = "Save address", onClick = { viewModel.saveBaseUrl() })
                        state.message?.let { msg ->
                            Text(text = msg, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary, modifier = Modifier.weight(1f))
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = "Android emulator uses http://10.0.2.2:8000/ to reach this PC. On a real phone use http://<PC-LAN-IP>:8000/ while on the same Wi-Fi.",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Offline data")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text(text = "Last saved data: ${formatTimestamp(state.lastSyncAt)}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface)
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = "Every match, player and coverage page you open is saved on the device. Without a connection, KRIKORA shows the saved copy with an offline label.",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(8.dp))
                    SecondaryActionButton(
                        text = "Sync now",
                        onClick = {
                            SyncScheduler.syncNow(context)
                            viewModel.syncNow()
                        },
                    )
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Followed teams (${state.followedTeams.size})")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    if (state.followedTeams.isEmpty()) {
                        Text(text = "No followed teams yet. Open a team and tap Follow.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    } else {
                        state.followedTeams.forEach { team ->
                            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text(text = team.name, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
                                SecondaryActionButton(text = "Remove", onClick = { viewModel.removeTeam(team.id) })
                            }
                        }
                    }
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Followed players (${state.followedPlayers.size})")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    if (state.followedPlayers.isEmpty()) {
                        Text(text = "No followed players yet. Open a player and tap Follow.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    } else {
                        state.followedPlayers.forEach { player ->
                            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text(text = player.name, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
                                SecondaryActionButton(text = "Remove", onClick = { viewModel.removePlayer(player.id) })
                            }
                        }
                    }
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("About KRIKORA")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Pill(text = "FREE FOREVER", background = MaterialTheme.colorScheme.primaryContainer, foreground = MaterialTheme.colorScheme.onPrimaryContainer)
                        Spacer(Modifier.weight(1f))
                        Text(text = "v1.0.0", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(text = AppConfig.BRAND_TAGLINE, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.Bold)
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = "KRIKORA is free: no subscriptions, no ads, no paywall, no account. Historical match data is verified against the source catalogue. Live scoring is disabled because no free, legally redistributable live source exists.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Data and licences")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text(text = AppConfig.ATTRIBUTION, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = "Other data sources evaluated: OpenCricket API (free tier excludes live and redistribution — restricted), ESPN public scoreboard (terms prohibit scraping — rejected), commercial live feeds (paid — rejected), KRIKORA community scoring (internal, unverified).",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Disclaimer")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text(
                        text = "KRIKORA is an independent cricket statistics app. It is not affiliated with the ICC or any cricket board. Community scores are unverified and are never shown as official data.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}
