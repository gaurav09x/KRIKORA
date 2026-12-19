package com.krikora.app.feature.team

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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.TeamDetail
import com.krikora.app.core.prefs.FollowedTeam
import com.krikora.app.core.prefs.UserPreferences
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KeyValueRow
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.MatchCard
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.components.StatTile
import com.krikora.app.ui.dec
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class TeamUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val format: String? = null,
    val team: TeamDetail? = null,
    val following: Boolean = false,
)

class TeamViewModel(
    private val repository: CricketRepository,
    private val preferences: UserPreferences,
    private val teamId: Int,
) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(TeamUiState())
    val state = _state.asStateFlow()

    init {
        load(format = null)
        viewModelScope.launch {
            preferences.followedTeams.collect { list ->
                _state.value = _state.value.copy(following = list.any { it.id == teamId })
            }
        }
    }

    fun load(format: String?) {
        _state.value = _state.value.copy(format = format, loading = _state.value.team == null, error = null)
        viewModelScope.launch {
            try {
                val result = repository.team(teamId, format)
                _state.value = _state.value.copy(
                    loading = false,
                    error = null,
                    team = result.data,
                    fromCache = result.fromCache,
                    cachedAt = result.cachedAt,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }

    fun toggleFollow() {
        val name = _state.value.team?.name ?: return
        viewModelScope.launch { preferences.toggleTeam(FollowedTeam(teamId, name)) }
    }
}

@Composable
fun TeamDetailScreen(viewModel: TeamViewModel, onBack: () -> Unit, onOpenMatch: (Int) -> Unit, onOpenPlayer: (Int) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val team = state.team

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = team?.name ?: "Team",
                subtitle = team?.let { listOfNotNull(it.teamType?.replaceFirstChar { c -> c.uppercase() }, it.country).joinToString(" · ") },
                onBack = onBack,
                trailing = {
                    if (team != null) {
                        SelectablePill(text = if (state.following) "Following" else "Follow", selected = state.following, onClick = { viewModel.toggleFollow() })
                    }
                },
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading) item { LoadingView("Loading team…") }
        if (!state.loading && state.error != null && team == null) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load(state.format) }) }
        }

        item {
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp)) {
                item { SelectablePill("All formats", state.format == null) { viewModel.load(null) } }
                item { SelectablePill("Test", state.format == "Test") { viewModel.load("Test") } }
                item { SelectablePill("ODI", state.format == "ODI") { viewModel.load("ODI") } }
                item { SelectablePill("T20", state.format == "T20") { viewModel.load("T20") } }
            }
        }

        if (team != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Record")
                    val overall = team.record?.overall
                    if (overall != null) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            StatTile("Played", overall.played.toString(), Modifier.weight(1f))
                            StatTile("Won", overall.won.toString(), Modifier.weight(1f))
                            StatTile("Lost", overall.lost.toString(), Modifier.weight(1f))
                            StatTile("Win %", dec(overall.winPercentage, 1), Modifier.weight(1f))
                        }
                        Spacer(Modifier.height(8.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            StatTile("Tied", overall.tied.toString(), Modifier.weight(1f))
                            StatTile("Draw", overall.draw.toString(), Modifier.weight(1f))
                            StatTile("No result", overall.noResult.toString(), Modifier.weight(1f))
                            StatTile("Format", state.format ?: "All", Modifier.weight(1f))
                        }
                    }
                    val byFormat = team.record?.byFormat ?: emptyList()
                    if (byFormat.isNotEmpty()) {
                        Spacer(Modifier.height(10.dp))
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            byFormat.forEach { row ->
                                Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Text(text = row.format, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
                                    Text(
                                        text = "P ${row.played} · W ${row.won} · L ${row.lost} · ${dec(row.winPercentage, 1)}%",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                            }
                        }
                    }
                }
            }

            if (team.topRunScorers.isNotEmpty() || team.topWicketTakers.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Top contributors")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            if (team.topRunScorers.isNotEmpty()) {
                                Text(text = "Most runs", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                                team.topRunScorers.forEach { p ->
                                    Row(
                                        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                    ) {
                                        Text(text = p.player ?: "?", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
                                        Text(text = "${p.runs} runs (${p.innings} inn)", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurface)
                                    }
                                }
                            }
                            if (team.topWicketTakers.isNotEmpty()) {
                                Spacer(Modifier.height(8.dp))
                                Text(text = "Most wickets", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                                team.topWicketTakers.forEach { p ->
                                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                        Text(text = p.player ?: "?", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
                                        Text(text = "${p.wickets} wkts (${p.innings} inn)", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurface)
                                    }
                                }
                            }
                        }
                    }
                }
            }

            if (team.headToHead.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Head to head")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            team.headToHead.take(12).forEach { h ->
                                Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Text(text = h.opponent ?: "?", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                                    Text(text = "P ${h.played} · W ${h.won} · L ${h.lost}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                }
            }

            if (team.recentMatches.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp).padding(top = 8.dp)) {
                        SectionTitle("Recent matches")
                    }
                }
                items(team.recentMatches.size) { index ->
                    val match = team.recentMatches[index]
                    MatchCard(match = match, onClick = { onOpenMatch(match.id) })
                }
            }

            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Data coverage")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        KeyValueRow("Matches stored", (team.dataCoverage?.matches ?: 0).toString())
                        KeyValueRow("First match", formatDate(team.dataCoverage?.firstMatchDate))
                        KeyValueRow("Latest match", formatDate(team.dataCoverage?.lastMatchDate))
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = team.dataCoverage?.note
                                ?: "Counts cover only the stored data sources. Absence means not imported, not that the match never happened.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}
