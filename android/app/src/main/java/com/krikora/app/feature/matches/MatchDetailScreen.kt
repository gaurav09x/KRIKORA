package com.krikora.app.feature.matches

import androidx.compose.foundation.Canvas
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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.DeliveryDto
import com.krikora.app.core.network.InningsDetail
import com.krikora.app.core.network.MatchDetail
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.InitialsAvatar
import com.krikora.app.ui.components.KeyValueRow
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.components.StatTile
import com.krikora.app.ui.dec
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.genderLabel
import com.krikora.app.ui.matchTypeLabel
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class MatchDetailUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val match: MatchDetail? = null,
    val selectedInnings: Int = 0,
    val deliveries: List<DeliveryDto>? = null,
    val deliveriesLoading: Boolean = false,
    val deliveriesError: String? = null,
)

class MatchDetailViewModel(private val repository: CricketRepository, private val matchId: Int) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(MatchDetailUiState())
    val state = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        _state.value = _state.value.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                val result = repository.match(matchId)
                _state.value = _state.value.copy(
                    loading = false,
                    error = null,
                    match = result.data,
                    fromCache = result.fromCache,
                    cachedAt = result.cachedAt,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }

    fun selectInnings(index: Int) {
        _state.value = _state.value.copy(selectedInnings = index)
    }

    fun loadDeliveries() {
        if (_state.value.deliveriesLoading) return
        _state.value = _state.value.copy(deliveriesLoading = true, deliveriesError = null)
        viewModelScope.launch {
            try {
                val deliveries = repository.matchDeliveries(matchId)
                _state.value = _state.value.copy(deliveries = deliveries, deliveriesLoading = false, deliveriesError = null)
            } catch (e: Exception) {
                _state.value = _state.value.copy(deliveriesLoading = false, deliveriesError = e.userMessage())
            }
        }
    }
}

@Composable
fun MatchDetailScreen(viewModel: MatchDetailViewModel, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val match = state.match

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = match?.let { m -> m.teams.joinToString(" vs ") { it.name ?: "?" } } ?: "Match centre",
                subtitle = match?.let { m ->
                    listOfNotNull(m.matchType?.let { matchTypeLabel(it) }, genderLabel(m.gender), m.venue?.name, formatDate(m.matchDate)).joinToString(" · ")
                },
                onBack = onBack,
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }

        if (state.loading) {
            item { LoadingView("Loading scorecard…") }
        }
        if (!state.loading && state.error != null && match == null) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        }

        if (match != null) {
            // ------------------------------------------------ summary card
            item {
                KrikoraCard(modifier = Modifier.padding(horizontal = 16.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Pill(text = matchTypeLabel(match.matchType), background = MaterialTheme.colorScheme.primaryContainer, foreground = MaterialTheme.colorScheme.onPrimaryContainer)
                        Spacer(Modifier.width(6.dp))
                        Pill(text = genderLabel(match.gender))
                        if (match.gender == "female") Spacer(Modifier.width(6.dp))
                        if (match.gender == "female") Pill(text = "WOMEN'S MATCH", background = MaterialTheme.colorScheme.secondaryContainer, foreground = MaterialTheme.colorScheme.onSecondaryContainer)
                        Spacer(Modifier.weight(1f))
                        Pill(text = match.recordType?.replace('_', ' ') ?: "OFFICIAL")
                    }
                    Spacer(Modifier.height(12.dp))
                    val teamA = match.teams.getOrNull(0)
                    val teamB = match.teams.getOrNull(1)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        InitialsAvatar(teamA?.name ?: "?")
                        Spacer(Modifier.width(10.dp))
                        Text(text = teamA?.name ?: "Team 1", style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
                        Text(
                            text = match.innings.filter { !it.isSuperOver }.firstOrNull { it.battingTeam?.id == teamA?.id }?.let { "${it.totalRuns}/${it.totalWickets} (${it.overs})" } ?: "—",
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        InitialsAvatar(teamB?.name ?: "?")
                        Spacer(Modifier.width(10.dp))
                        Text(text = teamB?.name ?: "Team 2", style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
                        Text(
                            text = match.innings.filter { !it.isSuperOver }.firstOrNull { it.battingTeam?.id == teamB?.id }?.let { "${it.totalRuns}/${it.totalWickets} (${it.overs})" } ?: "—",
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                    if (!match.outcome?.text.isNullOrBlank()) {
                        Spacer(Modifier.height(12.dp))
                        Text(text = match.outcome?.text ?: "", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
                    }
                    Spacer(Modifier.height(8.dp))
                    match.toss?.let { toss ->
                        val tossText = when {
                            toss.uncontested -> "Toss not contested"
                            toss.winner != null -> "${toss.winner} won the toss and chose to ${toss.decision ?: "bat"}"
                            else -> null
                        }
                        if (tossText != null) Text(text = tossText, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (match.playerOfMatch.isNotEmpty()) {
                        val names = match.playerOfMatch.joinToString(", ") { it.name ?: "?" }
                        Spacer(Modifier.height(4.dp))
                        Text(text = "Player of the match: $names", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }

            // ------------------------------------------------ innings selector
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
                item { InningsBlock(innings) }
                item {
                    ManhattanSection(
                        state = state,
                        innings = innings,
                        onLoad = { viewModel.loadDeliveries() },
                    )
                }
            }

            // ------------------------------------------------ match statistics
            match.matchStatistics?.let { stats ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Match statistics")
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            StatTile("Fours", stats.fours.toString(), Modifier.weight(1f))
                            StatTile("Sixes", stats.sixes.toString(), Modifier.weight(1f))
                            StatTile("Extras", stats.extras.toString(), Modifier.weight(1f))
                        }
                    }
                }
            }

            // ------------------------------------------------ match info
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Match information")
                    KrikoraCard {
                        KeyValueRow("Competition", match.competition?.name ?: "—")
                        KeyValueRow("Season", match.season ?: "—")
                        if (match.eventStage != null || match.eventMatchNumber != null) {
                            KeyValueRow("Stage", (match.eventStage ?: "Match") + (match.eventMatchNumber?.let { " #$it" } ?: ""))
                        }
                        KeyValueRow("Date", formatDate(match.matchDate))
                        KeyValueRow("Venue", listOfNotNull(match.venue?.name, match.venue?.city).joinToString(", ").ifBlank { "—" })
                        if (match.officials.isNotEmpty()) {
                            match.officials.forEach { (role, names) ->
                                KeyValueRow(role.replaceFirstChar { it.uppercase() }, names.joinToString(", "))
                            }
                        }
                    }
                }
            }

            // ------------------------------------------------ data provenance
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Data and provenance")
                    KrikoraCard {
                        val data = match.data
                        KeyValueRow("Source", data?.source?.name ?: "—")
                        KeyValueRow("Match ID at source", data?.sourceMatchId ?: match.sourceMatchId ?: "—")
                        KeyValueRow("Licence", data?.source?.license ?: "—")
                        KeyValueRow("Ball-by-ball", if (data?.hasBallByBall == true) "Available" else "Not available")
                        KeyValueRow("Completeness", data?.dataCompleteness?.replace('_', ' ') ?: "—")
                        KeyValueRow("Verification", data?.verificationStatus?.replace('_', ' ') ?: "—")
                        KeyValueRow("Imported", formatDate(data?.importedAt))
                        if (!data?.source?.attribution.isNullOrBlank()) {
                            Spacer(Modifier.height(6.dp))
                            Text(text = data?.source?.attribution ?: "", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        if (!data?.limitations.isNullOrBlank()) {
                            Spacer(Modifier.height(6.dp))
                            Text(text = data?.limitations ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun InningsBlock(innings: InningsDetail) {
    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(text = "${innings.battingTeam?.name ?: "Innings"} — ${innings.totalRuns}/${innings.totalWickets}", style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.onBackground, modifier = Modifier.weight(1f))
            Text(text = "${innings.overs} overs · RR ${dec(innings.runRate)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (innings.declared) {
            Text(text = "Declared", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.tertiary)
        }
        if (innings.target != null) {
            Text(text = "Target ${innings.target}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary)
        }

        SectionTitle("Batting")
        KrikoraCard(padding = PaddingValues(horizontal = 10.dp, vertical = 8.dp)) {
            ScorecardRow(left = "Batter", c1 = "R", c2 = "B", c3 = "4s", c4 = "6s", c5 = "SR", header = true)
            innings.batting.filter { it.batted }.forEach { line ->
                ScorecardRow(
                    left = line.player + if (line.notOut) " *" else "",
                    c1 = line.runs.toString(),
                    c2 = line.balls.toString(),
                    c3 = line.fours.toString(),
                    c4 = line.sixes.toString(),
                    c5 = dec(line.strikeRate, 1),
                )
                if (line.dismissalKind != null && !line.notOut) {
                    val how = listOfNotNull(line.dismissalKind.replace('_', ' '), line.bowler, line.fielders.takeIf { it.isNotEmpty() }?.joinToString(", ")).joinToString(" · ")
                    Text(text = how, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(bottom = 6.dp))
                }
            }
            val extras = innings.extras
            val extrasTotal = extras.values.sum()
            if (extras.isNotEmpty()) {
                val extrasText = extras.entries.joinToString(", ") { (key, value) -> "$key $value" }
                Text(
                    text = "Extras $extrasTotal ($extrasText)",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.padding(vertical = 4.dp),
                )
            }
            Text(
                text = "Total ${innings.totalRuns}/${innings.totalWickets} (${innings.overs} overs)",
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.padding(vertical = 4.dp),
            )
        }

        if (innings.fallOfWickets.isNotEmpty()) {
            SectionTitle("Fall of wickets")
            KrikoraCard(padding = PaddingValues(12.dp)) {
                Text(
                    text = innings.fallOfWickets.joinToString(" · ") { "${it.wicket}-${it.score} (${it.playerOut ?: "?"}, ${it.over})" },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurface,
                )
            }
        }

        if (innings.partnerships.isNotEmpty()) {
            SectionTitle("Partnerships")
            KrikoraCard(padding = PaddingValues(12.dp)) {
                innings.partnerships.forEach { p ->
                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
                        Text(
                            text = "Wicket ${p.wicket}: ${p.batter1 ?: "?"} & ${p.batter2 ?: "?"}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier.weight(1f),
                        )
                        Text(
                            text = "${p.runs} runs (${p.balls} balls)" + if (p.unbroken) " *" else "",
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                }
            }
        }

        SectionTitle("Bowling")
        KrikoraCard(padding = PaddingValues(horizontal = 10.dp, vertical = 8.dp)) {
            BowlingRow(left = "Bowler", c1 = "O", c2 = "M", c3 = "R", c4 = "W", c5 = "Econ", header = true)
            innings.bowling.forEach { line ->
                BowlingRow(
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
private fun ScorecardRow(left: String, c1: String, c2: String, c3: String, c4: String, c5: String, header: Boolean = false) {
    val style = if (header) MaterialTheme.typography.labelSmall else MaterialTheme.typography.bodyMedium
    val color = if (header) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp), verticalAlignment = Alignment.Top) {
        Text(text = left, style = style, color = if (header) color else color, fontWeight = if (header) FontWeight.Medium else FontWeight.SemiBold, modifier = Modifier.weight(1f))
        Text(text = c1, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(34.dp))
        Text(text = c2, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(34.dp))
        Text(text = c3, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(30.dp))
        Text(text = c4, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(30.dp))
        Text(text = c5, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(46.dp))
    }
}

@Composable
private fun BowlingRow(left: String, c1: String, c2: String, c3: String, c4: String, c5: String, header: Boolean = false) {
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

@Composable
private fun ManhattanSection(state: MatchDetailUiState, innings: InningsDetail, onLoad: () -> Unit) {
    val deliveries = state.deliveries
    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
        SectionTitle("Runs per over (Manhattan)")
        KrikoraCard {
            if (deliveries == null) {
                Text(
                    text = if (state.deliveriesError != null) "Could not load the ball-by-ball data: ${state.deliveriesError}" else "Ball-by-ball timeline is loaded on request because it is large.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(10.dp))
                SecondaryActionButton(
                    text = if (state.deliveriesLoading) "Loading…" else "Load Manhattan chart",
                    onClick = { if (!state.deliveriesLoading) onLoad() },
                )
            } else {
                val overRuns = overRunsForInnings(deliveries, innings.inningsNumber)
                if (overRuns.isEmpty()) {
                    Text(text = "No ball-by-ball deliveries stored for this innings.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else {
                    ManhattanChart(overRuns)
                }
            }
        }
    }
}

private fun overRunsForInnings(deliveries: List<DeliveryDto>, inningsNumber: Int): Map<Int, Int> {
    val result = sortedMapOf<Int, Int>()
    deliveries.filter { it.inningsNumber == inningsNumber }.forEach { d ->
        val runs = d.batterRuns + d.extras.values.sum()
        result[d.over] = (result[d.over] ?: 0) + runs
    }
    return result
}

@Composable
private fun ManhattanChart(overRuns: Map<Int, Int>) {
    val barColor = MaterialTheme.colorScheme.primary
    val baseColor = MaterialTheme.colorScheme.outline
    val maxRuns = (overRuns.values.maxOrNull() ?: 1).coerceAtLeast(1)
    Column {
        Canvas(modifier = Modifier.fillMaxWidth().height(150.dp)) {
            val count = overRuns.size.coerceAtLeast(1)
            val gap = 2.dp.toPx()
            val barWidth = ((size.width - gap * (count - 1)) / count).coerceAtLeast(1f)
            val usableHeight = size.height - 6f
            var index = 0
            overRuns.values.forEach { runs ->
                val barHeight = (runs.toFloat() / maxRuns.toFloat()) * usableHeight
                drawRect(
                    color = barColor,
                    topLeft = Offset(index * (barWidth + gap), size.height - barHeight),
                    size = Size(barWidth, barHeight.coerceAtLeast(if (runs > 0) 2f else 0f)),
                )
                index += 1
            }
            drawLine(color = baseColor, start = Offset(0f, size.height), end = Offset(size.width, size.height), strokeWidth = 2f)
        }
        Row(modifier = Modifier.fillMaxWidth().padding(top = 4.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            val overs = overRuns.keys.toList()
            Text(text = "Ov ${(overs.firstOrNull() ?: 0) + 1}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(text = "Max $maxRuns runs", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(text = "Ov ${(overs.lastOrNull() ?: 0) + 1}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}
