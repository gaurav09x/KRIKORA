package com.krikora.app.feature.statistics

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.ChaseResponse
import com.krikora.app.core.network.CompareResponse
import com.krikora.app.core.network.FallOfWicketsResponse
import com.krikora.app.core.network.LeaderRow
import com.krikora.app.core.network.PartnershipsResponse
import com.krikora.app.core.network.RunRateResponse
import com.krikora.app.core.network.TrendsResponse
import com.krikora.app.core.network.PlayerListItem
import com.krikora.app.core.network.RecordsResponse
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.dec
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.phaseLabel
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class StatisticsUiState(
    val mode: Int = 0, // 0 players, 1 compare, 2 records, 3 analysis
    val matchCategory: String = "international", // international, league, domestic
    val category: String = "batting",
    val metric: String = "runs",
    val format: String? = null,
    val recordKey: String = "most_runs",
    val era: String = "",
    val gender: String? = null,
    val phase: String? = null,
    val loading: Boolean = true,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val rows: List<LeaderRow> = emptyList(),
    val note: String? = null,
    val records: RecordsResponse? = null,
    // compare mode
    val compareQuery: String = "",
    val compareCandidates: List<PlayerListItem> = emptyList(),
    val compareSearching: Boolean = false,
    val compareSelected: List<PlayerListItem> = emptyList(),
    val compareLoading: Boolean = false,
    val compareError: String? = null,
    val compareResult: CompareResponse? = null,
    val compareEras: List<String> = emptyList(),
    // analysis mode
    val moreKey: String = "partnerships",
    val partnerships: PartnershipsResponse? = null,
    val fallOfWickets: FallOfWicketsResponse? = null,
    val chase: ChaseResponse? = null,
    val runRate: RunRateResponse? = null,
    val trends: TrendsResponse? = null,
)

class StatisticsViewModel(private val repository: CricketRepository) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(StatisticsUiState())
    val state = _state.asStateFlow()
    private var compareSearchJob: Job? = null

    init {
        loadLeaders()
    }

    fun setMode(mode: Int) {
        _state.value = _state.value.copy(mode = mode)
        when (mode) {
            2 -> loadRecords()
            0 -> loadLeaders()
            3 -> loadAnalysis()
            else -> loadCompareEras()
        }
    }

    fun setMoreKey(key: String) {
        if (_state.value.moreKey == key) return
        _state.value = _state.value.copy(moreKey = key)
        loadAnalysis()
    }

    fun setMatchCategory(matchCategory: String) {
        if (_state.value.matchCategory == matchCategory) return
        _state.value = _state.value.copy(matchCategory = matchCategory, era = "")
        when (_state.value.mode) {
            2 -> loadRecords()
            1 -> loadCompareEras()
            3 -> loadAnalysis()
            else -> loadLeaders()
        }
    }

    fun setRecordKey(key: String) {
        _state.value = _state.value.copy(recordKey = key)
    }

    fun setEra(era: String) {
        if (_state.value.era == era) return
        _state.value = _state.value.copy(era = era)
        if (_state.value.mode == 2) loadRecords() else _state.value = _state.value.copy(compareResult = null)
    }

    fun setCategory(category: String) {
        val defaultMetric = if (category == "batting") "runs" else "wickets"
        _state.value = _state.value.copy(category = category, metric = defaultMetric, phase = null)
        loadLeaders()
    }

    fun setMetric(metric: String) {
        _state.value = _state.value.copy(metric = metric)
        loadLeaders()
    }

    fun setFormat(format: String?) {
        if (_state.value.mode == 2) {
            _state.value = _state.value.copy(format = format)
            loadRecords()
            return
        }
        val currentPhase = _state.value.phase
        val keepPhase = format != null && format != "Test" && currentPhase != null
        _state.value = _state.value.copy(format = format, phase = if (keepPhase) currentPhase else null)
        when (_state.value.mode) {
            1 -> loadCompareEras()
            2 -> loadRecords()
            3 -> loadAnalysis()
            else -> loadLeaders()
        }
    }

    fun setGender(gender: String?) {
        _state.value = _state.value.copy(gender = gender)
        when (_state.value.mode) {
            2 -> loadRecords()
            1 -> loadCompareEras()
            3 -> loadAnalysis()
            else -> loadLeaders()
        }
    }

    fun loadAnalysis() {
        val s = _state.value
        _state.value = s.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                when (s.moreKey) {
                    "partnerships" -> {
                        val r = repository.partnerships(s.format, s.gender, s.matchCategory)
                        _state.value = _state.value.copy(loading = false, error = null, partnerships = r.data, fromCache = r.fromCache, cachedAt = r.cachedAt)
                    }
                    "fow" -> {
                        val r = repository.fallOfWickets(s.format, s.gender, s.matchCategory)
                        _state.value = _state.value.copy(loading = false, error = null, fallOfWickets = r.data, fromCache = r.fromCache, cachedAt = r.cachedAt)
                    }
                    "chase" -> {
                        val r = repository.chase(s.format, s.gender, s.matchCategory)
                        _state.value = _state.value.copy(loading = false, error = null, chase = r.data, fromCache = r.fromCache, cachedAt = r.cachedAt)
                    }
                    "runrate" -> {
                        val r = repository.runRateByOver(s.format, s.gender, s.matchCategory)
                        _state.value = _state.value.copy(loading = false, error = null, runRate = r.data, fromCache = r.fromCache, cachedAt = r.cachedAt)
                    }
                    else -> {
                        val r = repository.seasonTrends(s.format, s.gender, s.matchCategory)
                        _state.value = _state.value.copy(loading = false, error = null, trends = r.data, fromCache = r.fromCache, cachedAt = r.cachedAt)
                    }
                }
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }

    fun setPhase(phase: String?) {
        _state.value = _state.value.copy(phase = phase)
        loadLeaders()
    }

    fun loadLeaders() {
        val s = _state.value
        _state.value = s.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                val result = repository.leaders(
                    category = s.category,
                    metric = s.metric,
                    format = s.format,
                    gender = s.gender,
                    phase = s.phase,
                    matchCategory = s.matchCategory,
                )
                _state.value = _state.value.copy(
                    loading = false,
                    error = null,
                    rows = result.data.items,
                    note = result.data.note,
                    fromCache = result.fromCache,
                    cachedAt = result.cachedAt,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage(), rows = emptyList())
            }
        }
    }

    fun loadRecords() {
        val s = _state.value
        _state.value = s.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                val (dateFrom, dateTo) = eraRange(s.era)
                val result = repository.records(
                    format = s.format,
                    limit = 10,
                    category = s.matchCategory,
                    gender = s.gender,
                    dateFrom = dateFrom,
                    dateTo = dateTo,
                )
                if (s.era.isNotEmpty() && result.data.eras.isNotEmpty() && s.era !in result.data.eras) {
                    _state.value = _state.value.copy(loading = false, era = "")
                    loadRecords()
                    return@launch
                }
                _state.value = _state.value.copy(
                    loading = false,
                    error = null,
                    records = result.data,
                    fromCache = result.fromCache,
                    cachedAt = result.cachedAt,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }

    // ------------------------------------------------------------ compare
    fun onCompareQueryChange(value: String) {
        _state.value = _state.value.copy(compareQuery = value)
        compareSearchJob?.cancel()
        val q = value.trim()
        if (q.isEmpty()) {
            _state.value = _state.value.copy(compareCandidates = emptyList(), compareError = null, compareSearching = false)
            return
        }
        compareSearchJob = viewModelScope.launch {
            delay(300)
            runCompareSearch(q)
        }
    }

    fun searchComparePlayers() {
        val q = _state.value.compareQuery.trim()
        if (q.isEmpty()) {
            _state.value = _state.value.copy(compareError = "Type a player name.")
            return
        }
        if (_state.value.compareSelected.size >= 2) {
            _state.value = _state.value.copy(compareError = "Two players are already selected. Remove one first.")
            return
        }
        compareSearchJob?.cancel()
        compareSearchJob = viewModelScope.launch { runCompareSearch(q) }
    }

    private suspend fun runCompareSearch(q: String) {
        _state.value = _state.value.copy(compareSearching = true, compareError = null)
        try {
            val result = repository.players(q = q, page = 1, gender = _state.value.gender)
            _state.value = _state.value.copy(compareSearching = false, compareCandidates = result.data.items.take(8), compareError = null)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            _state.value = _state.value.copy(compareSearching = false, compareError = e.userMessage())
        }
    }

    fun addComparePlayer(player: PlayerListItem) {
        val selected = _state.value.compareSelected
        if (selected.any { it.id == player.id } || selected.size >= 2) return
        _state.value = _state.value.copy(
            compareSelected = selected + player,
            compareCandidates = emptyList(),
            compareQuery = "",
            compareResult = null,
            compareError = null,
        )
    }

    fun removeComparePlayer(id: Int) {
        _state.value = _state.value.copy(
            compareSelected = _state.value.compareSelected.filterNot { it.id == id },
            compareResult = null,
        )
    }

    fun runCompare() {
        val s = _state.value
        val ids = s.compareSelected.map { it.id }
        if (ids.size < 2) {
            _state.value = s.copy(compareError = "Pick two players to compare.")
            return
        }
        _state.value = s.copy(compareLoading = true, compareError = null)
        val (dateFrom, dateTo) = eraRange(s.era)
        viewModelScope.launch {
            try {
                val result = repository.comparePlayers(ids, s.format, s.matchCategory, s.gender, dateFrom, dateTo)
                _state.value = _state.value.copy(compareLoading = false, compareResult = result.data, compareError = null)
            } catch (e: Exception) {
                _state.value = _state.value.copy(compareLoading = false, compareError = e.userMessage())
            }
        }
    }

    fun loadCompareEras() {
        val s = _state.value
        viewModelScope.launch {
            try {
                val eras = repository.recordEras(s.format, s.gender, s.matchCategory)
                _state.value = _state.value.copy(compareEras = eras, era = s.era.takeIf { it in eras } ?: "")
            } catch (e: Exception) {
                _state.value = _state.value.copy(compareEras = emptyList())
            }
        }
    }
}

@Composable
fun StatisticsScreen(viewModel: StatisticsViewModel, onOpenPlayer: (Int) -> Unit, onOpenMatch: (Int) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 28.dp)) {
        item {
            ScreenHeader(title = "Statistics", subtitle = "Player stats, records and comparison")
        }
        item {
            Row(modifier = Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                SelectablePill("Players", state.mode == 0) { viewModel.setMode(0) }
                SelectablePill("Records", state.mode == 2) { viewModel.setMode(2) }
                SelectablePill("Compare", state.mode == 1) { viewModel.setMode(1) }
                SelectablePill("Analysis", state.mode == 3) { viewModel.setMode(3) }
            }
        }
        item { FilterLabel("Match category") }
        item {
            Row(modifier = Modifier.padding(horizontal = 16.dp, vertical = 2.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                SelectablePill("International", state.matchCategory == "international") { viewModel.setMatchCategory("international") }
                SelectablePill("League", state.matchCategory == "league") { viewModel.setMatchCategory("league") }
                SelectablePill("Domestic", state.matchCategory == "domestic") { viewModel.setMatchCategory("domestic") }
            }
        }

        if (state.mode == 0) {
            item { FilterLabel("Type") }
            item {
                Row(modifier = Modifier.padding(horizontal = 16.dp, vertical = 2.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SelectablePill("Batting", state.category == "batting") { viewModel.setCategory("batting") }
                    SelectablePill("Bowling", state.category == "bowling") { viewModel.setCategory("bowling") }
                }
            }
            item { FilterLabel("Stat") }
            val metrics = if (state.category == "batting") {
                listOf("runs" to "Most runs", "average" to "Best average", "strike_rate" to "Best strike rate", "hundreds" to "Most 100s", "fifties" to "Most 50s", "sixes" to "Most sixes", "fours" to "Most fours", "high_score" to "Highest score")
            } else {
                listOf("wickets" to "Most wickets", "economy" to "Best economy", "average" to "Best average", "strike_rate" to "Best strike rate", "maidens" to "Most maidens", "dots" to "Most dot balls")
            }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    items(metrics.size) { index ->
                        SelectablePill(metrics[index].second, state.metric == metrics[index].first) { viewModel.setMetric(metrics[index].first) }
                    }
                }
            }
            item { FilterLabel("Format") }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    item { SelectablePill("All formats", state.format == null) { viewModel.setFormat(null) } }
                    item { SelectablePill("Test", state.format == "Test") { viewModel.setFormat("Test") } }
                    item { SelectablePill("ODI", state.format == "ODI") { viewModel.setFormat("ODI") } }
                    item { SelectablePill("T20", state.format == "T20") { viewModel.setFormat("T20") } }
                }
            }
            item { FilterLabel("Gender") }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    item { SelectablePill("All", state.gender == null) { viewModel.setGender(null) } }
                    item { SelectablePill("Men", state.gender == "male") { viewModel.setGender("male") } }
                    item { SelectablePill("Women", state.gender == "female") { viewModel.setGender("female") } }
                }
            }
            if (state.category == "bowling" && (state.format == "T20" || state.format == "ODI")) {
                item { FilterLabel("Phase") }
                item {
                    LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                        item { SelectablePill("Full innings", state.phase == null) { viewModel.setPhase(null) } }
                        item { SelectablePill("Powerplay", state.phase == "powerplay") { viewModel.setPhase("powerplay") } }
                        item { SelectablePill("Middle", state.phase == "middle") { viewModel.setPhase("middle") } }
                        item { SelectablePill("Death", state.phase == "death") { viewModel.setPhase("death") } }
                    }
                }
            }
            if (state.gender == "female") {
                item { StatsNote("Women's match data starts in 2003. Most earlier matches are missing.") }
            }
            if (state.metric == "average" || state.metric == "strike_rate") {
                item { StatsNote("Average and strike rate lists need at least 20 innings.") }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt)
                    if (state.loading) {
                        LoadingView("Calculating player stats…")
                    } else if (state.error != null) {
                        ErrorView(message = state.error ?: "", onRetry = { viewModel.loadLeaders() })
                    } else if (state.rows.isEmpty()) {
                        Text(
                            text = "No qualifying players for this filter. Phase leaderboards need at least 30 balls in the phase.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(vertical = 16.dp),
                        )
                    } else {
                        SectionTitle(
                            text = buildString {
                                append(metrics.firstOrNull { it.first == state.metric }?.second ?: state.metric)
                                append(" · ")
                                append(categoryLabel(state.matchCategory))
                                append(" · ")
                                append(state.format ?: "All formats")
                                state.gender?.let { append(" · ${it.replaceFirstChar { c -> c.uppercase() }}") }
                                state.phase?.let { append(" · ${phaseLabel(it)}") }
                            }
                        )
                        LeaderTable(rows = state.rows, metric = state.metric, category = state.category, onOpenPlayer = onOpenPlayer)
                        if (!state.note.isNullOrBlank()) {
                            Spacer(Modifier.height(8.dp))
                            Text(text = state.note ?: "", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        } else if (state.mode == 2) {
            item { FilterLabel("Format") }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    item { SelectablePill("All formats", state.format == null) { viewModel.setFormat(null) } }
                    item { SelectablePill("Test", state.format == "Test") { viewModel.setFormat("Test") } }
                    item { SelectablePill("ODI", state.format == "ODI") { viewModel.setFormat("ODI") } }
                    item { SelectablePill("T20", state.format == "T20") { viewModel.setFormat("T20") } }
                }
            }
            item { FilterLabel("Gender") }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    item { SelectablePill("All", state.gender == null) { viewModel.setGender(null) } }
                    item { SelectablePill("Men", state.gender == "male") { viewModel.setGender("male") } }
                    item { SelectablePill("Women", state.gender == "female") { viewModel.setGender("female") } }
                }
            }
            if (state.gender == "female") {
                item { StatsNote("Women's match data starts in 2003. Most earlier matches are missing.") }
            }
            val eraOptions = listOf("" to "All time") +
                (state.records?.eras?.takeIf { it.isNotEmpty() }?.map { it to it } ?: STAT_ERAS.filter { it.first.isNotEmpty() })
            item { FilterLabel("Era") }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    eraOptions.forEach { (id, label) ->
                        item { SelectablePill(label, state.era == id) { viewModel.setEra(id) } }
                    }
                }
            }
            categoryCoverageNote(state.matchCategory)?.let { note ->
                item {
                    Text(
                        text = note,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                    )
                }
            }
            item { FilterLabel("Record") }
            item {
                KrikoraCard(modifier = Modifier.padding(horizontal = 16.dp), padding = PaddingValues(vertical = 4.dp)) {
                    RECORD_TOPICS.forEach { (key, label) ->
                        val selected = state.recordKey == key
                        Row(
                            modifier = Modifier.fillMaxWidth().clickable { viewModel.setRecordKey(key) }.padding(vertical = 8.dp, horizontal = 4.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                text = label,
                                style = MaterialTheme.typography.bodyMedium,
                                color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
                                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
                                modifier = Modifier.weight(1f),
                            )
                            if (selected) Text(text = "Selected", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary)
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt)
                    if (state.loading) {
                        LoadingView("Loading records…")
                    } else if (state.error != null && state.records == null) {
                        ErrorView(message = state.error ?: "", onRetry = { viewModel.loadRecords() })
                    }
                }
            }
            val rec = state.records
            if (rec != null && !state.loading && state.error == null) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        Text(
                            text = rec.note ?: "Records are computed from stored match data only. They are not an official ICC record list.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(bottom = 6.dp),
                        )
                        val runsDetail = { inns: Int?, runs: Int? -> "${inns ?: 0} inns · ${runs ?: 0} runs" }
                        when (state.recordKey) {
                            "most_runs" -> LeaderRecordsBoard("Most runs", rec.most_runs, { it.runs }, { "${it.innings ?: 0} inns · avg ${dec(it.average)} · SR ${dec(it.strikeRate, 1)}" }, onOpenPlayer, onOpenMatch)
                            "most_wickets" -> LeaderRecordsBoard("Most wickets", rec.most_wickets, { it.wickets }, { "${it.overs ?: "0.0"} ov · econ ${dec(it.economy)} · avg ${dec(it.average)}" }, onOpenPlayer, onOpenMatch)
                            "highest_scores" -> RecordsBoard("Highest individual scores", rec.highest_scores.map { RecordRow(playerId = it.playerId, matchId = it.matchId, name = it.player, detail = matchDetail(it.opponent, it.matchType, it.matchDate, it.competition), value = it.scoreText) }, onOpenPlayer, onOpenMatch)
                            "best_bowling" -> RecordsBoard("Best bowling figures", rec.best_bowling.map { RecordRow(playerId = it.playerId, matchId = it.matchId, name = it.player, detail = matchDetail(it.opponent, it.matchType, it.matchDate, it.competition), value = it.figures) }, onOpenPlayer, onOpenMatch)
                            "most_sixes" -> LeaderRecordsBoard("Most sixes", rec.most_sixes, { it.sixes }, { runsDetail(it.innings, it.runs) }, onOpenPlayer, onOpenMatch)
                            "most_fours" -> LeaderRecordsBoard("Most fours", rec.most_fours, { it.fours }, { runsDetail(it.innings, it.runs) }, onOpenPlayer, onOpenMatch)
                            "most_hundreds" -> LeaderRecordsBoard("Most hundreds", rec.most_hundreds, { it.hundreds }, { runsDetail(it.innings, it.runs) }, onOpenPlayer, onOpenMatch)
                            "most_fifties" -> LeaderRecordsBoard("Most fifties", rec.most_fifties, { it.fifties }, { runsDetail(it.innings, it.runs) }, onOpenPlayer, onOpenMatch)
                            "most_ducks" -> LeaderRecordsBoard("Most ducks", rec.most_ducks, { it.ducks }, { "${it.innings ?: 0} inns" }, onOpenPlayer, onOpenMatch)
                            "most_catches" -> RecordsBoard("Most catches", rec.most_catches.map { countRow(it.playerId, it.playerName, "catches in stored matches", it.value) }, onOpenPlayer, onOpenMatch)
                            "most_stumpings" -> RecordsBoard("Most stumpings", rec.most_stumpings.map { countRow(it.playerId, it.playerName, "stumpings in stored matches", it.value) }, onOpenPlayer, onOpenMatch)
                            "most_player_of_match" -> RecordsBoard("Most player of the match awards", rec.most_player_of_match.map { countRow(it.playerId, it.playerName, "player of the match awards", it.value) }, onOpenPlayer, onOpenMatch)
                            "highest_team_totals" -> RecordsBoard("Highest team totals", rec.highest_team_totals.map { matchRow(it.matchId, it.team, matchDetail(it.opponent, it.matchType, it.matchDate, it.competition, it.overs), it.scoreText) }, onOpenPlayer, onOpenMatch)
                            "biggest_wins_runs" -> RecordsBoard("Biggest wins by runs", rec.biggest_wins_runs.map { matchRow(it.matchId, it.team, matchDetail(it.opponent, it.matchType, it.matchDate, it.competition), it.margin) }, onOpenPlayer, onOpenMatch)
                            "biggest_wins_wickets" -> RecordsBoard("Biggest wins by wickets", rec.biggest_wins_wickets.map { matchRow(it.matchId, it.team, matchDetail(it.opponent, it.matchType, it.matchDate, it.competition), it.margin) }, onOpenPlayer, onOpenMatch)
                        }
                    }
                }
            }
        } else if (state.mode == 3) {
            item { FilterLabel("Format") }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    item { SelectablePill("All formats", state.format == null) { viewModel.setFormat(null) } }
                    item { SelectablePill("Test", state.format == "Test") { viewModel.setFormat("Test") } }
                    item { SelectablePill("ODI", state.format == "ODI") { viewModel.setFormat("ODI") } }
                    item { SelectablePill("T20", state.format == "T20") { viewModel.setFormat("T20") } }
                }
            }
            item { FilterLabel("Gender") }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    item { SelectablePill("All", state.gender == null) { viewModel.setGender(null) } }
                    item { SelectablePill("Men", state.gender == "male") { viewModel.setGender("male") } }
                    item { SelectablePill("Women", state.gender == "female") { viewModel.setGender("female") } }
                }
            }
            if (state.gender == "female") {
                item { StatsNote("Women's match data starts in 2003. Most earlier matches are missing.") }
            }
            item { FilterLabel("Analysis") }
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    ANALYSIS_KEYS.forEach { (key, label) ->
                        item { SelectablePill(label, state.moreKey == key) { viewModel.setMoreKey(key) } }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt)
                    if (state.loading) {
                        LoadingView("Calculating analysis…")
                    } else if (state.error != null) {
                        ErrorView(message = state.error ?: "", onRetry = { viewModel.loadAnalysis() })
                    }
                }
            }
            if (!state.loading && state.error == null) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        when (state.moreKey) {
                            "partnerships" -> {
                                val d = state.partnerships
                                SectionTitle("Highest partnerships · ${categoryLabel(state.matchCategory)} · ${state.format ?: "All formats"}")
                                KrikoraCard(padding = PaddingValues(10.dp)) {
                                    (d?.items ?: emptyList()).forEachIndexed { i, p ->
                                        Row(
                                            modifier = Modifier.fillMaxWidth().clickable { onOpenMatch(p.matchId) }.padding(vertical = 6.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                        ) {
                                            Text(
                                                text = (if (p.rank > 0) p.rank else i + 1).toString(),
                                                style = MaterialTheme.typography.labelLarge,
                                                color = MaterialTheme.colorScheme.primary,
                                                textAlign = TextAlign.Center,
                                                modifier = Modifier.width(26.dp),
                                            )
                                            Column(modifier = Modifier.weight(1f)) {
                                                Text(
                                                    text = "${p.batter1} & ${p.batter2}",
                                                    style = MaterialTheme.typography.titleSmall,
                                                    color = MaterialTheme.colorScheme.onSurface,
                                                    fontWeight = FontWeight.SemiBold,
                                                    maxLines = 1,
                                                    overflow = TextOverflow.Ellipsis,
                                                )
                                                Text(
                                                    text = "${p.team} vs ${p.opponent} · ${p.matchType ?: ""} · ${formatDate(p.matchDate)}",
                                                    style = MaterialTheme.typography.labelSmall,
                                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                                    maxLines = 1,
                                                    overflow = TextOverflow.Ellipsis,
                                                )
                                            }
                                            Text(
                                                text = "${p.runs}${if (p.unbroken) "*" else ""}",
                                                style = MaterialTheme.typography.titleMedium,
                                                color = MaterialTheme.colorScheme.onSurface,
                                            )
                                        }
                                    }
                                }
                                AnalysisNote(d?.note)
                            }
                            "fow" -> {
                                val d = state.fallOfWickets
                                SectionTitle("Average score at each wicket")
                                KrikoraCard(padding = PaddingValues(10.dp)) {
                                    (d?.byWicket ?: emptyList()).forEach { w ->
                                        ValueRow("Wicket ${w.wicket} (${w.sampleSize} inns)", "${dec(w.averageScore)} runs · low ${w.lowestScore} · high ${w.highestScore}")
                                    }
                                }
                                SectionTitle("Lowest scores at 5 wickets down")
                                KrikoraCard(padding = PaddingValues(10.dp)) {
                                    (d?.collapses ?: emptyList()).forEach { c ->
                                        ValueRow("${c.team} ${c.score}/${c.wicket}", "${c.opponent} · ${c.matchType ?: ""} · ${formatDate(c.matchDate)}") { onOpenMatch(c.matchId) }
                                    }
                                }
                                AnalysisNote(d?.note)
                            }
                            "chase" -> {
                                val d = state.chase
                                val sm = d?.summary
                                if (sm != null) {
                                    SectionTitle("Chasing vs defending · ${categoryLabel(state.matchCategory)}")
                                    KrikoraCard(padding = PaddingValues(10.dp)) {
                                        ValueRow("Matches", sm.matches.toString())
                                        ValueRow("Bat first won", sm.batFirstWon.toString())
                                        ValueRow("Chasing won", sm.chasingWon.toString())
                                        ValueRow("Chase win %", sm.chaseWinPct?.let { "${dec(it, 1)}%" } ?: "—")
                                        ValueRow("Average first-innings total", sm.averageFirstInningsTotal?.let { dec(it, 0) } ?: "—")
                                    }
                                    SectionTitle("By team")
                                    KrikoraCard(padding = PaddingValues(10.dp)) {
                                        d.teams.take(20).forEach { t ->
                                            ValueRow(t.team, "Bat 1st ${t.batFirstWon}/${t.batFirstPlayed} · Chase ${t.chasingWon}/${t.chasingPlayed}")
                                        }
                                    }
                                }
                                AnalysisNote(d?.note)
                            }
                            "runrate" -> {
                                val d = state.runRate
                                val overs = d?.overs ?: emptyList()
                                if (overs.isEmpty()) {
                                    Text("No ball-by-ball deliveries for this scope.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                } else {
                                    SectionTitle("Average score at end of over · ${d?.sampleInnings ?: 0} innings")
                                    KrikoraCard(padding = PaddingValues(10.dp)) {
                                        val maxEnd = overs.maxOfOrNull { it.averageScoreAtEnd } ?: 1.0
                                        overs.forEach { o -> BarRow("Over ${o.over}", o.averageScoreAtEnd, maxEnd, dec(o.averageScoreAtEnd)) }
                                    }
                                    SectionTitle("Average runs per over")
                                    KrikoraCard(padding = PaddingValues(10.dp)) {
                                        val maxRuns = overs.maxOfOrNull { it.averageRuns } ?: 1.0
                                        overs.forEach { o -> BarRow("Over ${o.over}", o.averageRuns, maxRuns, dec(o.averageRuns)) }
                                    }
                                }
                                AnalysisNote(d?.note)
                            }
                            else -> {
                                val d = state.trends
                                val items = d?.items ?: emptyList()
                                if (items.isEmpty()) {
                                    Text("No stored seasons for this scope.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                } else {
                                    SectionTitle("Run rate by season")
                                    KrikoraCard(padding = PaddingValues(10.dp)) {
                                        val maxRr = items.maxOfOrNull { it.runRate ?: 0.0 } ?: 1.0
                                        items.takeLast(12).forEach { x ->
                                            BarRow(x.season.ifBlank { "—" }, x.runRate ?: 0.0, maxRr, dec(x.runRate))
                                        }
                                    }
                                    SectionTitle("Seasons")
                                    KrikoraCard(padding = PaddingValues(10.dp)) {
                                        items.reversed().forEach { x ->
                                            ValueRow(x.season.ifBlank { "—" }, "${x.matches} matches · RR ${dec(x.runRate)} · avg inns ${dec(x.averageInningsScore, 1)}")
                                        }
                                    }
                                }
                                AnalysisNote(d?.note)
                            }
                        }
                    }
                }
            }
        } else {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Compare two players")
                    LazyRow(contentPadding = PaddingValues(vertical = 4.dp)) {
                        item { SelectablePill("All formats", state.format == null) { viewModel.setFormat(null) } }
                        item { SelectablePill("Test", state.format == "Test") { viewModel.setFormat("Test") } }
                        item { SelectablePill("ODI", state.format == "ODI") { viewModel.setFormat("ODI") } }
                        item { SelectablePill("T20", state.format == "T20") { viewModel.setFormat("T20") } }
                    }
                    FilterLabel("Gender")
                    LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                        item { SelectablePill("All", state.gender == null) { viewModel.setGender(null) } }
                        item { SelectablePill("Men", state.gender == "male") { viewModel.setGender("male") } }
                        item { SelectablePill("Women", state.gender == "female") { viewModel.setGender("female") } }
                    }
                    val eraOptions = listOf("" to "All time") +
                        (state.compareEras.takeIf { it.isNotEmpty() }?.map { it to it } ?: STAT_ERAS.filter { it.first.isNotEmpty() })
                    FilterLabel("Era")
                    LazyRow(contentPadding = PaddingValues(vertical = 2.dp)) {
                        eraOptions.forEach { (id, label) ->
                            item { SelectablePill(label, state.era == id) { viewModel.setEra(id) } }
                        }
                    }
                    if (state.gender == "female") {
                        StatsNote("Women's match data starts in 2003. Most earlier matches are missing.")
                    }
                    OutlinedTextField(
                        value = state.compareQuery,
                        onValueChange = { viewModel.onCompareQueryChange(it) },
                        modifier = Modifier.fillMaxWidth(),
                        placeholder = { Text("Search a player by name") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { viewModel.searchComparePlayers() }),
                    )
                    Spacer(Modifier.height(6.dp))
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        SecondaryActionButton(text = if (state.compareSearching) "Searching…" else "Find player", onClick = { if (!state.compareSearching) viewModel.searchComparePlayers() })
                        if (state.compareError != null) {
                            Text(text = state.compareError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                        }
                    }
                    if (state.compareCandidates.isNotEmpty()) {
                        Spacer(Modifier.height(6.dp))
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            state.compareCandidates.forEach { candidate ->
                                Text(
                                    text = "${candidate.fullName?.takeIf { it.isNotBlank() } ?: candidate.name} · ${candidate.matches} matches",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier.fillMaxWidth().clickable { viewModel.addComparePlayer(candidate) }.padding(vertical = 8.dp, horizontal = 4.dp),
                                )
                            }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    if (state.compareSelected.isNotEmpty()) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            state.compareSelected.forEach { player ->
                                SecondaryActionButton(text = "${player.fullName?.takeIf { it.isNotBlank() } ?: player.name}  ✕", onClick = { viewModel.removeComparePlayer(player.id) })
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                    }
                    SecondaryActionButton(
                        text = if (state.compareLoading) "Comparing…" else "Compare",
                        onClick = { if (!state.compareLoading) viewModel.runCompare() },
                    )
                }
            }
            item {
                val result = state.compareResult
                if (result != null) {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Head to head comparison · ${categoryLabel(state.matchCategory)} · ${state.format ?: "All formats"}")
                        result.players.forEach { p ->
                            KrikoraCard(modifier = Modifier.padding(vertical = 5.dp), padding = PaddingValues(12.dp)) {
                                Text(text = p.player?.name ?: "Player", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                                Spacer(Modifier.height(6.dp))
                                p.batting?.let { b ->
                                    Text(
                                        text = "Batting: ${b.runs} runs · ${b.innings} inn · avg ${dec(b.average)} · SR ${dec(b.strikeRate, 1)} · HS ${b.highScore}",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                                p.bowling?.let { w ->
                                    Text(
                                        text = "Bowling: ${w.wickets} wkts · ${w.overs} ov · econ ${dec(w.economy)} · avg ${dec(w.average)}",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                            }
                        }
                        if (!result.note.isNullOrBlank()) {
                            Text(text = result.note ?: "", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
}

private val ANALYSIS_KEYS = listOf(
    "partnerships" to "Partnerships",
    "fow" to "Fall of wickets",
    "chase" to "Chasing vs defending",
    "runrate" to "Run rate by over",
    "trends" to "Season trends",
)

private val RECORD_TOPICS = listOf(
    "most_runs" to "Most runs",
    "most_wickets" to "Most wickets",
    "highest_scores" to "Highest individual scores",
    "best_bowling" to "Best bowling figures",
    "most_sixes" to "Most sixes",
    "most_fours" to "Most fours",
    "most_hundreds" to "Most hundreds",
    "most_fifties" to "Most fifties",
    "most_ducks" to "Most ducks",
    "most_catches" to "Most catches",
    "most_stumpings" to "Most stumpings",
    "most_player_of_match" to "Most player of the match awards",
    "highest_team_totals" to "Highest team totals",
    "biggest_wins_runs" to "Biggest wins by runs",
    "biggest_wins_wickets" to "Biggest wins by wickets",
)

private val STAT_ERAS = listOf("" to "All time", "1980s" to "1980s", "1990s" to "1990s", "2000s" to "2000s", "2010s" to "2010s", "2020s" to "2020s")

private fun eraRange(era: String): Pair<String?, String?> {
    val start = era.take(4).toIntOrNull() ?: return null to null
    return "$start-01-01" to "${start + 9}-12-31"
}

private fun categoryLabel(matchCategory: String): String = when (matchCategory) {
    "league" -> "League"
    "domestic" -> "Domestic"
    else -> "International"
}

private fun categoryCoverageNote(matchCategory: String): String? = when (matchCategory) {
    "league" -> "League records use stored T20 league matches only. Most seasons before 2008 are missing."
    "domestic" -> "Domestic records use stored club matches only. Many seasons before 2012 are missing."
    else -> null
}

@Composable
private fun AnalysisNote(note: String?) {
    if (!note.isNullOrBlank()) {
        Text(
            text = note ?: "",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(vertical = 8.dp),
        )
    }
}

@Composable
private fun ValueRow(label: String, value: String, onClick: (() -> Unit)? = null) {
    val base = if (onClick != null) Modifier.fillMaxWidth().clickable(onClick = onClick) else Modifier.fillMaxWidth()
    Row(modifier = base.padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
            modifier = Modifier.weight(1f),
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
        Text(text = value, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface)
    }
}

@Composable
private fun BarRow(label: String, value: Double, maxValue: Double, valueText: String) {
    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
        Row(modifier = Modifier.fillMaxWidth()) {
            Text(text = label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f))
            Text(text = valueText, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurface)
        }
        Spacer(Modifier.height(2.dp))
        Box(modifier = Modifier.fillMaxWidth().height(6.dp).background(MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(3.dp))) {
            val fraction = if (maxValue > 0.0) (value / maxValue).toFloat().coerceIn(0f, 1f) else 0f
            Box(modifier = Modifier.fillMaxWidth(fraction).height(6.dp).background(MaterialTheme.colorScheme.primary, RoundedCornerShape(3.dp)))
        }
    }
}

@Composable
private fun StatsNote(text: String) {
    Text(
        text = text,
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
    )
}

@Composable
private fun FilterLabel(text: String) {
    Text(
        text = text.uppercase(),
        style = MaterialTheme.typography.labelSmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        fontWeight = FontWeight.SemiBold,
        modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 10.dp, bottom = 2.dp),
    )
}

@Composable
private fun LeaderTable(rows: List<LeaderRow>, metric: String, category: String, onOpenPlayer: (Int) -> Unit) {
    KrikoraCard(padding = PaddingValues(10.dp)) {
        rows.forEachIndexed { index, row ->
            val value: String = if (category == "batting") {
                when (metric) {
                    "runs" -> row.runs?.toString() ?: "—"
                    "average" -> dec(row.average)
                    "strike_rate" -> dec(row.strikeRate, 1)
                    "hundreds" -> row.hundreds?.toString() ?: "—"
                    "fifties" -> row.fifties?.toString() ?: "—"
                    "sixes" -> row.sixes?.toString() ?: "—"
                    "fours" -> row.fours?.toString() ?: "—"
                    "high_score" -> row.highScore?.toString() ?: "—"
                    else -> "—"
                }
            } else {
                when (metric) {
                    "wickets" -> row.wickets?.toString() ?: "—"
                    "economy" -> dec(row.economy)
                    "average" -> dec(row.average)
                    "strike_rate" -> dec(row.strikeRate, 1)
                    "maidens" -> row.maidens?.toString() ?: "—"
                    "dots" -> row.dots?.toString() ?: "—"
                    else -> "—"
                }
            }
            val detail = if (category == "batting") {
                "${row.innings ?: 0} inn · SR ${dec(row.strikeRate, 1)} · HS ${row.highScore ?: "—"}"
            } else {
                "${row.overs ?: "0.0"} ov · Econ ${dec(row.economy)} · ${row.innings ?: 0} inn"
            }
            Row(
                modifier = Modifier.fillMaxWidth().clickable { onOpenPlayer(row.playerId) }.padding(vertical = 7.dp, horizontal = 2.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = (if (row.rank > 0) row.rank else index + 1).toString(),
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.primary,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.width(26.dp),
                )
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = row.playerName,
                        style = MaterialTheme.typography.titleSmall,
                        color = MaterialTheme.colorScheme.onSurface,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(text = detail, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                Text(text = value, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
            }
        }
    }
}

private fun matchDetail(opponent: String?, matchType: String?, matchDate: String?, competition: String?, overs: String? = null): String =
    listOfNotNull(
        competition,
        "vs ${opponent ?: "?"}",
        overs?.takeIf { it != "0.0" }?.let { "$it ov" },
        matchType,
        formatDate(matchDate),
    ).joinToString(" · ")

@Composable
private fun LeaderRecordsBoard(
    title: String,
    rows: List<LeaderRow>,
    valueOf: (LeaderRow) -> Int?,
    detailOf: (LeaderRow) -> String,
    onOpenPlayer: (Int) -> Unit,
    onOpenMatch: (Int) -> Unit,
) {
    RecordsBoard(title, rows.map { RecordRow(playerId = it.playerId, name = it.playerName, detail = detailOf(it), value = valueOf(it)?.toString() ?: "—") }, onOpenPlayer, onOpenMatch)
}

private fun countRow(playerId: Int, name: String, detail: String, value: Int) =
    RecordRow(playerId = playerId, name = name, detail = detail, value = value.toString())

private fun matchRow(matchId: Int, name: String, detail: String, value: String) =
    RecordRow(matchId = matchId, name = name, detail = detail, value = value)

private data class RecordRow(
    val name: String,
    val detail: String,
    val value: String,
    val playerId: Int? = null,
    val matchId: Int? = null,
)

@Composable
private fun RecordsBoard(title: String, rows: List<RecordRow>, onOpenPlayer: (Int) -> Unit, onOpenMatch: (Int) -> Unit) {
    if (rows.isEmpty()) return
    Column(modifier = Modifier.fillMaxWidth()) {
        SectionTitle(title, modifier = Modifier.padding(top = 8.dp))
        KrikoraCard(padding = PaddingValues(10.dp)) {
            rows.forEachIndexed { index, row ->
                Row(
                    modifier = Modifier.fillMaxWidth().clickable {
                        val matchId = row.matchId
                        if (matchId != null) onOpenMatch(matchId) else row.playerId?.let(onOpenPlayer)
                    }.padding(vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "${index + 1}",
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.width(24.dp),
                    )
                    Column(modifier = Modifier.weight(1f)) {
                        Text(text = row.name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(text = row.detail, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    Text(text = row.value, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                }
            }
        }
    }
}
