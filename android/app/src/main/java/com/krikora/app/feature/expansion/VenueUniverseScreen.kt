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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.VenueCompareResponse
import com.krikora.app.core.network.VenueSearchResponse
import com.krikora.app.core.network.VenueUniverseResponse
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

class VenueUniverseViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _query = MutableStateFlow("")
    val query = _query.asStateFlow()
    private val _search = MutableStateFlow(LoadState<VenueSearchResponse>())
    val search = _search.asStateFlow()
    private val _detail = MutableStateFlow(LoadState<VenueUniverseResponse>(loading = false))
    val detail = _detail.asStateFlow()
    private val _detailOpen = MutableStateFlow(false)
    val detailOpen = _detailOpen.asStateFlow()
    private var lastId = 0
    private val _compareQuery = MutableStateFlow("")
    val compareQuery = _compareQuery.asStateFlow()
    private val _compareHits = MutableStateFlow<List<NameHit>>(emptyList())
    val compareHits = _compareHits.asStateFlow()
    private val _comparePicked = MutableStateFlow<List<NameHit>>(emptyList())
    val comparePicked = _comparePicked.asStateFlow()
    private var compareJob: kotlinx.coroutines.Job? = null
    private val _compare = MutableStateFlow<VenueCompareResponse?>(null)
    val compare = _compare.asStateFlow()
    private val _compareBusy = MutableStateFlow(false)
    val compareBusy = _compareBusy.asStateFlow()
    private val _compareError = MutableStateFlow<String?>(null)
    val compareError = _compareError.asStateFlow()

    init { searchNow() }

    fun setQuery(v: String) { _query.value = v }
    fun setCompareQuery(v: String) {
        _compareQuery.value = v
        _compareError.value = null
        compareJob?.cancel()
        val text = v.trim()
        if (text.length < 2) { _compareHits.value = emptyList(); return }
        compareJob = viewModelScope.launch {
            runCatching { repository.venueSearch(text) }
                .onSuccess { r ->
                    _compareHits.value = r.data.venues.filter { v -> _comparePicked.value.none { it.id == v.id } }
                        .take(6).map { NameHit(it.id, it.name, listOfNotNull(it.city, it.country).joinToString(", ")) }
                }
                .onFailure { _compareHits.value = emptyList() }
        }
    }

    fun pickCompare(hit: NameHit) {
        if (_comparePicked.value.size >= 4 || _comparePicked.value.any { it.id == hit.id }) return
        _comparePicked.value = _comparePicked.value + hit
        _compareQuery.value = ""
        _compareHits.value = emptyList()
        _compareError.value = null
    }

    fun removeCompare(id: Int) { _comparePicked.value = _comparePicked.value.filter { it.id != id } }

    fun searchNow() {
        viewModelScope.launch { _search.runLoad { repository.venueSearch(_query.value) } }
    }

    fun open(id: Int) {
        lastId = id
        _detailOpen.value = true
        viewModelScope.launch { _detail.runLoad { repository.venueUniverse(id) } }
    }

    fun closeDetail() { _detailOpen.value = false }

    fun retryDetail() { if (lastId > 0) open(lastId) }

    fun runCompare() {
        val ids = _comparePicked.value.map { it.id }.distinct()
        if (ids.size < 2 || ids.size > 4) {
            _compareError.value = "Search venues by name and pick 2 to 4 venues."
            return
        }
        _compareError.value = null
        _compareBusy.value = true
        viewModelScope.launch {
            try {
                _compare.value = repository.compareVenues(ids)
            } catch (e: Exception) {
                _compareError.value = e.userMessage()
            } finally {
                _compareBusy.value = false
            }
        }
    }
}

@Composable
fun VenueUniverseScreen(viewModel: VenueUniverseViewModel, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit) {
    val detailOpen by viewModel.detailOpen.collectAsStateWithLifecycle()
    val detail by viewModel.detail.collectAsStateWithLifecycle()
    if (detailOpen) {
        VenueDetail(viewModel, detail, onBack = { viewModel.closeDetail() }, onOpenPlayer = onOpenPlayer)
        return
    }
    val query by viewModel.query.collectAsStateWithLifecycle()
    val search by viewModel.search.collectAsStateWithLifecycle()
    val compareQuery by viewModel.compareQuery.collectAsStateWithLifecycle()
    val compareHits by viewModel.compareHits.collectAsStateWithLifecycle()
    val comparePicked by viewModel.comparePicked.collectAsStateWithLifecycle()
    val compare by viewModel.compare.collectAsStateWithLifecycle()
    val compareBusy by viewModel.compareBusy.collectAsStateWithLifecycle()
    val compareError by viewModel.compareError.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Stadium Universe", subtitle = "Venues, scoring patterns and records", onBack = onBack) }
        item { OfflineBanner(fromCache = search.fromCache, cachedAt = search.cachedAt) }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                OutlinedTextField(
                    value = query,
                    onValueChange = { viewModel.setQuery(it) },
                    label = { Text("Search venues (name or city)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Spacer(Modifier.height(6.dp))
                SecondaryActionButton(text = if (search.loading) "Searching…" else "Search", onClick = { if (!search.loading) viewModel.searchNow() })
            }
        }
        if (search.loading && search.data == null) item { LoadingView("Searching venues…") }
        if (search.error != null && search.data == null) item { ErrorView(message = search.error ?: "", onRetry = { viewModel.searchNow() }) }
        search.data?.let { data ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Venues · ${data.total} found")
                    KrikoraCard(padding = PaddingValues(10.dp)) {
                        if (data.venues.isEmpty()) {
                            Text(text = "No venue matches this search.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        data.venues.forEach { v ->
                            TapRow(
                                title = v.name,
                                detail = listOfNotNull(v.city, v.country).joinToString(", "),
                                trailing = "${v.matches} matches",
                                onClick = { viewModel.open(v.id) },
                            )
                        }
                    }
                }
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Compare venues")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    NameSearchField(
                        label = "Search venue by name (e.g. Lord's)",
                        query = compareQuery,
                        onQueryChange = { viewModel.setCompareQuery(it) },
                        hits = compareHits,
                        onPick = { viewModel.pickCompare(it) },
                    )
                    if (comparePicked.isNotEmpty()) {
                        Spacer(Modifier.height(6.dp))
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            items(comparePicked.size) { i ->
                                val v = comparePicked[i]
                                SecondaryActionButton(text = "${v.label}  ✕", onClick = { viewModel.removeCompare(v.id) })
                            }
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    SecondaryActionButton(text = if (compareBusy) "Comparing…" else "Compare", onClick = { if (!compareBusy) viewModel.runCompare() })
                    if (compareError != null) {
                        Spacer(Modifier.height(4.dp))
                        Text(text = compareError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                    compare?.let { c ->
                        Spacer(Modifier.height(8.dp))
                        c.venues.forEach { row ->
                            TapRow(
                                title = row.name,
                                detail = "${row.matches} matches · first-innings avg ${dec(row.firstInningsAverage, 1)} · high ${row.highest ?: "—"} · low ${row.lowest ?: "—"} · ${row.scoringLabel ?: ""}",
                                trailing = listOfNotNull(row.city, row.country).joinToString(", ").ifBlank { null },
                                onClick = { viewModel.open(row.venueId) },
                            )
                        }
                        NoteLine(c.note)
                    }
                }
            }
        }
    }
}

@Composable
private fun VenueDetail(viewModel: VenueUniverseViewModel, state: LoadState<VenueUniverseResponse>, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit) {
    val data = state.data
    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = data?.venue?.name ?: "Venue",
                subtitle = data?.venue?.let { v -> listOfNotNull(v.city, v.country).joinToString(", ") } ?: "Loading…",
                onBack = onBack,
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading && data == null) item { LoadingView("Loading venue profile…") }
        if (state.error != null && data == null) item { ErrorView(message = state.error ?: "", onRetry = { viewModel.retryDetail() }) }
        if (data != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Overview")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        TagLine(data.recordType ?: "OFFICIAL", data.scoringLabel ?: "Scoring type unknown")
                        Spacer(Modifier.height(6.dp))
                        FactRow("Matches stored", data.matchesPlayed.toString())
                        FactRow("First-innings average", dec(data.firstInnings.average, 1))
                        FactRow("Highest first innings", data.firstInnings.highest?.toString() ?: "—")
                        FactRow("Lowest first innings", data.firstInnings.lowest?.toString() ?: "—")
                        FactRow("First innings counted", data.firstInnings.count.toString())
                        NoteLine(data.scoringNote)
                        data.venue.coordinatesNote?.let { NoteLine(it) }
                    }
                }
            }
            if (data.formats.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Matches by format")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            data.formats.forEach { (fmt, count) -> FactRow(fmt, count.toString()) }
                        }
                    }
                }
            }
            if (data.teamRecords.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Team records here")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            data.teamRecords.forEach { t ->
                                TapRow(title = t.teamName, detail = "${t.played} played · ${t.wins} won", trailing = pct(t.winPercent))
                            }
                        }
                    }
                }
            }
            if (data.highestTotals.isNotEmpty() || data.lowestTotals.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Highest and lowest totals")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            data.highestTotals.forEach { t ->
                                TapRow(title = "${t.team} ${t.runs}/${t.wickets}", detail = "${t.overs} overs · ${formatDate(t.date)}")
                            }
                            data.lowestTotals.forEach { t ->
                                TapRow(title = "Low: ${t.team} ${t.runs}/${t.wickets}", detail = "${t.overs} overs · ${formatDate(t.date)}")
                            }
                        }
                    }
                }
            }
            if (data.battingLeaders.isNotEmpty() || data.bowlingLeaders.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Run and wicket leaders here")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            data.battingLeaders.forEach { b ->
                                TapRow(
                                    title = b.playerName,
                                    detail = "${b.runs} runs · ${b.innings} inn · SR ${dec(b.strikeRate, 1)}",
                                    onClick = { if (b.playerId > 0) onOpenPlayer(b.playerId) },
                                )
                            }
                            data.bowlingLeaders.forEach { b ->
                                TapRow(
                                    title = b.playerName,
                                    detail = "${b.wickets} wkts · ${b.runsConceded} runs · econ ${dec(b.economy)}",
                                    onClick = { if (b.playerId > 0) onOpenPlayer(b.playerId) },
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
