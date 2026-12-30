package com.krikora.app.feature.live

import androidx.compose.foundation.layout.Arrangement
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
import com.krikora.app.core.network.LiveFixturesResponse
import com.krikora.app.core.network.LiveMatch
import com.krikora.app.core.network.LiveMatchesResponse
import com.krikora.app.core.network.LiveRecentResponse
import com.krikora.app.core.network.LiveScoreRow
import com.krikora.app.core.network.LiveStatus
import com.krikora.app.core.network.LiveTeam
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LiveDisabledCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class LiveUiState(
    val loading: Boolean = true,
    val refreshing: Boolean = false,
    val error: String? = null,
    val status: LiveStatus? = null,
    val matches: LiveMatchesResponse? = null,
    val fixtures: LiveFixturesResponse? = null,
    val recent: LiveRecentResponse? = null,
)

class LiveViewModel(private val repository: CricketRepository) : androidx.lifecycle.ViewModel() {
    private val _state = MutableStateFlow(LiveUiState())
    val state = _state.asStateFlow()

    init { load() }

    fun load() {
        val current = _state.value
        _state.value = current.copy(loading = current.matches == null, refreshing = true, error = null)
        viewModelScope.launch {
            val status = runCatching { repository.liveStatus().data }.getOrNull()
            if (status != null && !status.liveScoringEnabled) {
                _state.value = LiveUiState(loading = false, refreshing = false, status = status)
                return@launch
            }
            try {
                val matches = repository.liveMatches()
                val fixtures = repository.liveFixtures(7)
                val recent = runCatching { repository.liveRecent(7) }.getOrNull()
                // A stale list already shows a note. Its error text is kept for
                // the logs but not shown as a red error banner above the list.
                val stale = matches.stale || fixtures.stale || recent?.stale == true
                _state.value = LiveUiState(
                    loading = false,
                    refreshing = false,
                    error = if (stale) null else (matches.error ?: fixtures.error),
                    status = status,
                    matches = matches,
                    fixtures = fixtures,
                    recent = recent,
                )
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                _state.value = current.copy(loading = false, refreshing = false, error = e.userMessage())
            }
        }
    }
}

@Composable
fun LiveScreen(viewModel: LiveViewModel, onBack: () -> Unit, onOpenMatch: (LiveMatch) -> Unit = {}) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val enabled = state.status?.liveScoringEnabled == true

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = "Live Scores",
                subtitle = state.matches?.providerName ?: state.fixtures?.providerName ?: "Live and upcoming matches",
                onBack = onBack,
            )
        }
        if (state.loading) item { LoadingView("Loading live scores…") }
        if (state.error != null) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        }
        if (!state.loading && state.status != null && !enabled) {
            item { LiveDisabledCard(state.status) }
        }
        if (enabled) {
            val liveNow = state.matches?.matches.orEmpty()
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Live now")
                    StaleNote(state.matches?.stale == true, state.matches?.note)
                    if (liveNow.isEmpty()) {
                        KrikoraCard(padding = PaddingValues(14.dp)) {
                            Text(
                                text = state.matches?.message ?: "No match is live right now. Upcoming matches are listed below.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }
            items(liveNow.size) { index -> LiveMatchCard(liveNow[index], onClick = { onOpenMatch(liveNow[index]) }) }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Upcoming · next 7 days")
                    StaleNote(state.fixtures?.stale == true, state.fixtures?.note)
                }
            }
            val upcoming = state.fixtures?.fixtures.orEmpty().filter { !it.isLive }
            if (upcoming.isEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        KrikoraCard(padding = PaddingValues(14.dp)) {
                            Text(
                                text = state.fixtures?.message ?: "No upcoming fixtures were returned for the next 7 days.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }
            items(upcoming.size) { index -> LiveMatchCard(upcoming[index], onClick = { onOpenMatch(upcoming[index]) }) }
            val recent = state.recent?.matches.orEmpty()
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Recent results · last 7 days")
                    StaleNote(state.recent?.stale == true, state.recent?.note)
                }
            }
            if (recent.isEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        KrikoraCard(padding = PaddingValues(14.dp)) {
                            Text(
                                text = state.recent?.message ?: "No recent results were returned for the last 7 days.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }
            items(recent.size) { index -> LiveMatchCard(recent[index], onClick = { onOpenMatch(recent[index]) }) }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp).padding(top = 6.dp)) {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
                        SecondaryActionButton(
                            text = if (state.refreshing) "Refreshing…" else "Refresh",
                            onClick = { if (!state.refreshing) viewModel.load() },
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        text = state.matches?.note ?: state.fixtures?.note ?: "",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun StaleNote(stale: Boolean, note: String?) {
    if (!stale || note.isNullOrBlank()) return
    Spacer(Modifier.height(4.dp))
    Text(
        text = note,
        style = MaterialTheme.typography.labelSmall,
        color = MaterialTheme.colorScheme.primary,
    )
    Spacer(Modifier.height(4.dp))
}

@Composable
private fun LiveMatchCard(match: LiveMatch, onClick: () -> Unit = {}) {
    KrikoraCard(
        modifier = Modifier.padding(horizontal = 16.dp, vertical = 5.dp),
        onClick = onClick.takeIf { match.sourceId != null },
        padding = PaddingValues(14.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (match.isLive) {
                Pill(
                    text = "LIVE",
                    background = MaterialTheme.colorScheme.tertiary,
                    foreground = MaterialTheme.colorScheme.onTertiary,
                )
            } else {
                Pill(text = statusLabel(match.status).uppercase())
            }
            Spacer(Modifier.width(6.dp))
            match.format?.takeIf { it.isNotBlank() }?.let { Pill(text = it) }
            Spacer(Modifier.weight(1f))
            Text(
                text = dateTimeText(match.startingAt),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        val league = match.league?.name
        if (!league.isNullOrBlank()) {
            Spacer(Modifier.height(8.dp))
            Text(text = league, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Spacer(Modifier.height(8.dp))
        TeamScoreLine(match.homeTeam, match.scores)
        Spacer(Modifier.height(8.dp))
        TeamScoreLine(match.awayTeam, match.scores)
        val note = match.note
        if (!note.isNullOrBlank()) {
            Spacer(Modifier.height(8.dp))
            Text(
                text = note,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.primary,
                fontWeight = FontWeight.SemiBold,
            )
        }
        val venueLine = listOfNotNull(match.venue?.name, match.venue?.city, match.venue?.country)
            .filter { it.isNotBlank() }
            .joinToString(", ")
        val statusLine = listOfNotNull(
            if (!match.isLive && statusLabel(match.status).isNotBlank()) statusLabel(match.status) else null,
            venueLine.takeIf { it.isNotBlank() },
        ).joinToString(" · ")
        if (statusLine.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(text = statusLine, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun TeamScoreLine(team: LiveTeam?, scores: List<LiveScoreRow>) {
    val name = team?.name ?: "Team"
    val rows = scores.filter { row ->
        (team?.id != null && row.teamId == team.id) ||
            (!row.team.isNullOrBlank() && row.team == team?.name)
    }
    Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(
            text = name,
            style = MaterialTheme.typography.titleSmall,
            color = MaterialTheme.colorScheme.onSurface,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.weight(1f),
        )
        if (rows.isNotEmpty()) {
            Spacer(Modifier.width(8.dp))
            Text(
                text = rows.joinToString("  ") { scoreText(it) },
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.primary,
                fontWeight = FontWeight.Bold,
            )
        }
    }
}

private fun scoreText(row: LiveScoreRow): String {
    val runs = row.runs ?: return ""
    val wickets = row.wickets
    val overs = row.overs
    val main = if (wickets != null) "$runs/$wickets" else "$runs"
    return if (overs != null) "$main (${oversText(overs)} ov)" else main
}

private fun oversText(value: Double): String =
    if (value == value.toLong().toDouble()) value.toLong().toString() else value.toString()

private fun statusLabel(status: String?): String = when (status?.trim()?.lowercase()) {
    null, "" -> ""
    "ns" -> "Not started"
    "finished" -> "Finished"
    else -> status?.trim() ?: ""
}

private fun dateTimeText(iso: String?): String {
    if (iso.isNullOrBlank()) return "—"
    val date = formatDate(iso)
    val time = if (iso.length >= 16 && iso.contains('T')) iso.substring(11, 16) + " UTC" else ""
    return listOf(date, time).filter { it.isNotBlank() }.joinToString(" · ")
}
