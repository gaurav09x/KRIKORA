package com.krikora.app.feature.expansion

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
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.InningsDeliveriesResponse
import com.krikora.app.core.network.TurningPointsResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class ArchaeologyViewModel(private val repository: ExpansionRepository, initialInningsId: Int) : androidx.lifecycle.ViewModel() {
    private val _query = MutableStateFlow("")
    val query = _query.asStateFlow()
    private val _hits = MutableStateFlow<List<NameHit>>(emptyList())
    val hits = _hits.asStateFlow()
    private val _searchNote = MutableStateFlow<String?>(null)
    val searchNote = _searchNote.asStateFlow()
    private val _selectedLabel = MutableStateFlow(if (initialInningsId > 0) "Innings $initialInningsId" else "")
    val selectedLabel = _selectedLabel.asStateFlow()
    private val _deliveries = MutableStateFlow(LoadState<InningsDeliveriesResponse>(loading = false))
    val deliveries = _deliveries.asStateFlow()
    private val _turning = MutableStateFlow(LoadState<TurningPointsResponse>(loading = false))
    val turning = _turning.asStateFlow()
    private val _page = MutableStateFlow(1)
    val page = _page.asStateFlow()
    private val _inputError = MutableStateFlow<String?>(null)
    val inputError = _inputError.asStateFlow()
    private var currentId = initialInningsId
    private var searchJob: kotlinx.coroutines.Job? = null

    init {
        if (initialInningsId > 0) load()
    }

    fun setQuery(v: String) {
        _query.value = v
        searchJob?.cancel()
        _inputError.value = null
        val text = v.trim()
        if (text.length < 2) { _hits.value = emptyList(); _searchNote.value = null; return }
        searchJob = viewModelScope.launch {
            runCatching { repository.inningsSearch(text, 12) }
                .onSuccess { r ->
                    _hits.value = r.innings.map { it ->
                        NameHit(
                            it.inningsId,
                            "${it.matchLabel} · ${it.battingTeam ?: "Innings ${it.inningsNumber}"}",
                            listOfNotNull(
                                it.matchDate?.take(10), it.matchType, it.scoreText,
                                if (!it.hasBallByBall) "no ball-by-ball stored" else null,
                            ).joinToString(" · "),
                        )
                    }
                    _searchNote.value = r.note
                }
                .onFailure { _hits.value = emptyList(); _searchNote.value = "Search failed. Check the connection." }
        }
    }

    fun pick(hit: NameHit) {
        _query.value = ""
        _hits.value = emptyList()
        _searchNote.value = null
        _inputError.value = null
        _selectedLabel.value = hit.label
        openInnings(hit.id)
    }

    fun openInnings(id: Int) {
        currentId = id
        _page.value = 1
        loadDeliveries()
        loadTurning()
    }

    fun load() {
        if (currentId < 1) {
            _inputError.value = "Search a player or team name and pick an innings from the list."
            return
        }
        openInnings(currentId)
    }

    private fun loadDeliveries() {
        val id = currentId
        if (id < 1) return
        viewModelScope.launch { _deliveries.runLoad { repository.inningsDeliveries(id, null, null, _page.value) } }
    }

    private fun loadTurning() {
        val id = currentId
        if (id < 1) return
        viewModelScope.launch { _turning.runLoad { repository.inningsTurningPoints(id) } }
    }

    fun nextPage() {
        val d = _deliveries.value.data ?: return
        val totalPages = if (d.pageSize > 0) (d.totalDeliveries + d.pageSize - 1) / d.pageSize else 1
        if (_page.value < totalPages) {
            _page.value = _page.value + 1
            loadDeliveries()
        }
    }

    fun prevPage() {
        if (_page.value > 1) {
            _page.value = _page.value - 1
            loadDeliveries()
        }
    }
}

@Composable
fun ArchaeologyScreen(viewModel: ArchaeologyViewModel, onBack: () -> Unit) {
    val query by viewModel.query.collectAsStateWithLifecycle()
    val hits by viewModel.hits.collectAsStateWithLifecycle()
    val searchNote by viewModel.searchNote.collectAsStateWithLifecycle()
    val selectedLabel by viewModel.selectedLabel.collectAsStateWithLifecycle()
    val deliveries by viewModel.deliveries.collectAsStateWithLifecycle()
    val turning by viewModel.turning.collectAsStateWithLifecycle()
    val page by viewModel.page.collectAsStateWithLifecycle()
    val inputError by viewModel.inputError.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(title = "Ball-by-Ball Archaeology", subtitle = "Delivery explorer and turning-point candidates", onBack = onBack)
        }
        item { OfflineBanner(fromCache = deliveries.fromCache, cachedAt = deliveries.cachedAt) }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                InfoNote("Ball-by-ball data starts in 2002 for the stored sources. Innings before that have no deliveries. Turning points are statistical candidates, not proof of why a match was won.")
                Spacer(Modifier.height(8.dp))
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    NameSearchField(
                        label = "Search by player or team name (e.g. Virat Kohli, India)",
                        query = query,
                        onQueryChange = { viewModel.setQuery(it) },
                        hits = hits,
                        onPick = { viewModel.pick(it) },
                    )
                    if (hits.isEmpty() && query.isNotBlank() && !searchNote.isNullOrBlank()) {
                        Spacer(Modifier.height(4.dp))
                        NoteLine(searchNote)
                    }
                    if (selectedLabel.isNotBlank()) {
                        Spacer(Modifier.height(6.dp))
                        Text(text = "Showing: $selectedLabel", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (inputError != null) {
                        Spacer(Modifier.height(4.dp))
                        Text(text = inputError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                }
            }
        }
        if (deliveries.loading && deliveries.data == null) item { LoadingView("Loading deliveries…") }
        if (deliveries.error != null && deliveries.data == null) item { ErrorView(message = deliveries.error ?: "", onRetry = { viewModel.load() }) }
        deliveries.data?.let { d ->
            if (!d.available) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        InfoNote(d.reason ?: "No stored deliveries for this innings.")
                    }
                }
            } else {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Innings ${d.inningsNumber ?: ""} · match ${d.matchId ?: ""}")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            TagLine("BALL-BY-BALL DATA")
                            d.scorecard?.let { s ->
                                FactRow("Score", "${s.totalRuns}/${s.totalWickets} in ${s.overs} overs")
                            }
                            FactRow("Stored deliveries", d.totalDeliveries.toString())
                            FactRow("Page", "${d.page} · ${d.pageSize} per page")
                            Row {
                                SecondaryActionButton(text = "Previous", onClick = { viewModel.prevPage() })
                                Spacer(Modifier.padding(start = 8.dp))
                                SecondaryActionButton(text = "Next", onClick = { viewModel.nextPage() })
                            }
                        }
                    }
                }
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Deliveries on this page")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            d.deliveries.forEach { ball ->
                                val extras = listOfNotNull(
                                    if (ball.extras.wides > 0) "${ball.extras.wides} wd" else null,
                                    if (ball.extras.noballs > 0) "${ball.extras.noballs} nb" else null,
                                    if (ball.extras.byes > 0) "${ball.extras.byes} b" else null,
                                    if (ball.extras.legbyes > 0) "${ball.extras.legbyes} lb" else null,
                                    if (ball.extras.penalty > 0) "${ball.extras.penalty} pen" else null,
                                ).joinToString(" ")
                                val wicket = ball.wicket?.let { " · WICKET ${it.kind ?: ""} ${it.playerOut ?: ""}" } ?: ""
                                TapRow(
                                    title = "${ball.over}.${ball.ball}  ${ball.bowler} to ${ball.batter}",
                                    detail = "${ball.runsOffBat} off bat${if (extras.isNotBlank()) " · extras $extras" else ""}$wicket",
                                    trailing = ball.totalRuns.toString(),
                                )
                            }
                        }
                    }
                }
            }
        }
        if (turning.data != null) {
            val t = turning.data!!
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Turning-point candidates")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        if (!t.available || t.turningPoints.isEmpty()) {
                            Text(
                                text = if (!t.available) (t.reason ?: "No stored deliveries for this innings.") else "No over met the turning-point rules in this innings.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        t.turningPoints.forEach { tp ->
                            TapRow(
                                title = "${tp.type.replace('_', ' ')} · over ${tp.over}",
                                detail = tp.detail,
                            )
                        }
                        NoteLine(t.method)
                    }
                }
            }
        }
    }
}

