package com.krikora.app.feature.player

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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.BattingTotals
import com.krikora.app.core.network.BowlingTotals
import com.krikora.app.core.network.FormatBatting
import com.krikora.app.core.network.PlayerProfile
import com.krikora.app.core.network.PlayerStats
import com.krikora.app.core.network.SplitRow
import com.krikora.app.core.prefs.FollowedPlayer
import com.krikora.app.core.prefs.UserPreferences
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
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
import com.krikora.app.ui.CountryLabel
import com.krikora.app.ui.PlayerAvatar
import com.krikora.app.ui.dec
import com.krikora.app.ui.flagEmoji
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class PlayerUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val format: String? = null,
    val splitIndex: Int = 0,
    val profile: PlayerProfile? = null,
    val stats: PlayerStats? = null,
    val statsLoading: Boolean = false,
    val following: Boolean = false,
)

class PlayerViewModel(
    private val repository: CricketRepository,
    private val preferences: UserPreferences,
    private val playerId: Int,
) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(PlayerUiState())
    val state = _state.asStateFlow()

    init {
        load(format = null)
        viewModelScope.launch {
            preferences.followedPlayers.collect { list ->
                _state.value = _state.value.copy(following = list.any { it.id == playerId })
            }
        }
    }

    fun load(format: String?) {
        _state.value = _state.value.copy(format = format, loading = _state.value.profile == null, statsLoading = true, error = null)
        viewModelScope.launch {
            try {
                val profile = repository.player(playerId)
                val stats = runCatching { repository.playerStats(playerId, format) }.getOrNull()
                _state.value = _state.value.copy(
                    loading = false,
                    statsLoading = false,
                    error = null,
                    profile = profile.data,
                    stats = stats?.data,
                    fromCache = profile.fromCache || (stats?.fromCache == true),
                    cachedAt = listOfNotNull(profile.cachedAt, stats?.cachedAt).minOrNull(),
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, statsLoading = false, error = e.userMessage())
            }
        }
    }

    fun setFormat(format: String?) {
        load(format)
    }

    fun setSplitIndex(index: Int) {
        _state.value = _state.value.copy(splitIndex = index)
    }

    fun toggleFollow() {
        val name = _state.value.profile?.name ?: return
        viewModelScope.launch {
            preferences.togglePlayer(FollowedPlayer(playerId, name))
        }
    }
}

@Composable
fun PlayerDetailScreen(viewModel: PlayerViewModel, onBack: () -> Unit, onOpenDna: (Int) -> Unit = {}) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val profile = state.profile
    val stats = state.stats

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = profile?.let { it.fullName?.takeIf { n -> n.isNotBlank() } ?: it.name } ?: "Player",
                subtitle = profile?.let { listOfNotNull(it.country?.let { c -> "${flagEmoji(c)} $c" }, "ID ${it.id}").joinToString(" · ") },
                onBack = onBack,
                trailing = {
                    if (profile != null) {
                        SelectablePill(
                            text = if (state.following) "Following" else "Follow",
                            selected = state.following,
                            onClick = { viewModel.toggleFollow() },
                        )
                    }
                },
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (profile != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SecondaryActionButton(text = "Player DNA profile", onClick = { onOpenDna(profile.id) })
                }
            }
        }
        if (state.loading) item { LoadingView("Loading player…") }
        if (!state.loading && state.error != null && profile == null) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load(state.format) }) }
        }

        if (profile != null) {
            item {
                KrikoraCard(modifier = Modifier.padding(horizontal = 16.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        PlayerAvatar(name = profile.fullName ?: profile.name, photoUrl = profile.photoUrl, size = 76.dp)
                        Spacer(Modifier.width(14.dp))
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = profile.fullName ?: profile.name,
                                style = MaterialTheme.typography.titleLarge,
                                color = MaterialTheme.colorScheme.onSurface,
                                fontWeight = FontWeight.Bold,
                            )
                            if (!profile.fullName.isNullOrBlank() && profile.fullName != profile.name) {
                                Text(
                                    text = "Scorecard name: ${profile.name}",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                            if (!profile.country.isNullOrBlank()) {
                                CountryLabel(profile.country, prefix = "Country:")
                            }
                            profile.dateOfBirth?.let {
                                Text(
                                    text = "Born ${formatDate(it)}",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    if (!profile.uniqueName.isNullOrBlank() && profile.uniqueName != profile.name) {
                        KeyValueRow("Full name", profile.uniqueName ?: "")
                    }
                    profile.battingStyle?.let { KeyValueRow("Batting style", it) }
                    profile.bowlingStyle?.let { KeyValueRow("Bowling style", it) }
                    profile.playingRole?.let { KeyValueRow("Role", it) }
                    profile.records?.highest_score?.let { hs ->
                        KeyValueRow("Highest score", "${hs.score ?: hs.runs ?: "—"}${if (hs.not_out == true) "*" else ""}" + (hs.date?.let { " · ${formatDate(it)}" } ?: ""))
                    }
                    profile.records?.best_bowling?.let { bb ->
                        KeyValueRow("Best bowling", "${bb.figures ?: "—"}" + (bb.date?.let { " · ${formatDate(it)}" } ?: ""))
                    }
                    if (profile.battingStyle == null && profile.bowlingStyle == null && profile.playingRole == null) {
                        Text(
                            text = "Batting style, bowling style and role are not in the data sources yet, so they are left empty.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    if (profile.fullName != null || profile.dateOfBirth != null || profile.photoUrl != null) {
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = "Name, country, date of birth and photo come from Wikidata (CC0). Empty fields mean the value is not in the source.",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    if (!profile.photoCredit.isNullOrBlank()) {
                        Spacer(Modifier.height(2.dp))
                        Text(
                            text = profile.photoCredit,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }

            if (profile.careerByFormat.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Career by format (all stored matches)")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            CareerRow("Format", "M", "Inn", "Runs", "Avg", "SR", "HS", "100s", "50s", "Wkts", "Econ", header = true)
                            profile.careerByFormat.forEach { format ->
                                val b = format.batting
                                val w = format.bowling
                                CareerRow(
                                    left = format.format,
                                    c1 = (b?.matches ?: w?.matches ?: 0).toString(),
                                    c2 = b?.innings?.toString() ?: "—",
                                    c3 = b?.runs?.toString() ?: "—",
                                    c4 = dec(b?.average, 2),
                                    c5 = dec(b?.strikeRate, 1),
                                    c6 = b?.let { "${it.highScore}" } ?: "—",
                                    c7 = b?.hundreds?.toString() ?: "—",
                                    c8 = b?.fifties?.toString() ?: "—",
                                    c9 = w?.wickets?.toString() ?: "—",
                                    c10 = dec(w?.economy, 2),
                                )
                            }
                            Spacer(Modifier.height(6.dp))
                            Text(
                                text = "Runs and wickets include every stored match in that format (internationals and, for T20, the IPL).",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }

            // ------------------------------------------- stats with filters
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp)) {
                    item { SelectablePill("All formats", state.format == null) { viewModel.setFormat(null) } }
                    item { SelectablePill("Test", state.format == "Test") { viewModel.setFormat("Test") } }
                    item { SelectablePill("ODI", state.format == "ODI") { viewModel.setFormat("ODI") } }
                    item { SelectablePill("T20", state.format == "T20") { viewModel.setFormat("T20") } }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    if (state.statsLoading) {
                        LoadingView("Loading statistics…")
                    } else if (stats != null) {
                        StatsBlock(stats, state.splitIndex) { viewModel.setSplitIndex(it) }
                    } else if (state.error != null) {
                        Text(text = "Statistics are not available right now (${state.error}).", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                }
            }

            if (profile.recentBatting.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Recent batting")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            profile.recentBatting.take(10).forEach { r ->
                                Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Column(modifier = Modifier.weight(1f)) {
                                        Text(text = "vs ${r.opponent ?: "?"}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.SemiBold)
                                        Text(text = "${formatDate(r.matchDate)} · ${r.matchType ?: ""}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    }
                                    Text(
                                        text = "${r.runs}${if (r.notOut) "*" else ""} (${r.balls})",
                                        style = MaterialTheme.typography.titleSmall,
                                        color = MaterialTheme.colorScheme.primary,
                                    )
                                }
                            }
                        }
                    }
                }
            }
            if (profile.recentBowling.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Recent bowling")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            profile.recentBowling.take(10).forEach { r ->
                                Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Column(modifier = Modifier.weight(1f)) {
                                        Text(text = "vs ${r.opponent ?: "?"}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.SemiBold)
                                        Text(text = "${formatDate(r.matchDate)} · ${r.matchType ?: ""}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    }
                                    Text(text = "${r.wickets}/${r.runsConceded} (${r.overs})", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
                                }
                            }
                        }
                    }
                }
            }

            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Data coverage")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        Text(
                            text = profile.dataCoverage?.note
                                ?: "Coverage comes only from the data sources KRIKORA holds. A missing match or competition means it has not been imported, not that it never happened.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        profile.dataCoverage?.let { c ->
                            if (c.matches != null) {
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    text = "${c.matches} matches stored · ${formatDate(c.firstMatchDate)} → ${formatDate(c.lastMatchDate)}",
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
}

@Composable
private fun CareerRow(
    left: String,
    c1: String, c2: String, c3: String, c4: String, c5: String,
    c6: String, c7: String, c8: String, c9: String, c10: String,
    header: Boolean = false,
) {
    val style = if (header) MaterialTheme.typography.labelSmall else MaterialTheme.typography.bodySmall
    val color = if (header) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
        Text(text = left, style = style, color = color, fontWeight = FontWeight.SemiBold, modifier = Modifier.width(44.dp))
        val widths = listOf(28, 28, 38, 40, 36, 30, 32, 32, 34, 42)
        listOf(c1, c2, c3, c4, c5, c6, c7, c8, c9, c10).forEachIndexed { i, value ->
            Text(text = value, style = style, color = color, textAlign = TextAlign.End, modifier = Modifier.width(widths[i].dp))
        }
    }
}

@Composable
private fun StatsBlock(stats: PlayerStats, splitIndex: Int, onSelectSplit: (Int) -> Unit) {
    val batting = stats.batting
    val bowling = stats.bowling
    if (batting == null && bowling == null || (batting?.innings == 0 && bowling?.innings == 0)) {
        KrikoraCard(padding = PaddingValues(12.dp)) {
            Text(text = "No stored innings in this filter scope.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        return
    }
    if (batting != null && batting.innings > 0) {
        SectionTitle("Batting${stats.player?.name?.let { " · ${it}" } ?: ""}")
        BattingTiles(batting)
        Spacer(Modifier.height(8.dp))
    }
    if (bowling != null && bowling.innings > 0) {
        SectionTitle("Bowling")
        BowlingTiles(bowling)
        Spacer(Modifier.height(8.dp))
    }
    val splitTitles = listOf("By format", "By opponent", "By venue", "By season", "By competition")
    val splits: List<SplitRow> = when (splitIndex) {
        0 -> stats.splits.format
        1 -> stats.splits.opponent
        2 -> stats.splits.venue
        3 -> stats.splits.season
        else -> stats.splits.competition
    }
    if (stats.splits.format.isNotEmpty() || splits.isNotEmpty()) {
        SectionTitle("Splits")
        LazyRow(contentPadding = PaddingValues(vertical = 4.dp)) {
            items(splitTitles.size) { index ->
                SelectablePill(splitTitles[index], splitIndex == index) { onSelectSplit(index) }
            }
        }
        Spacer(Modifier.height(4.dp))
        KrikoraCard(padding = PaddingValues(12.dp)) {
            if (splits.isEmpty()) {
                Text(text = "No splits in this category.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            } else {
                splits.forEach { row ->
                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(text = row.name, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.SemiBold)
                            val b = row.batting
                            val w = row.bowling
                            val parts = buildList {
                                if (b != null && b.innings > 0) {
                                    add("${b.runs} runs, avg ${dec(b.average)}, SR ${dec(b.strikeRate, 1)} (${b.innings} inn)")
                                }
                                if (w != null && w.innings > 0) {
                                    add("${w.wickets} wkts, econ ${dec(w.economy)} (${w.overs} ov)")
                                }
                            }
                            Text(text = if (parts.isEmpty()) "No batting or bowling" else parts.joinToString(" · "), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
    if (!stats.sampleNote.isNullOrBlank()) {
        Spacer(Modifier.height(8.dp))
        Text(text = stats.sampleNote ?: "", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun BattingTiles(b: BattingTotals) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StatTile("Innings", b.innings.toString(), Modifier.weight(1f))
            StatTile("Runs", b.runs.toString(), Modifier.weight(1f))
            StatTile("Average", dec(b.average), Modifier.weight(1f))
            StatTile("Strike rate", dec(b.strikeRate, 1), Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StatTile("Highest", "${b.highestScoreText ?: (b.highScore.toString() + if (b.highScoreNotOut == true) "*" else "")}", Modifier.weight(1f))
            StatTile("100s / 50s", "${b.hundreds} / ${b.fifties}", Modifier.weight(1f))
            StatTile("Fours", b.fours.toString(), Modifier.weight(1f))
            StatTile("Sixes", b.sixes.toString(), Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StatTile("Balls faced", b.ballsFaced.toString(), Modifier.weight(1f))
            StatTile("Not outs", b.notOuts.toString(), Modifier.weight(1f))
            StatTile("Ducks", b.ducks.toString(), Modifier.weight(1f))
            StatTile("Dot ball %", (dec(b.dotBallPercentage, 1)), Modifier.weight(1f))
        }
    }
}

@Composable
private fun BowlingTiles(b: BowlingTotals) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StatTile("Innings", b.innings.toString(), Modifier.weight(1f))
            StatTile("Wickets", b.wickets.toString(), Modifier.weight(1f))
            StatTile("Economy", dec(b.economy), Modifier.weight(1f))
            StatTile("Average", dec(b.average), Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StatTile("Overs", b.overs, Modifier.weight(1f))
            StatTile("Strike rate", dec(b.strikeRate, 1), Modifier.weight(1f))
            StatTile("Maidens", b.maidens.toString(), Modifier.weight(1f))
            StatTile("Best", b.bestBowling ?: "—", Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StatTile("Runs conceded", b.runsConceded.toString(), Modifier.weight(1f))
            StatTile("3W hauls", b.threeWicketHauls.toString(), Modifier.weight(1f))
            StatTile("5W hauls", b.fiveWicketHauls.toString(), Modifier.weight(1f))
            StatTile("Dot ball %", dec(b.dotBallPercentage, 1), Modifier.weight(1f))
        }
    }
}
