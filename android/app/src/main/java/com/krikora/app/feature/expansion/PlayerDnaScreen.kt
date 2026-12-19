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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.DnaCompareResponse
import com.krikora.app.core.network.PlayerDnaResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.dec
import com.krikora.app.ui.pct
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

private val dnaFormats = listOf(null, "T20", "ODI", "Test")

class PlayerDnaViewModel(private val repository: ExpansionRepository, private val playerId: Int) : androidx.lifecycle.ViewModel() {
    private val _state = MutableStateFlow(LoadState<PlayerDnaResponse>())
    val state = _state.asStateFlow()
    private val _format = MutableStateFlow<String?>(null)
    val format = _format.asStateFlow()

    init { load() }

    fun setFormat(value: String?) {
        if (_format.value == value) return
        _format.value = value
        load()
    }

    fun load() {
        viewModelScope.launch { _state.runLoad { repository.dna(playerId, _format.value) } }
    }
}

@Composable
fun PlayerDnaScreen(viewModel: PlayerDnaViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val format by viewModel.format.collectAsStateWithLifecycle()
    val dna = state.data

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = "Player DNA",
                subtitle = dna?.player?.let { it.fullName?.takeIf { n -> n.isNotBlank() } ?: it.name } ?: "Player profile",
                onBack = onBack,
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        item {
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
                items(dnaFormats.size) { index ->
                    val f = dnaFormats[index]
                    SelectablePill(text = f ?: "All formats", selected = format == f, onClick = { viewModel.setFormat(f) })
                }
            }
        }
        if (state.loading && dna == null) item { LoadingView("Building DNA profile…") }
        if (state.error != null && dna == null) item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        if (dna != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    TagLine(
                        state.data?.recordType ?: "OFFICIAL",
                        state.data?.format ?: "All formats",
                        (dna.player?.country ?: "").ifBlank { "Country unknown" },
                    )
                    Spacer(Modifier.height(8.dp))
                    KrikoraCard(padding = PaddingValues(14.dp)) {
                        Text("Career in scope", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.Bold)
                        Spacer(Modifier.height(6.dp))
                        FactRow("Batting", "${dna.career.batting.innings} inn · ${dna.career.batting.runs} runs · avg ${dec(dna.career.batting.average)} · SR ${dec(dna.career.batting.strikeRate, 1)}")
                        FactRow("Highest score", dna.career.batting.highestScoreText ?: dna.career.batting.highScore.toString())
                        FactRow("Boundaries", "${dna.career.batting.fours} fours · ${dna.career.batting.sixes} sixes · ${dna.career.batting.hundreds} hundreds · ${dna.career.batting.fifties} fifties")
                        FactRow("Bowling", "${dna.career.bowling.innings} inn · ${dna.career.bowling.wickets} wkts · econ ${dec(dna.career.bowling.economy)} · avg ${dec(dna.career.bowling.average)}")
                        FactRow("Best bowling", dna.career.bowling.bestBowling ?: "—")
                        Spacer(Modifier.height(6.dp))
                        NoteLine("To compare, open Cricket Universe → Player DNA compare and search 2–4 players by name.")
                        Spacer(Modifier.height(2.dp))
                    }
                }
            }
            if (dna.dna.dimensions.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("DNA axes")
                        KrikoraCard(padding = PaddingValues(14.dp)) {
                            dna.dna.dimensions.forEach { dim ->
                                val caption = "${dec(dim.value, 1)} / ${dec(dim.scale, 0)}"
                                BarRow(label = dim.dimension.replace('_', ' '), value = dim.value, max = dim.scale, caption = caption)
                            }
                            NoteLine(dna.dna.scaleNote)
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Consistency")
                    KrikoraCard(padding = PaddingValues(14.dp)) {
                        val c = dna.consistency
                        FactRow("Innings", c.innings.toString())
                        FactRow("Mean / median", "${dec(c.mean)} / ${c.median?.let { dec(it, 0) } ?: "—"}")
                        FactRow("Std deviation", dec(c.stdDev))
                        FactRow("Scores 30+", "${c.scores30Plus} (${pct(c.share30Plus)})")
                        FactRow("Scores under 10", "${c.scoresBelow10} (${pct(c.shareBelow10)})")
                        NoteLine(c.note)
                    }
                }
            }
            if (dna.situations.splits.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Situation splits")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            dna.situations.splits.forEach { s ->
                                TapRow(
                                    title = s.situation.replace('_', ' '),
                                    detail = "${s.innings} inn · ${s.runs} runs · avg ${dec(s.average)} · SR ${dec(s.strikeRate, 1)} · HS ${s.highScore ?: "—"}",
                                )
                            }
                            dna.situations.meanMatchTotal?.let { NoteLine("Mean match total in scope: ${dec(it, 1)}") }
                        }
                    }
                }
            }
            if (dna.phaseBatting.isNotEmpty() || dna.phaseBowling.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Phase splits")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            dna.phaseBatting.forEach { p ->
                                TapRow(
                                    title = "Batting · ${p.format} · ${p.phase}",
                                    detail = "${p.runs} runs from ${p.ballsFaced} balls · SR ${dec(p.strikeRate, 1)}",
                                )
                            }
                            dna.phaseBowling.forEach { p ->
                                TapRow(
                                    title = "Bowling · ${p.format} · ${p.phase}",
                                    detail = "${p.wickets} wkts in ${p.overs} ov · ${p.runsConceded} runs · econ ${dec(p.economy)}",
                                )
                            }
                        }
                    }
                }
            }
            if (dna.byVenue.isNotEmpty() || dna.byOpponent.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Venue and opponent splits")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            dna.byVenue.take(5).forEach { v ->
                                TapRow(title = "At ${v.name}", detail = "${v.innings} inn · ${v.runs} runs · avg ${dec(v.average)} · SR ${dec(v.strikeRate, 1)}")
                            }
                            dna.byOpponent.take(5).forEach { o ->
                                TapRow(title = "vs ${o.name}", detail = "${o.innings} inn · ${o.runs} runs · avg ${dec(o.average)} · SR ${dec(o.strikeRate, 1)}")
                            }
                        }
                    }
                }
            }
            if (dna.styleMatchups.styles.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Style matchups")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            dna.styleMatchups.styles.forEach { s ->
                                TapRow(
                                    title = "vs ${s.bowlingStyle.replace('_', ' ')}",
                                    detail = "${s.ballsFaced} balls · ${s.runs} runs · SR ${dec(s.strikeRate, 1)} · ${s.bowlersFaced} bowlers",
                                )
                            }
                            NoteLine(dna.styleMatchups.coverageNote)
                        }
                    }
                }
            }
            if (dna.metricDefinitions.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("How each number is made")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            dna.metricDefinitions.forEach { (key, def) ->
                                Text(
                                    text = key.replace('_', ' '),
                                    style = MaterialTheme.typography.titleSmall,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    fontWeight = FontWeight.SemiBold,
                                )
                                Text(
                                    text = "${def.definition} (${def.unit})",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Spacer(Modifier.height(6.dp))
                            }
                        }
                    }
                }
            }
            dna.coverage?.let { cov ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Coverage")
                        InfoNote(
                            listOfNotNull(
                                cov.recordType,
                                cov.matchesInScope?.let { "$it matches in scope" },
                                cov.dateRange?.let { r -> listOfNotNull(r.first, r.last).joinToString(" to ") },
                                cov.note,
                            ).joinToString(" · "),
                        )
                    }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- compare
class DnaCompareViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _state = MutableStateFlow(LoadState<DnaCompareResponse>(loading = false))
    val state = _state.asStateFlow()
    private val _query = MutableStateFlow("")
    val query = _query.asStateFlow()
    private val _hits = MutableStateFlow<List<NameHit>>(emptyList())
    val hits = _hits.asStateFlow()
    private val _picked = MutableStateFlow<List<NameHit>>(emptyList())
    val picked = _picked.asStateFlow()
    private val _format = MutableStateFlow<String?>(null)
    val format = _format.asStateFlow()
    private val _inputError = MutableStateFlow<String?>(null)
    val inputError = _inputError.asStateFlow()
    private var searchJob: kotlinx.coroutines.Job? = null

    fun setQuery(v: String) {
        _query.value = v
        searchJob?.cancel()
        val text = v.trim()
        if (text.length < 2) { _hits.value = emptyList(); return }
        searchJob = viewModelScope.launch {
            runCatching { repository.searchNames(text, 6) }
                .onSuccess { r -> _hits.value = playerHits(r).filter { p -> _picked.value.none { it.id == p.id } } }
                .onFailure { _hits.value = emptyList() }
        }
    }

    fun pick(hit: NameHit) {
        if (_picked.value.size >= 4 || _picked.value.any { it.id == hit.id }) return
        _picked.value = _picked.value + hit
        _query.value = ""
        _hits.value = emptyList()
        _inputError.value = null
    }

    fun remove(id: Int) { _picked.value = _picked.value.filter { it.id != id } }
    fun setFormat(v: String?) { _format.value = v }

    fun compare() {
        val ids = _picked.value.map { it.id }.distinct()
        if (ids.size < 2 || ids.size > 4) {
            _inputError.value = "Search a player by name and pick 2 to 4 players."
            return
        }
        _inputError.value = null
        viewModelScope.launch { _state.runLoad { repository.compareDna(ids, _format.value) } }
    }
}

@Composable
fun PlayerDnaCompareScreen(viewModel: DnaCompareViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val query by viewModel.query.collectAsStateWithLifecycle()
    val hits by viewModel.hits.collectAsStateWithLifecycle()
    val picked by viewModel.picked.collectAsStateWithLifecycle()
    val format by viewModel.format.collectAsStateWithLifecycle()
    val inputError by viewModel.inputError.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(title = "DNA compare", subtitle = "2 to 4 players, same format scope", onBack = onBack)
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                NameSearchField(
                    label = "Search player by name (e.g. Virat Kohli)",
                    query = query,
                    onQueryChange = { viewModel.setQuery(it) },
                    hits = hits,
                    onPick = { viewModel.pick(it) },
                )
                if (picked.isNotEmpty()) {
                    Spacer(Modifier.height(6.dp))
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        items(picked.size) { i ->
                            val p = picked[i]
                            SecondaryActionButton(text = "${p.label}  ✕", onClick = { viewModel.remove(p.id) })
                        }
                    }
                }
                Spacer(Modifier.height(6.dp))
                LazyRow {
                    items(dnaFormats.size) { index ->
                        val f = dnaFormats[index]
                        SelectablePill(text = f ?: "All formats", selected = format == f, onClick = { viewModel.setFormat(f) })
                    }
                }
                Spacer(Modifier.height(6.dp))
                SecondaryActionButton(text = if (state.loading) "Comparing…" else "Compare", onClick = { if (!state.loading) viewModel.compare() })
                if (inputError != null) {
                    Spacer(Modifier.height(4.dp))
                    Text(text = inputError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                }
            }
        }
        if (state.loading) item { LoadingView("Comparing DNA…") }
        if (state.error != null) item { ErrorView(message = state.error ?: "", onRetry = { viewModel.compare() }) }
        state.data?.let { data ->
            if (data.note != null) item { Column(modifier = Modifier.padding(horizontal = 16.dp)) { InfoNote(data.note ?: "") } }
            data.players.forEach { p ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle(p.player?.let { displayName(it.fullName, it.name) } ?: "Player")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            FactRow("Batting", "${p.career.batting.runs} runs · avg ${dec(p.career.batting.average)} · SR ${dec(p.career.batting.strikeRate, 1)}")
                            FactRow("Bowling", "${p.career.bowling.wickets} wkts · econ ${dec(p.career.bowling.economy)} · avg ${dec(p.career.bowling.average)}")
                            FactRow("Consistency", "mean ${dec(p.consistency.mean)} · median ${p.consistency.median?.let { dec(it, 0) } ?: "—"} · std ${dec(p.consistency.stdDev)}")
                            p.dna.forEach { dim ->
                                BarRow(
                                    label = dim.dimension.replace('_', ' '),
                                    value = dim.value,
                                    max = dim.scale,
                                    caption = "${dec(dim.value, 1)} / ${dec(dim.scale, 0)}",
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
