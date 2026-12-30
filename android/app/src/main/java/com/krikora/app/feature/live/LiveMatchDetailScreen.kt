package com.krikora.app.feature.live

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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.InningsDetail
import com.krikora.app.core.network.MatchDetail
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.InitialsAvatar
import com.krikora.app.ui.components.KeyValueRow
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.dec
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.matchTypeLabel
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class LiveMatchDetailUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val message: String? = null,
    val providerName: String? = null,
    val match: MatchDetail? = null,
    val selectedInnings: Int = 0,
    val stale: Boolean = false,
    val note: String? = null,
)

class LiveMatchDetailViewModel(private val repository: CricketRepository, private val sourceId: String) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(LiveMatchDetailUiState())
    val state = _state.asStateFlow()

    init { load() }

    fun load() {
        _state.value = _state.value.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                val res = repository.liveMatchDetail(sourceId)
                _state.value = _state.value.copy(
                    loading = false,
                    error = res.error,
                    message = res.message,
                    providerName = res.providerName,
                    match = res.match,
                    selectedInnings = 0,
                    stale = res.stale,
                    note = res.note,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }

    fun selectInnings(index: Int) {
        _state.value = _state.value.copy(selectedInnings = index)
    }
}

@Composable
fun LiveMatchDetailScreen(viewModel: LiveMatchDetailViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val match = state.match

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = match?.teams?.joinToString(" vs ") { it.name ?: "?" } ?: "Live scorecard",
                subtitle = listOfNotNull(
                    state.providerName,
                    match?.matchType?.let { matchTypeLabel(it) },
                    match?.venue?.name,
                    match?.matchDate?.let { formatDate(it) },
                ).joinToString(" · "),
                onBack = onBack,
            )
        }

        if (state.loading) item { LoadingView("Loading scorecard…") }
        if (!state.loading && match == null) {
            item {
                ErrorView(
                    message = state.error ?: state.message ?: "No scorecard is available for this match.",
                    onRetry = { viewModel.load() },
                )
            }
        }

        if (match != null) {
            // A stale scorecard already shows a note. Its error text is not
            // shown as a red banner.
            if (state.stale && !state.note.isNullOrBlank()) {
                item {
                    Text(
                        text = state.note ?: "",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp),
                    )
                }
            }
            item {
                KrikoraCard(modifier = Modifier.padding(horizontal = 16.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (match.recordType == "live") {
                            Pill(
                                text = "LIVE",
                                background = MaterialTheme.colorScheme.tertiary,
                                foreground = MaterialTheme.colorScheme.onTertiary,
                            )
                            Spacer(Modifier.width(6.dp))
                        }
                        match.matchType?.let {
                            Pill(
                                text = matchTypeLabel(it),
                                background = MaterialTheme.colorScheme.primaryContainer,
                                foreground = MaterialTheme.colorScheme.onPrimaryContainer,
                            )
                        }
                        Spacer(Modifier.weight(1f))
                        Pill(text = "PROVIDER DATA")
                    }
                    Spacer(Modifier.height(12.dp))
                    val teamA = match.teams.getOrNull(0)
                    val teamB = match.teams.getOrNull(1)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        InitialsAvatar(teamA?.name ?: "?")
                        Spacer(Modifier.width(10.dp))
                        Text(
                            text = teamA?.name ?: "Team 1",
                            style = MaterialTheme.typography.titleLarge,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier.weight(1f),
                        )
                        Text(
                            text = match.innings.filter { !it.isSuperOver }.firstOrNull { it.battingTeam?.name == teamA?.name }?.let { "${it.totalRuns}/${it.totalWickets} (${it.overs})" } ?: "—",
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        InitialsAvatar(teamB?.name ?: "?")
                        Spacer(Modifier.width(10.dp))
                        Text(
                            text = teamB?.name ?: "Team 2",
                            style = MaterialTheme.typography.titleLarge,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier.weight(1f),
                        )
                        Text(
                            text = match.innings.filter { !it.isSuperOver }.firstOrNull { it.battingTeam?.name == teamB?.name }?.let { "${it.totalRuns}/${it.totalWickets} (${it.overs})" } ?: "—",
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                    if (!match.outcome?.text.isNullOrBlank()) {
                        Spacer(Modifier.height(12.dp))
                        Text(
                            text = match.outcome?.text ?: "",
                            style = MaterialTheme.typography.titleSmall,
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    match.toss?.let { toss ->
                        val tossText = when {
                            toss.uncontested -> "Toss not contested"
                            toss.winner != null -> "${toss.winner} won the toss and chose to ${toss.decision ?: "bat"}"
                            else -> null
                        }
                        if (tossText != null) {
                            Text(
                                text = tossText,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }

            if (match.innings.isNotEmpty()) {
                item {
                    LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp)) {
                        items(match.innings.size) { index ->
                            val inn = match.innings[index]
                            SelectablePill(
                                text = "${inn.battingTeam?.name ?: "Innings ${inn.inningsNumber}"} ${inn.totalRuns}/${inn.totalWickets}" + if (inn.isSuperOver) " (Super Over)" else "",
                                selected = state.selectedInnings == index,
                            ) { viewModel.selectInnings(index) }
                        }
                    }
                }
                val innings = match.innings.getOrNull(state.selectedInnings) ?: match.innings.first()
                item { LiveInningsBlock(innings) }
            } else {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Scorecard")
                        KrikoraCard(padding = PaddingValues(14.dp)) {
                            Text(
                                text = "The provider has not sent a scorecard for this match yet. Check again after play starts.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }

            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Match information")
                    KrikoraCard {
                        KeyValueRow("Competition", match.eventName ?: match.competition?.name ?: "—")
                        KeyValueRow("Date", formatDate(match.matchDate))
                        KeyValueRow("Venue", match.venue?.name ?: "—")
                        KeyValueRow("Source", match.data?.source?.name ?: state.providerName ?: "—")
                        KeyValueRow("Match ID at source", match.data?.sourceMatchId ?: match.sourceMatchId ?: "—")
                        if (!match.data?.limitations.isNullOrBlank()) {
                            Spacer(Modifier.height(6.dp))
                            Text(
                                text = match.data?.limitations ?: "",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun LiveInningsBlock(innings: InningsDetail) {
    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = "${innings.battingTeam?.name ?: "Innings"} — ${innings.totalRuns}/${innings.totalWickets}",
                style = MaterialTheme.typography.titleLarge,
                color = MaterialTheme.colorScheme.onBackground,
                modifier = Modifier.weight(1f),
            )
            Text(
                text = "${innings.overs} overs · RR ${dec(innings.runRate)}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        SectionTitle("Batting")
        KrikoraCard(padding = PaddingValues(horizontal = 10.dp, vertical = 8.dp)) {
            LiveScoreRow(left = "Batter", c1 = "R", c2 = "B", c3 = "4s", c4 = "6s", c5 = "SR", header = true)
            innings.batting.filter { it.batted }.forEach { line ->
                LiveScoreRow(
                    left = line.player + if (line.notOut) " *" else "",
                    c1 = line.runs.toString(),
                    c2 = line.balls.toString(),
                    c3 = line.fours.toString(),
                    c4 = line.sixes.toString(),
                    c5 = dec(line.strikeRate, 1),
                )
                if (!line.notOut && !line.dismissalKind.isNullOrBlank()) {
                    Text(
                        text = line.dismissalKind,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(bottom = 6.dp),
                    )
                }
            }
            Text(
                text = "Total ${innings.totalRuns}/${innings.totalWickets} (${innings.overs} overs)",
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.padding(vertical = 4.dp),
            )
        }

        SectionTitle("Bowling")
        KrikoraCard(padding = PaddingValues(horizontal = 10.dp, vertical = 8.dp)) {
            LiveBowlRow(left = "Bowler", c1 = "O", c2 = "M", c3 = "R", c4 = "W", c5 = "Econ", header = true)
            innings.bowling.forEach { line ->
                LiveBowlRow(
                    left = line.player,
                    c1 = line.overs,
                    c2 = line.maidens.toString(),
                    c3 = line.runsConceded.toString(),
                    c4 = line.wickets.toString(),
                    c5 = dec(line.economy),
                )
            }
        }
    }
}

@Composable
private fun LiveScoreRow(left: String, c1: String, c2: String, c3: String, c4: String, c5: String, header: Boolean = false) {
    val style = if (header) MaterialTheme.typography.labelSmall else MaterialTheme.typography.bodyMedium
    val color = if (header) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp), verticalAlignment = Alignment.Top) {
        Text(text = left, style = style, color = color, fontWeight = if (header) FontWeight.Medium else FontWeight.SemiBold, modifier = Modifier.weight(1f))
        Text(text = c1, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(34.dp))
        Text(text = c2, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(34.dp))
        Text(text = c3, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(30.dp))
        Text(text = c4, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(30.dp))
        Text(text = c5, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(46.dp))
    }
}

@Composable
private fun LiveBowlRow(left: String, c1: String, c2: String, c3: String, c4: String, c5: String, header: Boolean = false) {
    val style = if (header) MaterialTheme.typography.labelSmall else MaterialTheme.typography.bodyMedium
    val color = if (header) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp), verticalAlignment = Alignment.Top) {
        Text(text = left, style = style, color = color, fontWeight = if (header) FontWeight.Medium else FontWeight.SemiBold, modifier = Modifier.weight(1f))
        Text(text = c1, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(40.dp))
        Text(text = c2, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(28.dp))
        Text(text = c3, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(34.dp))
        Text(text = c4, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(28.dp))
        Text(text = c5, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(46.dp))
    }
}
