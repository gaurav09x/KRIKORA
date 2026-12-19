package com.krikora.app.feature.expansion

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
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.ChallengeHistoryResponse
import com.krikora.app.core.network.DailyAnswerResponse
import com.krikora.app.core.network.DailyBriefingResponse
import com.krikora.app.core.network.DailyChallengeResponse
import com.krikora.app.core.network.FavoritesResponse
import com.krikora.app.core.network.FeedResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.genderLabel
import com.krikora.app.ui.matchTypeLabel
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

private const val OWNER_KEY = "local"

class DailyViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _briefing = MutableStateFlow(LoadState<DailyBriefingResponse>())
    val briefing = _briefing.asStateFlow()
    private val _challenge = MutableStateFlow(LoadState<DailyChallengeResponse>(loading = false))
    val challenge = _challenge.asStateFlow()
    private val _history = MutableStateFlow<ChallengeHistoryResponse?>(null)
    val history = _history.asStateFlow()
    private val _answer = MutableStateFlow<DailyAnswerResponse?>(null)
    val answer = _answer.asStateFlow()
    private val _answerBusy = MutableStateFlow(false)
    val answerBusy = _answerBusy.asStateFlow()
    private val _answerError = MutableStateFlow<String?>(null)
    val answerError = _answerError.asStateFlow()
    private val _favorites = MutableStateFlow(LoadState<FavoritesResponse>(loading = false))
    val favorites = _favorites.asStateFlow()
    private val _feed = MutableStateFlow(LoadState<FeedResponse>(loading = false))
    val feed = _feed.asStateFlow()
    private val _favType = MutableStateFlow("player")
    val favType = _favType.asStateFlow()
    private val _favId = MutableStateFlow("")
    val favId = _favId.asStateFlow()
    private val _favHits = MutableStateFlow<List<NameHit>>(emptyList())
    val favHits = _favHits.asStateFlow()
    private val _favPick = MutableStateFlow<NameHit?>(null)
    val favPick = _favPick.asStateFlow()
    private val _favError = MutableStateFlow<String?>(null)
    val favError = _favError.asStateFlow()
    private var favJob: kotlinx.coroutines.Job? = null

    init { load() }

    fun load() {
        viewModelScope.launch { _briefing.runLoad { repository.dailyBriefing(null, null) } }
        loadChallenge()
        loadFavorites()
    }

    fun loadChallenge() {
        viewModelScope.launch { _challenge.runLoad { repository.dailyChallenge(OWNER_KEY) } }
        viewModelScope.launch { runCatching { repository.challengeHistory(OWNER_KEY) }.onSuccess { _history.value = it.data } }
    }

    fun loadFavorites() {
        viewModelScope.launch { _favorites.runLoad { repository.favorites(OWNER_KEY) } }
        viewModelScope.launch { _feed.runLoad { repository.feed(OWNER_KEY) } }
    }

    fun setFavType(v: String) {
        _favType.value = v
        _favId.value = ""
        _favHits.value = emptyList()
        _favPick.value = null
    }

    fun setFavId(v: String) {
        _favId.value = v
        _favPick.value = null
        _favError.value = null
        favJob?.cancel()
        val text = v.trim()
        if (text.length < 2) { _favHits.value = emptyList(); return }
        favJob = viewModelScope.launch {
            runCatching { repository.searchNames(text, 6) }
                .onSuccess { r -> _favHits.value = if (_favType.value == "team") teamHits(r) else playerHits(r) }
                .onFailure { _favHits.value = emptyList() }
        }
    }

    fun pickFavorite(hit: NameHit) {
        _favPick.value = hit
        _favId.value = hit.label
        _favHits.value = emptyList()
        _favError.value = null
    }

    fun submitAnswer(option: String) {
        val c = _challenge.value.data ?: return
        if (_answer.value != null || _answerBusy.value) return
        _answerBusy.value = true
        _answerError.value = null
        viewModelScope.launch {
            try {
                _answer.value = repository.dailyAnswer(OWNER_KEY, c.date, option)
                loadChallenge()
            } catch (e: Exception) {
                _answerError.value = e.userMessage()
            } finally {
                _answerBusy.value = false
            }
        }
    }

    fun addFavorite() {
        val hit = _favPick.value
        if (hit == null) {
            _favError.value = "Search a player or team by name and pick one from the list."
            return
        }
        _favError.value = null
        viewModelScope.launch {
            try {
                repository.addFavorite(OWNER_KEY, _favType.value, hit.id.toString(), hit.label)
                _favId.value = ""
                _favHits.value = emptyList()
                _favPick.value = null
                loadFavorites()
            } catch (e: Exception) {
                _favError.value = e.userMessage()
            }
        }
    }

    fun removeFavorite(id: Int) {
        viewModelScope.launch {
            try {
                repository.removeFavorite(OWNER_KEY, id)
                loadFavorites()
            } catch (e: Exception) {
                _favError.value = e.userMessage()
            }
        }
    }
}

@Composable
fun DailyScreen(viewModel: DailyViewModel, onBack: () -> Unit, onOpenMatch: (Int) -> Unit, onOpenPlayer: (Int) -> Unit) {
    val briefing by viewModel.briefing.collectAsStateWithLifecycle()
    val challenge by viewModel.challenge.collectAsStateWithLifecycle()
    val history by viewModel.history.collectAsStateWithLifecycle()
    val answer by viewModel.answer.collectAsStateWithLifecycle()
    val answerBusy by viewModel.answerBusy.collectAsStateWithLifecycle()
    val answerError by viewModel.answerError.collectAsStateWithLifecycle()
    val favorites by viewModel.favorites.collectAsStateWithLifecycle()
    val feed by viewModel.feed.collectAsStateWithLifecycle()
    val favType by viewModel.favType.collectAsStateWithLifecycle()
    val favId by viewModel.favId.collectAsStateWithLifecycle()
    val favHits by viewModel.favHits.collectAsStateWithLifecycle()
    val favError by viewModel.favError.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Daily Discovery", subtitle = "Today in cricket, challenge, favourites and feed", onBack = onBack) }
        item { OfflineBanner(fromCache = briefing.fromCache, cachedAt = briefing.cachedAt) }

        // ------------------------------------------------------------ briefing
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("On this day · ${briefing.data?.date ?: ""}")
                if (briefing.loading && briefing.data == null) {
                    LoadingView("Loading the day…")
                } else if (briefing.error != null && briefing.data == null) {
                    ErrorView(message = briefing.error ?: "", onRetry = { viewModel.load() })
                }
                briefing.data?.let { b ->
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        TagLine(b.recordType ?: "OFFICIAL", "${b.resultsCount} results")
                        b.dateUtcNote?.let { NoteLine(it) }
                        NoteLine(b.coverage?.note)
                    }
                }
            }
        }
        briefing.data?.let { b ->
            if (b.results.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Results")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            b.results.forEach { r ->
                                TapRow(
                                    title = "${r.team1 ?: "Team 1"} vs ${r.team2 ?: "Team 2"}",
                                    detail = listOfNotNull(
                                        matchTypeLabel(r.matchType),
                                        genderLabel(r.gender),
                                        r.outcomeText ?: r.outcomeResult,
                                        r.event,
                                    ).joinToString(" · "),
                                    onClick = { if (r.matchId > 0) onOpenMatch(r.matchId) },
                                )
                            }
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Historical notes")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        val h = b.historicalNotes
                        FactRow("Matches on record for this date", h.matchesOnRecord.toString())
                        FactRow("Years with matches", h.yearsWithMatches.toString())
                        FactRow("Earliest and latest year", listOfNotNull(h.earliestYear, h.latestYear).joinToString(" to "))
                        NoteLine(h.note)
                        NoteLine(b.upcomingMatches.reason ?: b.upcomingMatches.status)
                    }
                }
            }
            if (b.recordsSpotlight.recordWatch.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Milestone spotlight")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            b.recordsSpotlight.recordWatch.forEach { w ->
                                TapRow(
                                    title = "${w.playerName} · ${w.metric}",
                                    detail = "${w.current} now · milestone ${w.milestone} · ${w.remaining} to go",
                                    onClick = { if (w.playerId > 0) onOpenPlayer(w.playerId) },
                                )
                            }
                            NoteLine(b.recordsSpotlight.watchNote)
                        }
                    }
                }
            }
        }

        // ----------------------------------------------------------- challenge
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Daily challenge")
                when {
                    challenge.loading && challenge.data == null -> LoadingView("Loading the challenge…")
                    challenge.data == null -> ErrorView(message = challenge.error ?: "", onRetry = { viewModel.loadChallenge() })
                    else -> {
                        val c = challenge.data!!
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            TagLine((c.kind ?: "challenge").replace('_', ' ').uppercase(), c.topic ?: "cricket", c.difficulty ?: "medium")
                            Spacer(Modifier.height(6.dp))
                            Text(text = c.question, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface)
                            c.clues.forEach { clue -> NoteLine("• $clue") }
                            Spacer(Modifier.height(6.dp))
                            val locked = answer != null || c.attempt != null
                            if (!locked) {
                                c.options.forEach { option ->
                                    SelectablePill(text = option, selected = false, onClick = { if (!answerBusy) viewModel.submitAnswer(option) })
                                }
                            }
                            val attempt = c.attempt
                            when {
                                answer != null -> {
                                    TagLine(if (answer?.correct == true) "CORRECT" else "NOT QUITE")
                                    FactRow("Correct answer", answer?.correctAnswer ?: "—")
                                    FactRow("Streak", (answer?.streak ?: 0).toString())
                                    NoteLine(answer?.explanation)
                                }
                                attempt != null -> {
                                    TagLine(if (attempt.correct) "CORRECT" else "ANSWERED")
                                    NoteLine("Your answer today: ${attempt.answerGiven ?: "—"}")
                                }
                            }
                            NoteLine(c.method)
                        }
                        if (answerError != null) {
                            Spacer(Modifier.height(4.dp))
                            Text(text = answerError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                        }
                    }
                }
            }
        }
        history?.let { h ->
            if (h.attempts.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Your recent attempts")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            h.attempts.take(10).forEach { a ->
                                TapRow(
                                    title = formatDate(a.date),
                                    detail = "${a.kind?.replace('_', ' ') ?: "challenge"} · answered ${a.answerGiven ?: "—"}",
                                    trailing = if (a.correct) "Right" else "Wrong",
                                )
                            }
                        }
                    }
                }
            }
        }

        // ---------------------------------------------------------- favourites
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Favourites")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text(text = "Search a player or team by name.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(6.dp))
                    LazyRow {
                        item { SelectablePill(text = "Player", selected = favType == "player", onClick = { viewModel.setFavType("player") }) }
                        item { SelectablePill(text = "Team", selected = favType == "team", onClick = { viewModel.setFavType("team") }) }
                    }
                    Spacer(Modifier.height(4.dp))
                    NameSearchField(
                        label = if (favType == "team") "Search team by name" else "Search player by name",
                        query = favId,
                        onQueryChange = { viewModel.setFavId(it) },
                        hits = favHits,
                        onPick = { viewModel.pickFavorite(it) },
                    )
                    Spacer(Modifier.height(6.dp))
                    SecondaryActionButton(text = "Add favourite", onClick = { viewModel.addFavorite() })
                    if (favError != null) {
                        Spacer(Modifier.height(4.dp))
                        Text(text = favError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                    Spacer(Modifier.height(8.dp))
                    val favs = favorites.data?.favorites ?: emptyList()
                    if (favs.isEmpty()) {
                        NoteLine("No favourites saved yet.")
                    }
                    favs.forEach { f ->
                        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                            Column(modifier = Modifier.weight(1f)) {
                                TapRow(
                                    title = f.label.ifBlank { "${f.entityType} ${f.entityId}" },
                                    detail = f.entityType.replaceFirstChar { it.uppercase() },
                                    onClick = {
                                        val id = f.entityId.toIntOrNull() ?: 0
                                        if (id > 0 && f.entityType == "player") onOpenPlayer(id)
                                    },
                                )
                            }
                            SecondaryActionButton(text = "Remove", onClick = { viewModel.removeFavorite(f.id) })
                        }
                    }
                    favorites.data?.feedNote?.let { NoteLine(it) }
                }
            }
        }

        // ---------------------------------------------------------------- feed
        feed.data?.let { f ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Your feed")
                    KrikoraCard(padding = PaddingValues(10.dp)) {
                        Text(
                            text = "${f.favoritesCount} favourites drive this feed.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        if (f.items.isEmpty()) NoteLine(f.note ?: "Add favourites to build your feed.")
                        f.items.forEach { item ->
                            TapRow(
                                title = item.teamName ?: item.playerName ?: item.kind.replace('_', ' '),
                                detail = item.text ?: item.kind.replace('_', ' '),
                                onClick = {
                                    val pid = item.playerId ?: 0
                                    if (pid > 0) onOpenPlayer(pid)
                                },
                            )
                        }
                        NoteLine(f.note)
                    }
                }
            }
        }
    }
}
