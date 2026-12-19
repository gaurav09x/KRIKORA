package com.krikora.app.feature.expansion

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.LongestStandingResponse
import com.krikora.app.core.network.RecordOptionsResponse
import com.krikora.app.core.network.RecordProgressionResponse
import com.krikora.app.core.network.RecordRarityResponse
import com.krikora.app.core.network.RecordWatchResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.dec
import com.krikora.app.ui.formatDate
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

private val recordsTabs = listOf("Progression", "Rarity", "Longest standing", "Milestone watch")

class RecordsExplorerViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _options = MutableStateFlow(LoadState<RecordOptionsResponse>())
    val options = _options.asStateFlow()
    private val _tab = MutableStateFlow(0)
    val tab = _tab.asStateFlow()
    private val _category = MutableStateFlow("")
    val category = _category.asStateFlow()
    private val _event = MutableStateFlow("")
    val event = _event.asStateFlow()
    private val _progression = MutableStateFlow(LoadState<RecordProgressionResponse>(loading = false))
    val progression = _progression.asStateFlow()
    private val _rarity = MutableStateFlow(LoadState<RecordRarityResponse>(loading = false))
    val rarity = _rarity.asStateFlow()
    private val _longest = MutableStateFlow(LoadState<LongestStandingResponse>(loading = false))
    val longest = _longest.asStateFlow()
    private val _watch = MutableStateFlow(LoadState<RecordWatchResponse>(loading = false))
    val watch = _watch.asStateFlow()

    init { load() }

    fun load() {
        viewModelScope.launch {
            _options.runLoad { repository.recordOptions() }
            val opts = _options.value.data
            if (opts != null) {
                if (_category.value.isBlank() && opts.progressionCategories.isNotEmpty()) {
                    _category.value = opts.progressionCategories.first()
                }
                if (_event.value.isBlank() && opts.rarityEvents.isNotEmpty()) {
                    _event.value = opts.rarityEvents.first()
                }
                loadProgression()
                loadRarity()
            }
        }
        viewModelScope.launch { _longest.runLoad { repository.longestStanding(null) } }
        viewModelScope.launch { _watch.runLoad { repository.recordWatch(null) } }
    }

    fun setTab(index: Int) { _tab.value = index }

    fun selectCategory(value: String) {
        if (_category.value == value) return
        _category.value = value
        loadProgression()
    }

    fun selectEvent(value: String) {
        if (_event.value == value) return
        _event.value = value
        loadRarity()
    }

    fun loadProgression() {
        val c = _category.value
        if (c.isBlank()) return
        viewModelScope.launch { _progression.runLoad { repository.recordProgression(c, null) } }
    }

    fun loadRarity() {
        val e = _event.value
        if (e.isBlank()) return
        viewModelScope.launch { _rarity.runLoad { repository.recordRarity(e, null) } }
    }

    fun loadLongest() { viewModelScope.launch { _longest.runLoad { repository.longestStanding(null) } } }
    fun loadWatch() { viewModelScope.launch { _watch.runLoad { repository.recordWatch(null) } } }
}

@Composable
fun RecordsExplorerScreen(viewModel: RecordsExplorerViewModel, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit, onOpenMatch: (Int) -> Unit) {
    val options by viewModel.options.collectAsStateWithLifecycle()
    val tab by viewModel.tab.collectAsStateWithLifecycle()
    val category by viewModel.category.collectAsStateWithLifecycle()
    val event by viewModel.event.collectAsStateWithLifecycle()
    val progression by viewModel.progression.collectAsStateWithLifecycle()
    val rarity by viewModel.rarity.collectAsStateWithLifecycle()
    val longest by viewModel.longest.collectAsStateWithLifecycle()
    val watch by viewModel.watch.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Records Explorer", subtitle = "How records grew, how rare they are, and what is at risk", onBack = onBack) }
        item {
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
                items(recordsTabs.size) { index ->
                    SelectablePill(text = recordsTabs[index], selected = tab == index, onClick = { viewModel.setTab(index) })
                }
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                InfoNote("All records come from stored official match data. Scope is all formats and genders unless shown. Small samples are marked.")
            }
        }

        if (tab == 0) {
            val cats = options.data?.progressionCategories ?: emptyList()
            if (cats.isNotEmpty()) {
                item {
                    LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
                        items(cats.size) { index ->
                            SelectablePill(text = cats[index].replace('_', ' '), selected = category == cats[index], onClick = { viewModel.selectCategory(cats[index]) })
                        }
                    }
                }
            }
            if (progression.loading && progression.data == null) item { LoadingView("Loading progression…") }
            if (progression.error != null && progression.data == null) item { ErrorView(message = progression.error ?: "", onRetry = { viewModel.loadProgression() }) }
            progression.data?.let { p ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle(p.label.ifBlank { p.category.replace('_', ' ') })
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            TagLine(p.recordType ?: "OFFICIAL", "${p.totalChanges} record changes")
                            p.description?.let { NoteLine(it) }
                            p.current?.let { cur ->
                                FactRow("Current record", cur.value ?: "—")
                                FactRow("Holder", cur.entityName ?: "—")
                                FactRow("Set on", formatDate(cur.date))
                            }
                            Spacer2()
                            p.changes.forEach { change ->
                                TapRow(
                                    title = "${change.value ?: "—"} · ${change.entityName ?: "Unknown"}",
                                    detail = "${formatDate(change.date)}${if (!change.previousValue.isNullOrBlank()) " · previous ${change.previousValue}" else ""}",
                                    onClick = change.matchId?.let { id -> { if (id > 0) onOpenMatch(id) } },
                                )
                            }
                            NoteLine(p.note)
                        }
                    }
                }
            }
        }

        if (tab == 1) {
            val events = options.data?.rarityEvents ?: emptyList()
            if (events.isNotEmpty()) {
                item {
                    LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
                        items(events.size) { index ->
                            SelectablePill(text = events[index].replace('_', ' '), selected = event == events[index], onClick = { viewModel.selectEvent(events[index]) })
                        }
                    }
                }
            }
            if (rarity.loading && rarity.data == null) item { LoadingView("Counting events…") }
            if (rarity.error != null && rarity.data == null) item { ErrorView(message = rarity.error ?: "", onRetry = { viewModel.loadRarity() }) }
            rarity.data?.let { r ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle(r.label.ifBlank { r.event.replace('_', ' ') })
                        KrikoraCard(padding = PaddingValues(14.dp)) {
                            TagLine(r.recordType ?: "OFFICIAL")
                            Spacer2()
                            FactRow("Occurrences", r.occurrences.toString())
                            FactRow("Players", r.players.toString())
                            FactRow("Per 100 innings", dec(r.per100Innings, 2))
                            FactRow("Qualifying innings", r.qualifyingInnings.toString())
                            FactRow("Qualifying matches", r.qualifyingMatches.toString())
                            TagLine(if (r.qualifyingSampleAdequate) "SAMPLE ADEQUATE" else "SAMPLE SMALL")
                            NoteLine(r.note)
                        }
                    }
                }
            }
        }

        if (tab == 2) {
            if (longest.loading && longest.data == null) item { LoadingView("Finding long-standing records…") }
            if (longest.error != null && longest.data == null) item { ErrorView(message = longest.error ?: "", onRetry = { viewModel.loadLongest() }) }
            longest.data?.let { l ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Records that stood the longest")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            TagLine(l.recordType ?: "OFFICIAL")
                            NoteLine(l.note)
                            l.records.forEachIndexed { index, rec ->
                                TapRow(
                                    title = "${index + 1}. ${rec.label}: ${rec.value}",
                                    detail = "${rec.entityName} · set ${formatDate(rec.setOn)} · standing ${dec(rec.yearsStanding, 1)} years",
                                    onClick = rec.matchId?.let { id -> { if (id > 0) onOpenMatch(id) } },
                                )
                            }
                        }
                    }
                }
            }
        }

        if (tab == 3) {
            if (watch.loading && watch.data == null) item { LoadingView("Checking milestones…") }
            if (watch.error != null && watch.data == null) item { ErrorView(message = watch.error ?: "", onRetry = { viewModel.loadWatch() }) }
            watch.data?.let { w ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Milestone watch")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            TagLine(w.recordType ?: "OFFICIAL")
                            w.watch.forEach { row ->
                                TapRow(
                                    title = "${row.playerName} · ${row.metric}",
                                    detail = "${row.current} now · next milestone ${row.milestone} · ${row.remaining} to go · ${row.innings} innings" +
                                        (row.estimatedInningsToMilestone?.let { " · about ${dec(it, 1)} innings at recent rate" } ?: ""),
                                    trailing = row.status,
                                    onClick = { if (row.playerId > 0) onOpenPlayer(row.playerId) },
                                )
                            }
                            NoteLine(w.projectionMethod)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun Spacer2() {
    androidx.compose.foundation.layout.Spacer(Modifier.padding(top = 4.dp))
}
