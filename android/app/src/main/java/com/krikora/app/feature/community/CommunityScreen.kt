package com.krikora.app.feature.community

import androidx.compose.foundation.clickable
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
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.CommunityCorrectionRequest
import com.krikora.app.core.network.CommunityDeliveryItem
import com.krikora.app.core.network.CommunityEventRequest
import com.krikora.app.core.network.CommunityMatchItem
import com.krikora.app.core.network.CommunityScorecard
import com.krikora.app.core.prefs.UserPreferences
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.PrimaryActionButton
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
import java.util.UUID

private val EXTRA_OPTIONS = listOf(
    "" to "None", "wide" to "Wide", "noball" to "No ball", "bye" to "Bye", "legbye" to "Leg bye",
)

private val WICKET_OPTIONS = listOf(
    "" to "None", "bowled" to "Bowled", "caught" to "Caught", "lbw" to "LBW", "stumped" to "Stumped",
    "run out" to "Run out", "hit wicket" to "Hit wicket", "caught and bowled" to "Caught & bowled",
    "retired hurt" to "Retired hurt",
)

private fun extraLabel(type: String?): String =
    EXTRA_OPTIONS.firstOrNull { it.first == (type ?: "") }?.second ?: (type ?: "")

private fun ballText(ball: CommunityDeliveryItem): String {
    val over = ball.overDisplay ?: "${ball.over}.${ball.ball}"
    val runs = buildString {
        append(ball.batterRuns)
        if (!ball.extraType.isNullOrBlank() && ball.extraRuns > 0) {
            append(" + ")
            append(ball.extraRuns)
            append(' ')
            append(ball.extraType)
        }
    }
    return buildString {
        append("$over  ")
        append(ball.batter ?: "?")
        append("  ")
        append(runs)
        ball.wicketKind?.takeIf { it.isNotBlank() }?.let { kind ->
            append("  W ")
            append(kind)
            ball.playerOut?.takeIf { it.isNotBlank() && it != ball.batter }?.let { append(" ($it)") }
        }
        if (!ball.bowler.isNullOrBlank()) append("  ·  ${ball.bowler} to ball")
    }
}

// --------------------------------------------------------------------------
// List
// --------------------------------------------------------------------------
data class CommunityListUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val matches: List<CommunityMatchItem> = emptyList(),
)

class CommunityListViewModel(private val repository: CricketRepository) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(CommunityListUiState())
    val state = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        _state.value = _state.value.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                val result = repository.communityMatches(page = 1)
                _state.value = CommunityListUiState(
                    loading = false,
                    error = null,
                    matches = result.data.items,
                    fromCache = result.fromCache,
                    cachedAt = result.cachedAt,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }
}

@Composable
fun CommunityListScreen(
    viewModel: CommunityListViewModel,
    onBack: () -> Unit,
    onOpenMatch: (Int) -> Unit,
    onNewMatch: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Community scoring", subtitle = "Matches scored by people, not official data", onBack = onBack) }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Pill(text = "COMMUNITY · UNVERIFIED", background = MaterialTheme.colorScheme.tertiary.copy(alpha = 0.18f), foreground = MaterialTheme.colorScheme.tertiary)
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        text = "Live scores are disabled because no free, legally redistributable live source exists. Community scoring lets you create a local match and record it ball by ball. These records are never mixed with official match data.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(10.dp))
                    PrimaryActionButton(text = "New match", onClick = onNewMatch)
                }
            }
        }
        if (state.loading) item { LoadingView("Loading community matches…") }
        if (!state.loading && state.error != null && state.matches.isEmpty()) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        }
        if (!state.loading && state.matches.isEmpty() && state.error == null) {
            item {
                Text(
                    text = "No published community matches yet. Create one with \"New match\" and publish it to show it here.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(24.dp),
                )
            }
        }
        items(state.matches.size) { index ->
            val match = state.matches[index]
            KrikoraCard(modifier = Modifier.padding(horizontal = 16.dp, vertical = 5.dp), onClick = { onOpenMatch(match.id) }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Pill(text = "COMMUNITY", background = MaterialTheme.colorScheme.tertiary.copy(alpha = 0.18f), foreground = MaterialTheme.colorScheme.tertiary)
                    Spacer(Modifier.weight(1f))
                    Text(text = match.status?.replaceFirstChar { it.uppercase() } ?: "", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.height(8.dp))
                Text(text = match.title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                Spacer(Modifier.height(2.dp))
                Text(text = "${match.team1Name} vs ${match.team2Name} · ${match.oversLimit} overs", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (!match.resultText.isNullOrBlank()) {
                    Spacer(Modifier.height(4.dp))
                    Text(text = match.resultText ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold)
                }
                val meta = listOfNotNull(match.venue, match.scorerName?.let { "Scored by $it" }, formatDate(match.createdAt)).joinToString(" · ")
                if (meta.isNotBlank()) {
                    Spacer(Modifier.height(4.dp))
                    Text(text = meta, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

// --------------------------------------------------------------------------
// Detail + scoring
// --------------------------------------------------------------------------
data class CommunityDetailUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val scorecard: CommunityScorecard? = null,
    // scorer key
    val scorerKey: String = "",
    val keyInput: String = "",
    val keyError: String? = null,
    // score entry
    val innings: Int = 1,
    val batter: String = "",
    val bowler: String = "",
    val nonStriker: String = "",
    val batterRuns: Int = 0,
    val extraType: String = "",
    val extraRuns: String = "1",
    val wicketKind: String = "",
    val playerOut: String = "",
    val pendingEventId: String? = null,
    val submitting: Boolean = false,
    val entryMessage: String? = null,
    val entryError: String? = null,
    // correction editor
    val correcting: CommunityDeliveryItem? = null,
    val corrReason: String = "",
    val corrBatterRuns: String = "",
    val corrExtraType: String = "",
    val corrExtraRuns: String = "1",
    val corrWicketKind: String = "",
    val corrPlayerOut: String = "",
    val corrSaving: Boolean = false,
    val corrError: String? = null,
    // match actions
    val winner: String? = null,
    val resultText: String = "",
    val actionBusy: Boolean = false,
    val actionError: String? = null,
    val actionMessage: String? = null,
)

class CommunityDetailViewModel(
    private val repository: CricketRepository,
    private val preferences: UserPreferences,
    private val matchId: Int,
) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(CommunityDetailUiState())
    val state = _state.asStateFlow()

    init {
        load()
        viewModelScope.launch {
            val saved = runCatching { preferences.scorerKey(matchId) }.getOrNull()
            if (!saved.isNullOrBlank() && _state.value.scorerKey.isBlank()) {
                _state.value = _state.value.copy(scorerKey = saved)
            }
        }
    }

    fun load() {
        _state.value = _state.value.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                val result = repository.communityScorecard(matchId)
                _state.value = _state.value.copy(
                    loading = false,
                    error = null,
                    scorecard = result.data,
                    fromCache = result.fromCache,
                    cachedAt = result.cachedAt,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }

    private fun applyScorecard(card: CommunityScorecard?) {
        if (card != null) {
            _state.value = _state.value.copy(scorecard = card, loading = false, fromCache = false, error = null, cachedAt = null)
        }
    }

    // ------------------------------------------------------------------ key
    fun setKeyInput(v: String) { _state.value = _state.value.copy(keyInput = v) }

    fun saveKey() {
        val key = _state.value.keyInput.trim()
        if (key.isBlank()) {
            _state.value = _state.value.copy(keyError = "Paste the scorer key first.")
            return
        }
        _state.value = _state.value.copy(scorerKey = key, keyInput = "", keyError = null, entryError = null, actionError = null)
        viewModelScope.launch { runCatching { preferences.setScorerKey(matchId, key) } }
    }

    fun forgetKey() {
        _state.value = _state.value.copy(scorerKey = "", correcting = null, corrError = null, entryError = null, actionError = null)
        viewModelScope.launch { runCatching { preferences.clearScorerKey(matchId) } }
    }

    // ---------------------------------------------------------- score entry
    fun setInnings(v: Int) { _state.value = _state.value.copy(innings = v) }
    fun setBatter(v: String) { _state.value = _state.value.copy(batter = v) }
    fun setBowler(v: String) { _state.value = _state.value.copy(bowler = v) }
    fun setNonStriker(v: String) { _state.value = _state.value.copy(nonStriker = v) }
    fun setBatterRuns(v: Int) { _state.value = _state.value.copy(batterRuns = v) }
    fun setExtraType(v: String) {
        val next = if (_state.value.extraType == v) "" else v
        val runs = if (next.isEmpty()) _state.value.extraRuns else _state.value.extraRuns.ifBlank { "1" }
        _state.value = _state.value.copy(extraType = next, extraRuns = runs)
    }
    fun setExtraRuns(v: String) { _state.value = _state.value.copy(extraRuns = v.filter { ch -> ch.isDigit() }) }
    fun setWicketKind(v: String) {
        val next = if (_state.value.wicketKind == v) "" else v
        _state.value = _state.value.copy(wicketKind = next)
    }
    fun setPlayerOut(v: String) { _state.value = _state.value.copy(playerOut = v) }

    fun submitEvent() {
        val s = _state.value
        if (s.scorerKey.isBlank()) {
            _state.value = s.copy(entryError = "Enter the scorer key to add balls.")
            return
        }
        if (s.submitting) return
        val batter = s.batter.trim()
        val bowler = s.bowler.trim()
        if (batter.isEmpty() || bowler.isEmpty()) {
            _state.value = s.copy(entryError = "Batter and bowler names are required.")
            return
        }
        val extraType = s.extraType
        val extraRuns = if (extraType.isEmpty()) 0 else (s.extraRuns.toIntOrNull() ?: 0)
        if (extraType.isNotEmpty() && extraRuns < 1) {
            _state.value = s.copy(entryError = "Extra runs must be at least 1 for ${extraLabel(extraType).lowercase()}.")
            return
        }
        if (extraType.isEmpty() && s.extraRuns.isNotBlank() && s.extraRuns != "0" && s.extraRuns != "1") {
            // no extra type chosen -> extra runs are ignored
        }
        val wicketKind = s.wicketKind
        val playerOut = if (wicketKind.isNotEmpty()) s.playerOut.trim().ifEmpty { batter } else ""
        // Reuse the same client id when retrying a failed call so the server never double-counts.
        val clientEventId = s.pendingEventId ?: UUID.randomUUID().toString()
        _state.value = s.copy(
            submitting = true, entryError = null, entryMessage = null, pendingEventId = clientEventId,
        )
        viewModelScope.launch {
            try {
                val resp = repository.addCommunityEvent(
                    matchId = matchId,
                    scorerKey = s.scorerKey,
                    body = CommunityEventRequest(
                        clientEventId = clientEventId,
                        inningsNumber = s.innings,
                        batterName = batter,
                        bowlerName = bowler,
                        nonStrikerName = s.nonStriker.trim(),
                        batterRuns = s.batterRuns,
                        extraRuns = extraRuns,
                        extraType = extraType,
                        wicketKind = wicketKind,
                        playerOut = playerOut,
                    ),
                )
                applyScorecard(resp.scorecard)
                val ball = resp.event
                val overText = ball?.overDisplay ?: ""
                _state.value = _state.value.copy(
                    submitting = false,
                    pendingEventId = null,
                    batterRuns = 0,
                    extraType = "",
                    extraRuns = "1",
                    wicketKind = "",
                    playerOut = "",
                    entryMessage = if (overText.isNotBlank()) "Ball $overText recorded." else "Ball recorded.",
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(submitting = false, entryError = e.userMessage())
            }
        }
    }

    // ------------------------------------------------------------ correction
    fun startCorrection(ball: CommunityDeliveryItem) {
        if (_state.value.scorerKey.isBlank()) {
            _state.value = _state.value.copy(entryError = "Enter the scorer key to correct a ball.")
            return
        }
        _state.value = _state.value.copy(
            correcting = ball,
            corrReason = "",
            corrBatterRuns = ball.batterRuns.toString(),
            corrExtraType = ball.extraType ?: "",
            corrExtraRuns = if (ball.extraRuns > 0) ball.extraRuns.toString() else "1",
            corrWicketKind = ball.wicketKind ?: "",
            corrPlayerOut = ball.playerOut ?: "",
            corrError = null,
            entryMessage = null,
        )
    }

    fun cancelCorrection() { _state.value = _state.value.copy(correcting = null, corrError = null) }
    fun setCorrReason(v: String) { _state.value = _state.value.copy(corrReason = v) }
    fun setCorrBatterRuns(v: String) { _state.value = _state.value.copy(corrBatterRuns = v.filter { ch -> ch.isDigit() }) }
    fun setCorrExtraType(v: String) {
        val next = if (_state.value.corrExtraType == v) "" else v
        _state.value = _state.value.copy(
            corrExtraType = next,
            corrExtraRuns = if (next.isEmpty()) "1" else _state.value.corrExtraRuns.ifBlank { "1" },
        )
    }
    fun setCorrExtraRuns(v: String) { _state.value = _state.value.copy(corrExtraRuns = v.filter { ch -> ch.isDigit() }) }
    fun setCorrWicketKind(v: String) {
        val next = if (_state.value.corrWicketKind == v) "" else v
        _state.value = _state.value.copy(corrWicketKind = next)
    }
    fun setCorrPlayerOut(v: String) { _state.value = _state.value.copy(corrPlayerOut = v) }

    fun submitCorrection() {
        val s = _state.value
        val ball = s.correcting ?: return
        if (s.corrSaving) return
        val reason = s.corrReason.trim()
        if (reason.length < 3) {
            _state.value = s.copy(corrError = "Write a short reason for the correction (at least 3 characters).")
            return
        }
        val batterRuns = s.corrBatterRuns.toIntOrNull() ?: 0
        if (batterRuns < 0 || batterRuns > 6) {
            _state.value = s.copy(corrError = "Batter runs must be from 0 to 6.")
            return
        }
        val extraType = s.corrExtraType
        val extraRuns = if (extraType.isEmpty()) 0 else (s.corrExtraRuns.toIntOrNull() ?: 0)
        if (extraType.isNotEmpty() && extraRuns < 1) {
            _state.value = s.copy(corrError = "Extra runs must be at least 1 for an extra type.")
            return
        }
        val wicketKind = s.corrWicketKind
        val playerOut = if (wicketKind.isNotEmpty()) s.corrPlayerOut.trim().ifEmpty { ball.batter ?: "" } else ""
        _state.value = s.copy(corrSaving = true, corrError = null, entryMessage = null)
        viewModelScope.launch {
            try {
                val resp = repository.correctCommunityEvent(
                    matchId = matchId,
                    eventId = ball.id,
                    scorerKey = s.scorerKey,
                    body = CommunityCorrectionRequest(
                        reason = reason,
                        batterRuns = batterRuns,
                        extraRuns = extraRuns,
                        extraType = extraType,
                        wicketKind = wicketKind,
                        playerOut = playerOut,
                    ),
                )
                applyScorecard(resp.scorecard)
                _state.value = _state.value.copy(
                    corrSaving = false, correcting = null, corrError = null,
                    entryMessage = "Correction saved. The old ball is voided and kept in the audit history.",
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(corrSaving = false, corrError = e.userMessage())
            }
        }
    }

    // ---------------------------------------------------------- match actions
    fun setWinner(v: String?) { _state.value = _state.value.copy(winner = if (_state.value.winner == v) null else v) }
    fun setResultText(v: String) { _state.value = _state.value.copy(resultText = v) }

    fun publish() {
        val s = _state.value
        if (s.actionBusy) return
        if (s.scorerKey.isBlank()) {
            _state.value = s.copy(actionError = "Enter the scorer key first.")
            return
        }
        _state.value = s.copy(actionBusy = true, actionError = null, actionMessage = null)
        viewModelScope.launch {
            try {
                val resp = repository.publishCommunityMatch(matchId, s.scorerKey)
                applyScorecard(resp.scorecard)
                _state.value = _state.value.copy(actionBusy = false, actionMessage = "Match published to the community list.")
            } catch (e: Exception) {
                _state.value = _state.value.copy(actionBusy = false, actionError = e.userMessage())
            }
        }
    }

    fun complete() {
        val s = _state.value
        if (s.actionBusy) return
        if (s.scorerKey.isBlank()) {
            _state.value = s.copy(actionError = "Enter the scorer key first.")
            return
        }
        _state.value = s.copy(actionBusy = true, actionError = null, actionMessage = null)
        viewModelScope.launch {
            try {
                val resp = repository.completeCommunityMatch(
                    matchId = matchId,
                    scorerKey = s.scorerKey,
                    winner = s.winner,
                    resultText = s.resultText.trim().ifEmpty { null },
                )
                applyScorecard(resp.scorecard)
                _state.value = _state.value.copy(actionBusy = false, actionMessage = "Match marked as complete.")
            } catch (e: Exception) {
                _state.value = _state.value.copy(actionBusy = false, actionError = e.userMessage())
            }
        }
    }
}

@Composable
fun CommunityDetailScreen(viewModel: CommunityDetailViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val card = state.scorecard
    val match = card?.match
    val completed = match?.status == "COMPLETED"

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 40.dp)) {
        item {
            ScreenHeader(
                title = match?.title ?: "Community match",
                subtitle = match?.let { "${it.team1Name} vs ${it.team2Name} · ${it.oversLimit} overs" },
                onBack = onBack,
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading) item { LoadingView("Loading community scorecard…") }
        if (!state.loading && state.error != null && card == null) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        }
        if (card != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Pill(text = "COMMUNITY · UNVERIFIED", background = MaterialTheme.colorScheme.tertiary.copy(alpha = 0.18f), foreground = MaterialTheme.colorScheme.tertiary)
                            Spacer(Modifier.weight(1f))
                            Pill(
                                text = if (match?.published == true) "PUBLISHED" else "NOT PUBLISHED",
                                background = if (match?.published == true) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                                foreground = if (match?.published == true) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Spacer(Modifier.height(8.dp))
                        Text(
                            text = card.notice ?: "Community-scored record. Unverified. Never mixed with official match data.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        if (!match?.resultText.isNullOrBlank()) {
                            Spacer(Modifier.height(6.dp))
                            Text(text = match?.resultText ?: "", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
                        }
                        Spacer(Modifier.height(4.dp))
                        val meta = listOfNotNull(
                            match?.venue,
                            match?.scorerName?.let { "Scorer: $it" },
                            formatDate(match?.createdAt),
                            match?.status?.replace('_', ' ')?.lowercase()?.replaceFirstChar { it.uppercase() },
                            "${card.eventsCount} balls recorded",
                        ).joinToString(" · ")
                        Text(text = meta, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            if (card.innings.isEmpty()) {
                item {
                    Text(
                        text = "No balls have been scored yet.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(24.dp),
                    )
                }
            }
            items(card.innings.size) { index ->
                val innings = card.innings[index]
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("${innings.battingTeam ?: "Innings ${innings.inningsNumber}"} — ${innings.totalRuns}/${innings.totalWickets} (${innings.overs} ov)")
                    KrikoraCard(padding = PaddingValues(10.dp)) {
                        Row(modifier = Modifier.fillMaxWidth()) {
                            Text(text = "Batter", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f))
                            Text(text = "R", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.width(30.dp), textAlign = TextAlign.End)
                            Text(text = "B", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.width(30.dp), textAlign = TextAlign.End)
                            Text(text = "4s", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.width(28.dp), textAlign = TextAlign.End)
                            Text(text = "6s", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.width(28.dp), textAlign = TextAlign.End)
                            Text(text = "SR", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.width(44.dp), textAlign = TextAlign.End)
                        }
                        innings.batting.forEach { line ->
                            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
                                Text(text = line.player + if (line.notOut) " *" else "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                                Text(text = line.runs.toString(), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.width(30.dp), textAlign = TextAlign.End)
                                Text(text = line.balls.toString(), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.width(30.dp), textAlign = TextAlign.End)
                                Text(text = line.fours.toString(), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.width(28.dp), textAlign = TextAlign.End)
                                Text(text = line.sixes.toString(), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.width(28.dp), textAlign = TextAlign.End)
                                Text(text = dec(line.strikeRate, 1), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.width(44.dp), textAlign = TextAlign.End)
                            }
                        }
                    }
                }
            }

            // ------------------------------------------------ recent balls
            if (card.recentBalls.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Recent balls")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            Text(
                                text = if (state.scorerKey.isNotBlank()) "Tap a ball to correct it. Corrections need a reason and are kept in the audit history."
                                else "Enter the scorer key below to add balls and correct entries.",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            card.recentBalls.reversed().forEach { ball ->
                                Text(
                                    text = ballText(ball),
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clickable { viewModel.startCorrection(ball) }
                                        .padding(vertical = 6.dp, horizontal = 2.dp),
                                )
                            }
                        }
                    }
                }
            }

            // ----------------------------------------------- scorer key / entry
            if (state.scorerKey.isBlank()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Scorer tools")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            Text(
                                text = "Paste the scorer key shown when this match was created. It stays on this device only.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            Spacer(Modifier.height(8.dp))
                            OutlinedTextField(
                                value = state.keyInput,
                                onValueChange = { viewModel.setKeyInput(it) },
                                label = { Text("Scorer key") },
                                singleLine = true,
                                modifier = Modifier.fillMaxWidth(),
                            )
                            if (state.keyError != null) {
                                Spacer(Modifier.height(4.dp))
                                Text(text = state.keyError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                            }
                            Spacer(Modifier.height(8.dp))
                            PrimaryActionButton(text = "Unlock scoring", onClick = { viewModel.saveKey() })
                        }
                    }
                }
            } else {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Pill(text = "SCORER MODE", background = MaterialTheme.colorScheme.primaryContainer, foreground = MaterialTheme.colorScheme.onPrimaryContainer)
                            Spacer(Modifier.weight(1f))
                            Text(
                                text = "Lock",
                                style = MaterialTheme.typography.labelLarge,
                                color = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.clickable { viewModel.forgetKey() }.padding(8.dp),
                            )
                        }
                        if (state.entryMessage != null) {
                            Spacer(Modifier.height(6.dp))
                            Text(text = state.entryMessage ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)
                        }
                        if (state.entryError != null) {
                            Spacer(Modifier.height(6.dp))
                            Text(text = state.entryError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                        }
                    }
                }
                if (!completed) {
                    item {
                        Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                            SectionTitle("Score a ball")
                            KrikoraCard(padding = PaddingValues(12.dp)) {
                                LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                                    item { SelectablePill("1st innings", state.innings == 1) { viewModel.setInnings(1) } }
                                    item { SelectablePill("2nd innings", state.innings == 2) { viewModel.setInnings(2) } }
                                }
                                val squad = listOfNotNull(match?.team1Name, match?.team2Name).joinToString(" · ")
                                Text(
                                    text = "Squad: ${match?.team1Name} [${match?.team1Players?.joinToString(", ").orEmpty().ifBlank { "not set" }}] · ${match?.team2Name} [${match?.team2Players?.joinToString(", ").orEmpty().ifBlank { "not set" }}]",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Spacer(Modifier.height(6.dp))
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    OutlinedTextField(
                                        value = state.batter, onValueChange = { viewModel.setBatter(it) },
                                        label = { Text("Batter") }, singleLine = true, modifier = Modifier.weight(1f),
                                    )
                                    OutlinedTextField(
                                        value = state.bowler, onValueChange = { viewModel.setBowler(it) },
                                        label = { Text("Bowler") }, singleLine = true, modifier = Modifier.weight(1f),
                                    )
                                }
                                Spacer(Modifier.height(6.dp))
                                OutlinedTextField(
                                    value = state.nonStriker, onValueChange = { viewModel.setNonStriker(it) },
                                    label = { Text("Non-striker (optional)") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                                )
                                Spacer(Modifier.height(8.dp))
                                Text(text = "Batter runs: ${state.batterRuns}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                                    items(7) { runs ->
                                        SelectablePill(runs.toString(), state.batterRuns == runs) { viewModel.setBatterRuns(runs) }
                                    }
                                }
                                Spacer(Modifier.height(8.dp))
                                Text(text = "Extra: ${extraLabel(state.extraType).ifEmpty { "None" }}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                                    items(EXTRA_OPTIONS.size) { index ->
                                        val opt = EXTRA_OPTIONS[index]
                                        SelectablePill(opt.second, state.extraType == opt.first) { viewModel.setExtraType(opt.first) }
                                    }
                                }
                                if (state.extraType.isNotEmpty()) {
                                    Spacer(Modifier.height(6.dp))
                                    OutlinedTextField(
                                        value = state.extraRuns, onValueChange = { viewModel.setExtraRuns(it) },
                                        label = { Text("Extra runs") }, singleLine = true,
                                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                                        modifier = Modifier.fillMaxWidth(),
                                    )
                                }
                                Spacer(Modifier.height(8.dp))
                                Text(text = "Wicket: ${state.wicketKind.ifEmpty { "None" }}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                                    items(WICKET_OPTIONS.size) { index ->
                                        val opt = WICKET_OPTIONS[index]
                                        SelectablePill(opt.second, state.wicketKind == opt.first) { viewModel.setWicketKind(opt.first) }
                                    }
                                }
                                if (state.wicketKind.isNotEmpty()) {
                                    Spacer(Modifier.height(6.dp))
                                    OutlinedTextField(
                                        value = state.playerOut, onValueChange = { viewModel.setPlayerOut(it) },
                                        label = { Text("Player out (defaults to batter)") }, singleLine = true,
                                        modifier = Modifier.fillMaxWidth(),
                                    )
                                }
                                Spacer(Modifier.height(10.dp))
                                PrimaryActionButton(
                                    text = if (state.submitting) "Saving ball…" else "Add ball",
                                    onClick = { if (!state.submitting) viewModel.submitEvent() },
                                )
                                val note = listOfNotNull(match?.team1Name, match?.team2Name).joinToString(" vs ")
                                if (note.isNotBlank() && squad.isNotBlank()) {
                                    Spacer(Modifier.height(4.dp))
                                    Text(text = "Community match · $note · unverified", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                } else {
                    item {
                        Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                            Spacer(Modifier.height(8.dp))
                            KrikoraCard(padding = PaddingValues(10.dp)) {
                                Text(
                                    text = "This match is marked complete. You can still correct a ball above with the scorer key.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                }

                // ----------------------------------------------- correction editor
                val corr = state.correcting
                if (corr != null) {
                    item {
                        Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                            SectionTitle("Correct ball ${corr.overDisplay ?: "${corr.over}.${corr.ball}"}")
                            KrikoraCard(padding = PaddingValues(12.dp)) {
                                Text(
                                    text = "Old: ${ballText(corr)}",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Spacer(Modifier.height(6.dp))
                                OutlinedTextField(
                                    value = state.corrReason, onValueChange = { viewModel.setCorrReason(it) },
                                    label = { Text("Reason for correction (required)") },
                                    singleLine = true, modifier = Modifier.fillMaxWidth(),
                                )
                                Spacer(Modifier.height(6.dp))
                                OutlinedTextField(
                                    value = state.corrBatterRuns, onValueChange = { viewModel.setCorrBatterRuns(it) },
                                    label = { Text("Batter runs (0–6)") }, singleLine = true,
                                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                                    modifier = Modifier.fillMaxWidth(),
                                )
                                Spacer(Modifier.height(6.dp))
                                Text(text = "Extra: ${extraLabel(state.corrExtraType).ifEmpty { "None" }}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                                    items(EXTRA_OPTIONS.size) { index ->
                                        val opt = EXTRA_OPTIONS[index]
                                        SelectablePill(opt.second, state.corrExtraType == opt.first) { viewModel.setCorrExtraType(opt.first) }
                                    }
                                }
                                if (state.corrExtraType.isNotEmpty()) {
                                    Spacer(Modifier.height(6.dp))
                                    OutlinedTextField(
                                        value = state.corrExtraRuns, onValueChange = { viewModel.setCorrExtraRuns(it) },
                                        label = { Text("Extra runs") }, singleLine = true,
                                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                                        modifier = Modifier.fillMaxWidth(),
                                    )
                                }
                                Spacer(Modifier.height(6.dp))
                                Text(text = "Wicket: ${state.corrWicketKind.ifEmpty { "None" }}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                                    items(WICKET_OPTIONS.size) { index ->
                                        val opt = WICKET_OPTIONS[index]
                                        SelectablePill(opt.second, state.corrWicketKind == opt.first) { viewModel.setCorrWicketKind(opt.first) }
                                    }
                                }
                                if (state.corrWicketKind.isNotEmpty()) {
                                    Spacer(Modifier.height(6.dp))
                                    OutlinedTextField(
                                        value = state.corrPlayerOut, onValueChange = { viewModel.setCorrPlayerOut(it) },
                                        label = { Text("Player out") }, singleLine = true,
                                        modifier = Modifier.fillMaxWidth(),
                                    )
                                }
                                if (state.corrError != null) {
                                    Spacer(Modifier.height(6.dp))
                                    Text(text = state.corrError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                                }
                                Spacer(Modifier.height(10.dp))
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    PrimaryActionButton(
                                        text = if (state.corrSaving) "Saving…" else "Save correction",
                                        onClick = { if (!state.corrSaving) viewModel.submitCorrection() },
                                    )
                                    SecondaryActionButton(text = "Cancel", onClick = { viewModel.cancelCorrection() })
                                }
                            }
                        }
                    }
                }

                // ------------------------------------------------- match actions
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Publish and finish")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            Text(
                                text = "Publishing shows this match in the community list. Completing locks new balls; corrections still work.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            if (state.actionError != null) {
                                Spacer(Modifier.height(6.dp))
                                Text(text = state.actionError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                            }
                            if (state.actionMessage != null) {
                                Spacer(Modifier.height(6.dp))
                                Text(text = state.actionMessage ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)
                            }
                            Spacer(Modifier.height(8.dp))
                            if (match?.published != true) {
                                PrimaryActionButton(
                                    text = if (state.actionBusy) "Working…" else "Publish match",
                                    onClick = { if (!state.actionBusy) viewModel.publish() },
                                )
                            }
                            if (!completed) {
                                Spacer(Modifier.height(8.dp))
                                Text(text = "Winner", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                                    item {
                                        SelectablePill(match?.team1Name ?: "Team 1", state.winner == match?.team1Name) {
                                            viewModel.setWinner(match?.team1Name)
                                        }
                                    }
                                    item {
                                        SelectablePill(match?.team2Name ?: "Team 2", state.winner == match?.team2Name) {
                                            viewModel.setWinner(match?.team2Name)
                                        }
                                    }
                                }
                                Spacer(Modifier.height(6.dp))
                                OutlinedTextField(
                                    value = state.resultText, onValueChange = { viewModel.setResultText(it) },
                                    label = { Text("Result text (optional)") },
                                    singleLine = true, modifier = Modifier.fillMaxWidth(),
                                )
                                Spacer(Modifier.height(8.dp))
                                SecondaryActionButton(
                                    text = if (state.actionBusy) "Working…" else "Complete match",
                                    onClick = { if (!state.actionBusy) viewModel.complete() },
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
