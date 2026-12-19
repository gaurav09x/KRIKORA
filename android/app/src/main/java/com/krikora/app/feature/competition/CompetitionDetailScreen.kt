package com.krikora.app.feature.competition

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.R
import com.krikora.app.core.network.CompetitionDetail
import com.krikora.app.core.network.Standings
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KeyValueRow
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.IconBadge
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.dec
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class CompetitionUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val competition: CompetitionDetail? = null,
    val selectedSeason: String? = null,
    val standingsLoading: Boolean = false,
    val standingsError: String? = null,
    val standings: Standings? = null,
)

class CompetitionViewModel(private val repository: CricketRepository, private val competitionId: Int) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(CompetitionUiState())
    val state = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        _state.value = _state.value.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                val result = repository.competition(competitionId)
                val latestSeason = result.data.seasons.lastOrNull()?.season
                _state.value = _state.value.copy(
                    loading = false,
                    error = null,
                    competition = result.data,
                    fromCache = result.fromCache,
                    cachedAt = result.cachedAt,
                    selectedSeason = latestSeason,
                )
                if (latestSeason != null) loadStandings(latestSeason)
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }

    fun selectSeason(season: String) {
        _state.value = _state.value.copy(selectedSeason = season)
        loadStandings(season)
    }

    fun loadStandings(season: String) {
        _state.value = _state.value.copy(standingsLoading = true, standings = null, standingsError = null)
        viewModelScope.launch {
            try {
                val result = repository.standings(competitionId, season)
                if (_state.value.selectedSeason == season) {
                    _state.value = _state.value.copy(standingsLoading = false, standings = result.data, standingsError = null)
                }
            } catch (e: Exception) {
                if (_state.value.selectedSeason == season) {
                    _state.value = _state.value.copy(standingsLoading = false, standingsError = e.userMessage())
                }
            }
        }
    }
}

@Composable
fun CompetitionDetailScreen(viewModel: CompetitionViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val comp = state.competition

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = comp?.name ?: "Competition",
                subtitle = comp?.let { listOfNotNull(it.competitionType?.replaceFirstChar { c -> c.uppercase() }, it.matchTypes.joinToString("/"), it.gender).joinToString(" · ") },
                onBack = onBack,
                trailing = { IconBadge(painterResource(R.drawable.ic_trophy), size = 42.dp) },
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading) item { LoadingView("Loading competition…") }
        if (!state.loading && state.error != null && comp == null) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        }
        if (comp != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        KeyValueRow("Matches stored", comp.totalMatches.toString())
                        KeyValueRow("Seasons", comp.seasons.size.toString())
                        KeyValueRow("First match", formatDate(comp.firstMatch))
                        KeyValueRow("Latest match", formatDate(comp.latestMatch))
                        if (!comp.note.isNullOrBlank()) {
                            Spacer(Modifier.height(6.dp))
                            Text(text = comp.note ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
            if (comp.seasons.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Seasons")
                    }
                }
                item {
                    LazyRow(contentPadding = PaddingValues(horizontal = 16.dp)) {
                        items(comp.seasons.size) { index ->
                            val s = comp.seasons[index]
                            SelectablePill(text = s.season, selected = state.selectedSeason == s.season) { viewModel.selectSeason(s.season) }
                        }
                    }
                }
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Standings · ${state.selectedSeason ?: ""}")
                        if (state.standingsLoading) {
                            LoadingView("Loading standings…")
                        } else if (state.standingsError != null) {
                            KrikoraCard(padding = PaddingValues(12.dp)) {
                                Text(text = "Standings are not available right now (${state.standingsError}).", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Spacer(Modifier.height(8.dp))
                                SecondaryActionButton(text = "Try again", onClick = { state.selectedSeason?.let { viewModel.loadStandings(it) } })
                            }
                        } else {
                            val standings = state.standings
                            if (standings == null) {
                                // nothing yet
                            } else if (!standings.available) {
                                KrikoraCard(padding = PaddingValues(12.dp)) {
                                    Text(
                                        text = standings.reason ?: "A points table is not produced for this competition format.",
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                            } else {
                                KrikoraCard(padding = PaddingValues(10.dp)) {
                                    StandingsRow("#", "Team", "P", "W", "L", "Pts", "NRR", header = true)
                                    standings.standings.forEach { row ->
                                        StandingsRow(
                                            position = row.position.toString(),
                                            team = row.team,
                                            p = row.played.toString(),
                                            w = row.won.toString(),
                                            l = row.lost.toString(),
                                            pts = row.points.toString(),
                                            nrr = dec(row.netRunRate, 3),
                                        )
                                    }
                                    if (standings.notes.isNotEmpty()) {
                                        Spacer(Modifier.height(8.dp))
                                        standings.notes.forEach { note ->
                                            Text(text = "· $note", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp).padding(top = 12.dp)) {
                    SectionTitle("Season list")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        comp.seasons.reversed().forEach { s ->
                            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text(text = s.season, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.SemiBold, modifier = Modifier.width(72.dp))
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(text = "${s.matches} matches", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text(text = "${formatDate(s.startDate)} → ${formatDate(s.endDate)}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun StandingsRow(
    position: String,
    team: String,
    p: String,
    w: String,
    l: String,
    pts: String,
    nrr: String,
    header: Boolean = false,
) {
    val style = if (header) MaterialTheme.typography.labelSmall else MaterialTheme.typography.bodySmall
    val color = if (header) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(text = position, style = style, color = color, modifier = Modifier.width(22.dp))
        Text(text = team, style = style, color = color, fontWeight = if (header) FontWeight.Medium else FontWeight.SemiBold, modifier = Modifier.weight(1f))
        Text(text = p, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(24.dp))
        Text(text = w, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(24.dp))
        Text(text = l, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(24.dp))
        Text(text = pts, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(34.dp))
        Text(text = nrr, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(52.dp))
    }
}
