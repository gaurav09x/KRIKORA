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
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.LeaderRow
import com.krikora.app.core.network.PlayerRivalryResponse
import com.krikora.app.core.network.RivalryListResponse
import com.krikora.app.core.network.TeamRivalryResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.dec
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.pct
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class RivalryViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _list = MutableStateFlow(LoadState<RivalryListResponse>())
    val list = _list.asStateFlow()
    private val _detail = MutableStateFlow(LoadState<TeamRivalryResponse>(loading = false))
    val detail = _detail.asStateFlow()
    private val _detailOpen = MutableStateFlow(false)
    val detailOpen = _detailOpen.asStateFlow()
    private var lastPair: Pair<Int, Int>? = null
    private val _batter = MutableStateFlow("")
    val batter = _batter.asStateFlow()
    private val _bowler = MutableStateFlow("")
    val bowler = _bowler.asStateFlow()
    private val _batterHits = MutableStateFlow<List<NameHit>>(emptyList())
    val batterHits = _batterHits.asStateFlow()
    private val _bowlerHits = MutableStateFlow<List<NameHit>>(emptyList())
    val bowlerHits = _bowlerHits.asStateFlow()
    private var batterPick: NameHit? = null
    private var bowlerPick: NameHit? = null
    private var batterJob: kotlinx.coroutines.Job? = null
    private var bowlerJob: kotlinx.coroutines.Job? = null
    private val _matchup = MutableStateFlow<PlayerRivalryResponse?>(null)
    val matchup = _matchup.asStateFlow()
    private val _matchupBusy = MutableStateFlow(false)
    val matchupBusy = _matchupBusy.asStateFlow()
    private val _matchupError = MutableStateFlow<String?>(null)
    val matchupError = _matchupError.asStateFlow()

    init { load() }

    fun load() {
        viewModelScope.launch { _list.runLoad { repository.rivalries(null, 20) } }
    }

    fun open(a: Int, b: Int) {
        lastPair = a to b
        _detailOpen.value = true
        viewModelScope.launch { _detail.runLoad { repository.teamRivalry(a, b) } }
    }

    fun closeDetail() { _detailOpen.value = false }

    fun retryDetail() {
        val pair = lastPair ?: return
        open(pair.first, pair.second)
    }

    fun setBatter(v: String) {
        _batter.value = v
        batterPick = null
        batterJob?.cancel()
        val text = v.trim()
        if (text.length < 2) { _batterHits.value = emptyList(); return }
        batterJob = viewModelScope.launch {
            runCatching { repository.searchNames(text, 6) }
                .onSuccess { r -> _batterHits.value = playerHits(r) }
                .onFailure { _batterHits.value = emptyList() }
        }
    }

    fun setBowler(v: String) {
        _bowler.value = v
        bowlerPick = null
        bowlerJob?.cancel()
        val text = v.trim()
        if (text.length < 2) { _bowlerHits.value = emptyList(); return }
        bowlerJob = viewModelScope.launch {
            runCatching { repository.searchNames(text, 6) }
                .onSuccess { r -> _bowlerHits.value = playerHits(r) }
                .onFailure { _bowlerHits.value = emptyList() }
        }
    }

    fun pickBatter(hit: NameHit) { batterPick = hit; _batter.value = hit.label; _batterHits.value = emptyList(); _matchupError.value = null }
    fun pickBowler(hit: NameHit) { bowlerPick = hit; _bowler.value = hit.label; _bowlerHits.value = emptyList(); _matchupError.value = null }

    fun runMatchup() {
        val bat = batterPick?.id
        val bowl = bowlerPick?.id
        if (bat == null || bowl == null) {
            _matchupError.value = "Search a batter and a bowler by name, then pick each one from the list."
            return
        }
        _matchupError.value = null
        _matchupBusy.value = true
        _matchup.value = null
        viewModelScope.launch {
            try {
                _matchup.value = repository.playerRivalry(bat, bowl, null)
            } catch (e: Exception) {
                _matchupError.value = e.userMessage()
            } finally {
                _matchupBusy.value = false
            }
        }
    }
}

@Composable
fun RivalryScreen(viewModel: RivalryViewModel, onBack: () -> Unit, onOpenMatch: (Int) -> Unit) {
    val list by viewModel.list.collectAsStateWithLifecycle()
    val detail by viewModel.detail.collectAsStateWithLifecycle()
    val detailOpen by viewModel.detailOpen.collectAsStateWithLifecycle()

    if (detailOpen) {
        RivalryDetail(viewModel, detail, onBack = { viewModel.closeDetail() }, onOpenMatch = onOpenMatch)
        return
    }

    val batter by viewModel.batter.collectAsStateWithLifecycle()
    val bowler by viewModel.bowler.collectAsStateWithLifecycle()
    val batterHits by viewModel.batterHits.collectAsStateWithLifecycle()
    val bowlerHits by viewModel.bowlerHits.collectAsStateWithLifecycle()
    val matchup by viewModel.matchup.collectAsStateWithLifecycle()
    val matchupBusy by viewModel.matchupBusy.collectAsStateWithLifecycle()
    val matchupError by viewModel.matchupError.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(title = "Rivalry Universe", subtitle = "Team head-to-head and player matchups", onBack = onBack)
        }
        item { OfflineBanner(fromCache = list.fromCache, cachedAt = list.cachedAt) }
        if (list.loading && list.data == null) item { LoadingView("Loading rivalries…") }
        if (list.error != null && list.data == null) item { ErrorView(message = list.error ?: "", onRetry = { viewModel.load() }) }
        list.data?.let { data ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Top team rivalries")
                    KrikoraCard(padding = PaddingValues(10.dp)) {
                        if (data.rivalries.isEmpty()) {
                            Text(text = "No team pairs have enough stored matches yet.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        data.rivalries.forEach { pair ->
                            TapRow(
                                title = "${pair.teamA?.name ?: "Team A"} vs ${pair.teamB?.name ?: "Team B"}",
                                detail = "All formats",
                                trailing = "${pair.matches} matches",
                                onClick = {
                                    val a = pair.teamA?.id ?: 0
                                    val b = pair.teamB?.id ?: 0
                                    if (a > 0 && b > 0) viewModel.open(a, b)
                                },
                            )
                        }
                        NoteLine("Pairs need at least ${data.minimumMatches} stored matches to appear.")
                    }
                }
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Batter vs bowler")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text("Batter", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    NameSearchField(
                        label = "Search batter by name",
                        query = batter,
                        onQueryChange = { viewModel.setBatter(it) },
                        hits = batterHits,
                        onPick = { viewModel.pickBatter(it) },
                    )
                    Spacer(Modifier.height(6.dp))
                    Text("Bowler", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    NameSearchField(
                        label = "Search bowler by name",
                        query = bowler,
                        onQueryChange = { viewModel.setBowler(it) },
                        hits = bowlerHits,
                        onPick = { viewModel.pickBowler(it) },
                    )
                    Spacer(Modifier.height(8.dp))
                    SecondaryActionButton(text = if (matchupBusy) "Loading…" else "Show matchup", onClick = { if (!matchupBusy) viewModel.runMatchup() })
                    if (matchupError != null) {
                        Spacer(Modifier.height(4.dp))
                        Text(text = matchupError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                    matchup?.let { m ->
                        Spacer(Modifier.height(10.dp))
                        Text(
                            text = "${m.batter?.name ?: "Batter"} vs ${m.bowler?.name ?: "Bowler"}",
                            style = MaterialTheme.typography.titleSmall,
                            color = MaterialTheme.colorScheme.onSurface,
                            fontWeight = FontWeight.Bold,
                        )
                        FactRow("Runs from balls", "${m.totals.runs} from ${m.totals.balls}")
                        FactRow("Dismissals", m.totals.dismissals.toString())
                        FactRow("Strike rate", dec(m.totals.strikeRate, 1))
                        FactRow("Average", dec(m.totals.average))
                        FactRow("Dot ball share", pct(m.totals.dotPercentage))
                        TagLine(if (m.sufficientSample) "SAMPLE SUFFICIENT" else "SMALL SAMPLE")
                        NoteLine(m.note)
                        m.byFormat.forEach { row ->
                            TapRow(title = row.format, detail = "${row.runs} runs from ${row.balls} balls · ${row.dismissals} dismissals · SR ${dec(row.strikeRate, 1)}")
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun RivalryDetail(viewModel: RivalryViewModel, state: LoadState<TeamRivalryResponse>, onBack: () -> Unit, onOpenMatch: (Int) -> Unit) {
    val data = state.data
    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = if (data != null) "${data.teamA.name} vs ${data.teamB.name}" else "Rivalry",
                subtitle = data?.let { "${it.totalMatches} matches" } ?: "Loading…",
                onBack = onBack,
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading && data == null) item { LoadingView("Loading head to head…") }
        if (state.error != null && data == null) item { ErrorView(message = state.error ?: "", onRetry = { viewModel.retryDetail() }) }
        if (data != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Record by format")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        TagLine(data.recordType ?: "OFFICIAL")
                        Spacer(Modifier.height(6.dp))
                        data.byFormat.forEach { f ->
                            TapRow(
                                title = f.format,
                                detail = "${f.matches} matches · ${data.teamA.name} ${f.aWins} wins · ${data.teamB.name} ${f.bWins} wins · ${f.ties} ties · ${f.draws} draws · ${f.noResults} no result",
                            )
                        }
                        data.note?.let { NoteLine(it) }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Team totals")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        val a = data.teamTotals.a
                        val b = data.teamTotals.b
                        FactRow(data.teamA.name, "${a.innings} inn · ${a.runs} runs · avg ${dec(a.averageRuns, 1)} · best ${a.highest}")
                        FactRow(data.teamB.name, "${b.innings} inn · ${b.runs} runs · avg ${dec(b.averageRuns, 1)} · best ${b.highest}")
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Leaders")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        LeaderGroup("${data.teamA.name} batting", data.leaders.aBatting)
                        LeaderGroup("${data.teamB.name} batting", data.leaders.bBatting)
                        LeaderGroup("${data.teamA.name} bowling", data.leaders.aBowling, bowling = true)
                        LeaderGroup("${data.teamB.name} bowling", data.leaders.bBowling, bowling = true)
                    }
                }
            }
            if (data.byVenue.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Record by venue")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            data.byVenue.forEach { v ->
                                TapRow(
                                    title = v.venueName?.takeIf { it.isNotBlank() } ?: "Unknown venue",
                                    detail = "${v.matches} matches · ${v.aWins} wins for ${data.teamA.name} · ${v.bWins} for ${data.teamB.name}",
                                )
                            }
                        }
                    }
                }
            }
            if (data.timeline.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Match timeline")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            data.timeline.forEach { m ->
                                val winner = when (m.winnerTeamId) {
                                    data.teamA.id -> data.teamA.name
                                    data.teamB.id -> data.teamB.name
                                    else -> null
                                }
                                TapRow(
                                    title = m.outcomeText ?: "No result recorded",
                                    detail = listOfNotNull(formatDate(m.date), m.format, m.season, winner?.let { "Winner: $it" }).joinToString(" · "),
                                    onClick = { if (m.matchId > 0) onOpenMatch(m.matchId) },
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
private fun LeaderGroup(title: String, rows: List<LeaderRow>, bowling: Boolean = false) {
    if (rows.isEmpty()) return
    Text(
        text = title,
        style = MaterialTheme.typography.titleSmall,
        color = MaterialTheme.colorScheme.onSurface,
        fontWeight = FontWeight.SemiBold,
        modifier = Modifier.padding(top = 6.dp, bottom = 2.dp),
    )
    rows.forEachIndexed { index, row ->
        val detail = if (bowling) {
            "${row.wickets ?: 0} wkts · econ ${dec(row.economy)} · ${row.overs ?: "0.0"} ov"
        } else {
            "${row.runs ?: 0} runs · ${row.innings ?: 0} inn · avg ${dec(row.average)} · SR ${dec(row.strikeRate, 1)}"
        }
        TapRow(title = "${index + 1}. ${row.playerName}", detail = detail)
    }
}
