package com.krikora.app.feature.community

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
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.CommunityMatchCreateRequest
import com.krikora.app.core.network.CommunityMatchCreated
import com.krikora.app.core.prefs.UserPreferences
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.PrimaryActionButton
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class CommunityCreateUiState(
    val title: String = "",
    val venue: String = "",
    val team1: String = "",
    val team2: String = "",
    val team1Players: String = "",
    val team2Players: String = "",
    val oversLimit: String = "20",
    val scorerName: String = "",
    val creating: Boolean = false,
    val error: String? = null,
    val created: CommunityMatchCreated? = null,
)

class CommunityCreateViewModel(
    private val repository: CricketRepository,
    private val preferences: UserPreferences,
) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(CommunityCreateUiState())
    val state = _state.asStateFlow()

    fun setTitle(v: String) { _state.value = _state.value.copy(title = v) }
    fun setVenue(v: String) { _state.value = _state.value.copy(venue = v) }
    fun setTeam1(v: String) { _state.value = _state.value.copy(team1 = v) }
    fun setTeam2(v: String) { _state.value = _state.value.copy(team2 = v) }
    fun setTeam1Players(v: String) { _state.value = _state.value.copy(team1Players = v) }
    fun setTeam2Players(v: String) { _state.value = _state.value.copy(team2Players = v) }
    fun setOversLimit(v: String) { _state.value = _state.value.copy(oversLimit = v.filter { ch -> ch.isDigit() }) }
    fun setScorerName(v: String) { _state.value = _state.value.copy(scorerName = v) }

    private fun splitPlayers(text: String): List<String> =
        text.split(",").map { it.trim() }.filter { it.isNotEmpty() }.take(11)

    fun create() {
        val s = _state.value
        val title = s.title.trim()
        val team1 = s.team1.trim()
        val team2 = s.team2.trim()
        val scorer = s.scorerName.trim()
        val overs = s.oversLimit.toIntOrNull() ?: 20
        if (title.length < 2) {
            _state.value = s.copy(error = "Title needs at least 2 characters.")
            return
        }
        if (team1.isEmpty() || team2.isEmpty()) {
            _state.value = s.copy(error = "Both team names are required.")
            return
        }
        if (team1.equals(team2, ignoreCase = true)) {
            _state.value = s.copy(error = "The two team names must differ.")
            return
        }
        if (scorer.isEmpty()) {
            _state.value = s.copy(error = "Scorer name is required.")
            return
        }
        if (overs < 1 || overs > 50) {
            _state.value = s.copy(error = "Overs per innings must be from 1 to 50.")
            return
        }
        if (s.creating) return
        _state.value = s.copy(creating = true, error = null)
        viewModelScope.launch {
            try {
                val created = repository.createCommunityMatch(
                    CommunityMatchCreateRequest(
                        title = title,
                        venueText = s.venue.trim(),
                        team1Name = team1,
                        team2Name = team2,
                        team1Players = splitPlayers(s.team1Players),
                        team2Players = splitPlayers(s.team2Players),
                        oversLimit = overs,
                        scorerName = scorer,
                    )
                )
                if (created.scorerKey.isNotBlank()) {
                    // The key is shown once by the API. Keep it on this device for scoring.
                    runCatching { preferences.setScorerKey(created.match.id, created.scorerKey) }
                }
                _state.value = _state.value.copy(creating = false, error = null, created = created)
            } catch (e: Exception) {
                _state.value = _state.value.copy(creating = false, error = e.userMessage())
            }
        }
    }
}

@Composable
fun CommunityCreateScreen(
    viewModel: CommunityCreateViewModel,
    onBack: () -> Unit,
    onCreated: (Int) -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val created = state.created

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = if (created != null) "Match created" else "New community match",
                subtitle = "Community-scored · unverified · never mixed with official data",
                onBack = onBack,
            )
        }
        if (created == null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Match details")
                    OutlinedTextField(
                        value = state.title, onValueChange = { viewModel.setTitle(it) },
                        label = { Text("Title (e.g. Sunday Premier League)") },
                        singleLine = true, modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(6.dp))
                    OutlinedTextField(
                        value = state.venue, onValueChange = { viewModel.setVenue(it) },
                        label = { Text("Venue (optional)") },
                        singleLine = true, modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(6.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = state.team1, onValueChange = { viewModel.setTeam1(it) },
                            label = { Text("Team 1") }, singleLine = true, modifier = Modifier.weight(1f),
                        )
                        OutlinedTextField(
                            value = state.team2, onValueChange = { viewModel.setTeam2(it) },
                            label = { Text("Team 2") }, singleLine = true, modifier = Modifier.weight(1f),
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = state.oversLimit, onValueChange = { viewModel.setOversLimit(it) },
                            label = { Text("Overs per innings") }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f),
                        )
                        OutlinedTextField(
                            value = state.scorerName, onValueChange = { viewModel.setScorerName(it) },
                            label = { Text("Scorer name") }, singleLine = true,
                            modifier = Modifier.weight(1.4f),
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    OutlinedTextField(
                        value = state.team1Players, onValueChange = { viewModel.setTeam1Players(it) },
                        label = { Text("Team 1 players (comma separated, optional)") },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(6.dp))
                    OutlinedTextField(
                        value = state.team2Players, onValueChange = { viewModel.setTeam2Players(it) },
                        label = { Text("Team 2 players (comma separated, optional)") },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(8.dp))
                    KrikoraCard(padding = PaddingValues(10.dp)) {
                        Text(
                            text = "If you add players, each ball must use names from these lists. Leave them empty to type any name when scoring.",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Spacer(Modifier.height(12.dp))
                    if (state.error != null) {
                        Text(text = state.error ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                        Spacer(Modifier.height(6.dp))
                    }
                    PrimaryActionButton(
                        text = if (state.creating) "Creating…" else "Create match",
                        onClick = { if (!state.creating) viewModel.create() },
                    )
                }
            }
        } else {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Pill(
                                text = "COMMUNITY · UNVERIFIED",
                                background = MaterialTheme.colorScheme.tertiary.copy(alpha = 0.18f),
                                foreground = MaterialTheme.colorScheme.tertiary,
                            )
                        }
                        Spacer(Modifier.height(8.dp))
                        Text(text = created.match.title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                        Spacer(Modifier.height(2.dp))
                        Text(
                            text = "${created.match.team1Name} vs ${created.match.team2Name} · ${created.match.oversLimit} overs",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    SectionTitle("Scorer key")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        Text(
                            text = created.scorerKey,
                            style = MaterialTheme.typography.titleSmall,
                            color = MaterialTheme.colorScheme.primary,
                            fontWeight = FontWeight.Bold,
                        )
                        Spacer(Modifier.height(6.dp))
                        Text(
                            text = created.scorerKeyNote ?: "This key is shown once. It is needed to score and correct this match. It is saved on this device.",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = "It is now saved on this device. Write it down if you want to score from another device.",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Spacer(Modifier.height(14.dp))
                    PrimaryActionButton(text = "Open match and score", onClick = { onCreated(created.match.id) })
                }
            }
        }
    }
}
