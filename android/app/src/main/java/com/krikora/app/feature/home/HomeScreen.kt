package com.krikora.app.feature.home

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.scrollBy
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.R
import com.krikora.app.core.AppConfig
import com.krikora.app.core.network.CoverageSummary
import com.krikora.app.core.network.Freshness
import com.krikora.app.core.network.LiveMatch
import com.krikora.app.core.network.LiveScoreRow
import com.krikora.app.core.network.LiveStatus
import com.krikora.app.core.network.LiveTeam
import com.krikora.app.core.network.MatchSummary
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.IconBadge
import com.krikora.app.ui.components.EmptyView
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.FreshnessCard
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LiveDisabledCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.MatchCard
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.util.Locale

data class HomeUiState(
    val loading: Boolean = true,
    val refreshing: Boolean = false,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val freshness: Freshness? = null,
    val coverage: CoverageSummary? = null,
    val live: LiveStatus? = null,
    val category: String? = null,
    val matches: List<MatchSummary> = emptyList(),
    val liveMatches: List<LiveMatch> = emptyList(),
    val upcoming: List<LiveMatch> = emptyList(),
    val recent: List<LiveMatch> = emptyList(),
    val liveProvider: String? = null,
    val liveNote: String? = null,
    val liveError: String? = null,
    val liveFilter: String? = null,
    val liveShowAll: Boolean = false,
    val upcomingFilter: String? = null,
    val upcomingShowAll: Boolean = false,
    val recentFilter: String? = null,
    val recentShowAll: Boolean = false,
)

/** Priority order shared by live, upcoming and recent: international first, then leagues, then domestic. */
private fun priorityOf(match: LiveMatch): Int = match.priority ?: 99

private fun sortedByPriority(matches: List<LiveMatch>, recent: Boolean = false): List<LiveMatch> =
    matches.sortedWith(
        compareBy<LiveMatch> { priorityOf(it) }.thenComparator { a, b ->
            val ta = a.startingAt ?: ""
            val tb = b.startingAt ?: ""
            if (recent) tb.compareTo(ta) else ta.compareTo(tb)
        },
    )

private fun categoryOf(match: LiveMatch): String = match.category ?: "other"

private fun categoryLabel(category: String): String = when (category) {
    "international" -> "International"
    "league" -> "League"
    "domestic" -> "Domestic"
    else -> "Other"
}

class HomeViewModel(private val repository: CricketRepository) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(HomeUiState())
    val state = _state.asStateFlow()

    init {
        load()
    }

    /** Tap a selected filter again to go back to the default view (international + league). */
    fun setCategory(category: String?) {
        val next = if (_state.value.category == category) null else category
        _state.value = _state.value.copy(category = next, loading = _state.value.matches.isEmpty(), error = null)
        viewModelScope.launch {
            try {
                val matches = repository.matches(category = next ?: DEFAULT_CATEGORY, page = 1)
                _state.value = _state.value.copy(
                    loading = false,
                    error = null,
                    fromCache = _state.value.fromCache || matches.fromCache,
                    cachedAt = matches.cachedAt,
                    matches = matches.data.items,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }

    /** Toggle a category filter for one home section: "live", "upcoming" or "recent". */
    fun setFilter(section: String, category: String?) {
        val s = _state.value
        when (section) {
            "live" -> _state.value = s.copy(liveFilter = if (s.liveFilter == category) null else category)
            "upcoming" -> _state.value = s.copy(upcomingFilter = if (s.upcomingFilter == category) null else category)
            "recent" -> _state.value = s.copy(recentFilter = if (s.recentFilter == category) null else category)
        }
    }

    /** Expand or collapse the full vertical list of one home section. */
    fun toggleShowAll(section: String) {
        val s = _state.value
        when (section) {
            "live" -> _state.value = s.copy(liveShowAll = !s.liveShowAll)
            "upcoming" -> _state.value = s.copy(upcomingShowAll = !s.upcomingShowAll)
            "recent" -> _state.value = s.copy(recentShowAll = !s.recentShowAll)
        }
    }

    fun load() {
        val old = _state.value
        _state.value = old.copy(loading = old.matches.isEmpty(), refreshing = true, error = null, liveError = null)
        viewModelScope.launch {
            try {
                coroutineScope {
                    val freshnessD = async { runCatching { repository.freshness(null) }.getOrNull() }
                    val coverageD = async { runCatching { repository.coverageSummary() }.getOrNull() }
                    val liveD = async { runCatching { repository.liveStatus() }.getOrNull() }
                    val matchesD = async { repository.matches(category = old.category ?: DEFAULT_CATEGORY, page = 1) }
                    val liveMatchesD = async { runCatching { repository.liveMatches() }.getOrNull() }
                    val fixturesD = async { runCatching { repository.liveFixtures(7) }.getOrNull() }
                    val recentD = async { runCatching { repository.liveRecent(7) }.getOrNull() }

                    val freshness = freshnessD.await()
                    val coverage = coverageD.await()
                    val live = liveD.await()
                    val matches = matchesD.await()
                    val liveMatches = liveMatchesD.await()
                    val fixtures = fixturesD.await()
                    val recent = recentD.await()

                    val anyCache = listOfNotNull(freshness, coverage, live).any { it.fromCache } || matches.fromCache
                    val cachedAt = listOfNotNull(freshness?.cachedAt, coverage?.cachedAt, live?.cachedAt, matches.cachedAt).minOrNull()
                    _state.value = _state.value.copy(
                        loading = false,
                        refreshing = false,
                        error = null,
                        fromCache = anyCache,
                        cachedAt = cachedAt,
                        freshness = freshness?.data,
                        coverage = coverage?.data,
                        live = live?.data,
                        matches = matches.data.items,
                        liveMatches = sortedByPriority(liveMatches?.matches.orEmpty()),
                        upcoming = sortedByPriority(fixtures?.fixtures.orEmpty().filter { !it.isLive }),
                        recent = sortedByPriority(recent?.matches.orEmpty(), recent = true),
                        liveProvider = liveMatches?.providerName ?: fixtures?.providerName ?: recent?.providerName,
                        liveNote = liveMatches?.note ?: fixtures?.note,
                        liveError = liveMatches?.error ?: fixtures?.error ?: recent?.error,
                    )
                }
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, refreshing = false, error = e.userMessage())
            }
        }
    }

    companion object {
        /** Default homepage mix: international matches and league matches, without domestic cricket. */
        const val DEFAULT_CATEGORY = "international,league"
    }
}

@Composable
fun HomeScreen(
    viewModel: HomeViewModel,
    onOpenMatch: (Int) -> Unit,
    onOpenCoverage: () -> Unit,
    onOpenCommunity: () -> Unit,
    onOpenMatches: () -> Unit,
    onOpenIntelligence: () -> Unit,
    onOpenHub: () -> Unit,
    onOpenLive: () -> Unit = {},
    onOpenLiveMatch: (LiveMatch) -> Unit = {},
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val liveOn = state.live?.liveScoringEnabled == true

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 24.dp)) {
        item {
            HomeHero(state = state, onRefresh = { viewModel.load() })
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading) {
            item { LoadingView(message = "Loading your cricket world…") }
        }
        if (!state.loading && state.error != null && state.matches.isEmpty()) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        }
        if (state.freshness != null) {
            item { FreshnessCard(state.freshness) }
        }

        // Live scores on the home page, in priority order.
        if (liveOn) {
            item {
                MatchSection(
                    title = "Live now",
                    section = "live",
                    accent = MaterialTheme.colorScheme.secondary,
                    matches = state.liveMatches,
                    filter = state.liveFilter,
                    showAll = state.liveShowAll,
                    emptyText = "No match is live right now.",
                    errorText = state.liveError,
                    autoScroll = true,
                    onFilter = { viewModel.setFilter("live", it) },
                    onToggleShowAll = { viewModel.toggleShowAll("live") },
                    onClick = onOpenLiveMatch,
                )
            }
            item {
                MatchSection(
                    title = "Upcoming",
                    section = "upcoming",
                    accent = MaterialTheme.colorScheme.primary,
                    matches = state.upcoming,
                    filter = state.upcomingFilter,
                    showAll = state.upcomingShowAll,
                    emptyText = "No upcoming matches were returned for the next 7 days.",
                    errorText = null,
                    autoScroll = false,
                    onFilter = { viewModel.setFilter("upcoming", it) },
                    onToggleShowAll = { viewModel.toggleShowAll("upcoming") },
                    onClick = onOpenLiveMatch,
                )
            }
            item {
                MatchSection(
                    title = "Recent results",
                    section = "recent",
                    accent = MaterialTheme.colorScheme.tertiary,
                    matches = state.recent,
                    filter = state.recentFilter,
                    showAll = state.recentShowAll,
                    emptyText = "No recent results were returned for the last 7 days.",
                    errorText = null,
                    autoScroll = false,
                    onFilter = { viewModel.setFilter("recent", it) },
                    onToggleShowAll = { viewModel.toggleShowAll("recent") },
                    onClick = onOpenLiveMatch,
                )
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 20.dp, vertical = 6.dp)) {
                    val note = state.liveNote
                    if (!note.isNullOrBlank()) {
                        Text(
                            text = note,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        } else if (state.live != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp)) {
                    LiveDisabledCard(state.live)
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                Row(modifier = Modifier.fillMaxWidth().padding(top = 12.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    HomeQuickCard(
                        title = "Community scoring",
                        body = "Score a local match ball by ball. Unverified and clearly labelled.",
                        icon = painterResource(R.drawable.ic_cricket),
                        modifier = Modifier.weight(1f),
                        onClick = onOpenCommunity,
                    )
                    HomeQuickCard(
                        title = "Data coverage",
                        body = state.coverage?.overall?.let { "${it.totalMatches} matches · ${it.gapCount} gaps" }
                            ?: "What KRIKORA has and does not have.",
                        icon = painterResource(R.drawable.ic_compass),
                        modifier = Modifier.weight(1f),
                        onClick = onOpenCoverage,
                    )
                }
                Spacer(Modifier.height(10.dp))
                HomeQuickCard(
                    title = "Cricket Intelligence",
                    body = "Ask a data-backed question and estimate a T20 run chase. Answers come from stored records, with sample notes.",
                    icon = painterResource(R.drawable.ic_spark),
                    modifier = Modifier.fillMaxWidth(),
                    onClick = onOpenIntelligence,
                )
                Spacer(Modifier.height(10.dp))
                HomeQuickCard(
                    title = "Cricket Universe",
                    body = "15 new tools: Player DNA, What-If Simulator, Rivalries, Dream XI, Records Explorer, Stadium Universe, Atlas and more.",
                    icon = painterResource(R.drawable.ic_trophy),
                    modifier = Modifier.fillMaxWidth(),
                    onClick = onOpenHub,
                )
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = when (state.category) {
                            "international" -> "International matches"
                            "domestic" -> "Domestic matches"
                            "league" -> "League matches"
                            else -> "International & league"
                        }.uppercase(),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.primary,
                        letterSpacing = 1.sp,
                        modifier = Modifier.weight(1f).padding(top = 18.dp, bottom = 8.dp, start = 4.dp),
                    )
                    Pill(text = "HISTORICAL · VERIFIED")
                }
                LazyRow(contentPadding = PaddingValues(vertical = 4.dp)) {
                    item { SelectablePill("International", state.category == "international") { viewModel.setCategory("international") } }
                    item { SelectablePill("Domestic", state.category == "domestic") { viewModel.setCategory("domestic") } }
                    item { SelectablePill("League", state.category == "league") { viewModel.setCategory("league") } }
                }
                Spacer(Modifier.height(6.dp))
                Text(
                    text = if (state.category == null) {
                        "Showing international and league matches. Pick a filter to change this. Tap it again to clear."
                    } else {
                        "Filtered matches. Tap the filter again to clear."
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        if (state.matches.isNotEmpty()) {
            items(state.matches.size) { index ->
                val match = state.matches[index]
                MatchCard(match = match, onClick = { onOpenMatch(match.id) })
            }
            item {
                Row(modifier = Modifier.fillMaxWidth().padding(16.dp), horizontalArrangement = Arrangement.Center) {
                    SecondaryActionButton(text = "See all matches", onClick = onOpenMatches)
                }
            }
        } else if (!state.loading && state.error == null) {
            item { EmptyView("No stored matches for this filter.") }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                Text(text = AppConfig.ATTRIBUTION, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(4.dp))
                Text(text = "Free forever. No ads, no paywall, no account.", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary)
            }
        }
    }
}

/**
 * One home section: live now (cards move left), upcoming or recent results.
 * Cards are filtered by category and sorted by the shared priority order.
 */
@Composable
private fun MatchSection(
    title: String,
    section: String,
    accent: Color,
    matches: List<LiveMatch>,
    filter: String?,
    showAll: Boolean,
    emptyText: String,
    errorText: String?,
    autoScroll: Boolean,
    onFilter: (String?) -> Unit,
    onToggleShowAll: () -> Unit,
    onClick: (LiveMatch) -> Unit,
) {
    val categories = listOf("international", "league", "domestic", "other")
        .filter { c -> matches.any { categoryOf(it) == c } }
    val activeFilter = filter?.takeIf { it in categories }
    val filtered = if (activeFilter == null) matches else matches.filter { categoryOf(it) == activeFilter }

    Column(modifier = Modifier.padding(top = 16.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 20.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier
                    .size(7.dp)
                    .clip(CircleShape)
                    .background(accent),
            )
            Spacer(Modifier.width(7.dp))
            Text(
                text = title.uppercase(),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.primary,
                letterSpacing = 1.sp,
                modifier = Modifier.weight(1f),
            )
            if (matches.size > 2) {
                Text(
                    text = if (showAll) "Show less" else "Show more",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.secondary,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier
                        .clip(RoundedCornerShape(50))
                        .clickable(onClick = onToggleShowAll)
                        .padding(horizontal = 10.dp, vertical = 5.dp),
                )
            }
        }
        if (categories.size > 1) {
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp)) {
                item { SelectablePill("All", activeFilter == null) { onFilter(null) } }
                items(categories.size) { index ->
                    val c = categories[index]
                    SelectablePill(categoryLabel(c), activeFilter == c) { onFilter(c) }
                }
            }
        }
        if (!errorText.isNullOrBlank()) {
            EmptyView(errorText)
        } else if (filtered.isEmpty()) {
            Box(modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)) {
                KrikoraCard(padding = PaddingValues(14.dp)) {
                    Text(
                        text = emptyText,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        } else if (showAll) {
            Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)) {
                filtered.forEachIndexed { index, match ->
                    LiveMatchCard(
                        match = match,
                        section = section,
                        wide = true,
                        modifier = Modifier.padding(vertical = 5.dp),
                        onClick = { onClick(match) },
                    )
                }
            }
        } else if (autoScroll && filtered.size > 1) {
            MarqueeRow(matches = filtered, section = section, onClick = onClick)
        } else {
            LazyRow(
                contentPadding = PaddingValues(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                modifier = Modifier.padding(vertical = 4.dp),
            ) {
                items(filtered.size) { index ->
                    LiveMatchCard(match = filtered[index], section = section, wide = false, onClick = { onClick(filtered[index]) })
                }
            }
        }
    }
}

/** Live cards slide to the left on their own. Dragging pauses the motion. */
@Composable
private fun MarqueeRow(matches: List<LiveMatch>, section: String, onClick: (LiveMatch) -> Unit) {
    val loop = matches + matches
    val listState = rememberLazyListState()

    LaunchedEffect(matches.map { it.id }) {
        listState.scrollToItem(0)
    }
    LaunchedEffect(loop.size) {
        if (matches.size <= 1) return@LaunchedEffect
        while (true) {
            if (!listState.isScrollInProgress) {
                val index = listState.firstVisibleItemIndex
                if (index >= matches.size) {
                    runCatching { listState.scrollToItem(index - matches.size, listState.firstVisibleItemScrollOffset) }
                }
                runCatching { listState.scrollBy(1.2f) }
            }
            delay(16)
        }
    }

    LazyRow(
        state = listState,
        contentPadding = PaddingValues(horizontal = 16.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        modifier = Modifier.padding(vertical = 4.dp),
    ) {
        items(loop.size) { index ->
            LiveMatchCard(match = loop[index], section = section, wide = false, onClick = { onClick(loop[index]) })
        }
    }
}

@Composable
private fun LiveMatchCard(
    match: LiveMatch,
    section: String,
    wide: Boolean,
    modifier: Modifier = Modifier,
    onClick: () -> Unit = {},
) {
    val shape = RoundedCornerShape(18.dp)
    val live = section == "live"
    val recent = section == "recent"
    val borderColor = if (live) MaterialTheme.colorScheme.secondary.copy(alpha = 0.45f)
    else MaterialTheme.colorScheme.outline.copy(alpha = 0.45f)
    val background = if (live) {
        Brush.linearGradient(
            listOf(
                MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.55f),
                MaterialTheme.colorScheme.surface,
            ),
        )
    } else {
        Brush.linearGradient(listOf(MaterialTheme.colorScheme.surface, MaterialTheme.colorScheme.surface))
    }
    val scoreColor = if (live) MaterialTheme.colorScheme.secondary else MaterialTheme.colorScheme.onSurface

    Column(
        modifier = modifier
            .then(if (wide) Modifier.fillMaxWidth() else Modifier.width(270.dp))
            .clip(shape)
            .background(background)
            .border(1.dp, borderColor, shape)
            .clickable(onClick = onClick)
            .padding(14.dp),
    ) {
        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            when {
                live -> Pill(
                    text = "● LIVE",
                    background = MaterialTheme.colorScheme.secondary,
                    foreground = MaterialTheme.colorScheme.onSecondary,
                )
                recent -> Pill(
                    text = "RESULT",
                    background = MaterialTheme.colorScheme.tertiary.copy(alpha = 0.18f),
                    foreground = MaterialTheme.colorScheme.tertiary,
                )
                else -> Pill(
                    text = "UPCOMING",
                    background = MaterialTheme.colorScheme.primaryContainer,
                    foreground = MaterialTheme.colorScheme.onPrimaryContainer,
                )
            }
            match.format?.takeIf { it.isNotBlank() }?.let {
                Spacer(Modifier.width(6.dp))
                Pill(text = it.uppercase())
            }
            Spacer(Modifier.weight(1f))
            Text(
                text = liveDateTimeText(match.startingAt),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
            )
        }
        val league = match.league?.name
        if (!league.isNullOrBlank()) {
            Spacer(Modifier.height(8.dp))
            Text(
                text = league,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Spacer(Modifier.height(8.dp))
        LiveTeamLine(match.homeTeam, match.scores, scoreColor)
        Spacer(Modifier.height(8.dp))
        LiveTeamLine(match.awayTeam, match.scores, scoreColor)
        val note = when {
            live -> match.note ?: match.status
            recent -> match.status ?: match.note
            else -> liveStatusLabel(match.status) ?: match.note
        }
        if (!note.isNullOrBlank()) {
            Spacer(Modifier.height(8.dp))
            Text(
                text = note,
                style = MaterialTheme.typography.bodySmall,
                color = if (live || recent) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                fontWeight = if (live || recent) FontWeight.SemiBold else FontWeight.Normal,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

@Composable
private fun LiveTeamLine(team: LiveTeam?, scores: List<LiveScoreRow>, scoreColor: Color) {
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
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
        if (rows.isNotEmpty()) {
            Spacer(Modifier.width(8.dp))
            Text(
                text = rows.joinToString("  ") { liveScoreText(it) }.trim(),
                style = MaterialTheme.typography.labelLarge,
                color = scoreColor,
                fontWeight = FontWeight.Bold,
                maxLines = 1,
            )
        }
    }
}

private fun liveScoreText(row: LiveScoreRow): String {
    val runs = row.runs ?: return ""
    val main = if (row.wickets != null) "$runs/${row.wickets}" else "$runs"
    val overs = row.overs
    val oversText = if (overs == null) "" else if (overs == overs.toLong().toDouble()) overs.toLong().toString() else overs.toString()
    return if (overs != null) "$main ($oversText ov)" else main
}

private fun liveStatusLabel(status: String?): String? = when (status?.trim()?.lowercase()) {
    null, "" -> null
    "ns" -> "Not started"
    "finished" -> "Finished"
    else -> status?.trim()
}

private fun liveDateTimeText(iso: String?): String {
    if (iso.isNullOrBlank()) return "—"
    val date = formatDate(iso)
    val time = if (iso.length >= 16 && iso.contains('T')) iso.substring(11, 16) + " UTC" else ""
    return listOf(date, time).filter { it.isNotBlank() }.joinToString(" · ")
}

@Composable
private fun HomeHero(state: HomeUiState, onRefresh: () -> Unit) {
    val shape = RoundedCornerShape(26.dp)
    val matches = state.coverage?.overall?.totalMatches ?: state.freshness?.totalMatches
    val gaps = state.coverage?.overall?.gapCount
    val latest = state.coverage?.overall?.latestMatchDate
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = 16.dp, top = 14.dp)
            .clip(shape)
            .background(
                Brush.linearGradient(
                    colors = listOf(
                        MaterialTheme.colorScheme.primaryContainer,
                        MaterialTheme.colorScheme.surface,
                        MaterialTheme.colorScheme.surface,
                    ),
                ),
            )
            .border(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.35f), shape)
            .padding(horizontal = 20.dp, vertical = 18.dp),
    ) {
        Column {
            Row(verticalAlignment = Alignment.Top) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = AppConfig.BRAND_TAGLINE,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.secondary,
                        letterSpacing = 1.5.sp,
                    )
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = AppConfig.BRAND_NAME,
                        style = MaterialTheme.typography.displaySmall.copy(fontSize = 56.sp, lineHeight = 54.sp),
                        color = MaterialTheme.colorScheme.onBackground,
                    )
                }
                IconButton(onClick = onRefresh, enabled = !state.refreshing) {
                    Icon(imageVector = Icons.Default.Refresh, contentDescription = "Refresh", tint = MaterialTheme.colorScheme.onBackground)
                }
            }
            Spacer(Modifier.height(12.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (matches != null) {
                    HeroStat(value = "%,d".format(Locale.US, matches), label = "matches")
                }
                if (gaps != null) {
                    HeroStat(value = "%,d".format(Locale.US, gaps), label = "data gaps")
                }
                if (matches == null && gaps == null) {
                    HeroStat(value = "Free", label = "no ads, no account")
                }
            }
            if (!latest.isNullOrBlank()) {
                Spacer(Modifier.height(10.dp))
                Text(
                    text = "Ball-by-ball archive up to ${formatDate(latest)}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun HeroStat(value: String, label: String) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(50))
            .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.85f))
            .padding(horizontal = 12.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(text = value, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.secondary, fontWeight = FontWeight.Bold)
        Spacer(Modifier.width(5.dp))
        Text(text = label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun HomeQuickCard(title: String, body: String, icon: Painter, modifier: Modifier = Modifier, onClick: () -> Unit) {
    KrikoraCard(modifier = modifier, onClick = onClick, padding = PaddingValues(14.dp)) {
        IconBadge(painter = icon, size = 34.dp)
        Spacer(Modifier.height(8.dp))
        Text(text = title, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(4.dp))
        Text(text = body, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 4)
    }
}
