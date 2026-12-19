package com.krikora.app.feature.expansion

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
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
import com.krikora.app.core.network.InvestigationDef
import com.krikora.app.core.network.InvestigationResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.intOrNull

private val intParams = setOf("batter_id", "bowler_id", "venue_id", "competition_id", "team_id", "min_target", "min_innings", "min_matches", "milestone")
private val nameParams = setOf("batter_id", "bowler_id", "venue_id", "competition_id", "team_id")
private val situationOptions = listOf("first_innings", "second_innings", "high_scoring_match", "low_scoring_match")
private val detectiveFormats = listOf("", "T20", "ODI", "Test")

class DetectiveViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _defs = MutableStateFlow<List<InvestigationDef>>(emptyList())
    val defs = _defs.asStateFlow()
    private val _selected = MutableStateFlow<InvestigationDef?>(null)
    val selected = _selected.asStateFlow()
    private val _params = MutableStateFlow<Map<String, String>>(emptyMap())
    val params = _params.asStateFlow()
    private val _picked = MutableStateFlow<Map<String, NameHit>>(emptyMap())
    private val _hits = MutableStateFlow<Map<String, List<NameHit>>>(emptyMap())
    val hits = _hits.asStateFlow()
    private var searchJob: kotlinx.coroutines.Job? = null
    private val _result = MutableStateFlow<InvestigationResponse?>(null)
    val result = _result.asStateFlow()
    private val _busy = MutableStateFlow(false)
    val busy = _busy.asStateFlow()
    private val _error = MutableStateFlow<String?>(null)
    val error = _error.asStateFlow()

    init {
        viewModelScope.launch {
            val list = runCatching { repository.investigations() }.getOrDefault(emptyList())
            _defs.value = list
            if (list.isNotEmpty()) select(list.first())
        }
    }

    fun select(def: InvestigationDef) {
        _selected.value = def
        _params.value = def.params.associateWith { "" }
        _picked.value = emptyMap()
        _hits.value = emptyMap()
        _result.value = null
        _error.value = null
    }

    private fun hitsFor(name: String, r: com.krikora.app.core.network.SearchResponse): List<NameHit> = when (name) {
        "batter_id", "bowler_id" -> playerHits(r)
        "venue_id" -> venueHits(r)
        "team_id" -> teamHits(r)
        "competition_id" -> competitionHits(r)
        else -> emptyList()
    }

    fun setParam(name: String, value: String) {
        _params.value = _params.value + (name to value)
        if (name in nameParams) {
            _picked.value = _picked.value - name
            _hits.value = _hits.value - name
            searchJob?.cancel()
            val text = value.trim()
            if (text.length >= 2) {
                searchJob = viewModelScope.launch {
                    runCatching { repository.searchNames(text, 6) }
                        .onSuccess { r -> _hits.value = _hits.value + (name to hitsFor(name, r)) }
                }
            }
        }
    }

    fun pickParam(name: String, hit: NameHit) {
        _picked.value = _picked.value + (name to hit)
        _params.value = _params.value + (name to hit.label)
        _hits.value = _hits.value - name
        _error.value = null
    }

    fun run() {
        val def = _selected.value ?: return
        val built = mutableMapOf<String, JsonPrimitive>()
        val picked = _picked.value
        def.params.forEach { name ->
            val raw = (_params.value[name] ?: "").trim()
            if (raw.isEmpty()) return
            val pick = picked[name]
            if (pick != null) {
                built[name] = JsonPrimitive(pick.id)
                return@forEach
            }
            if (name in nameParams) {
                _error.value = "Search the ${name.replace('_', ' ').removeSuffix(" id")} by name and pick a result from the list."
                return
            }
            if (name in intParams) {
                val n = raw.toIntOrNull()
                if (n == null || n < 1) {
                    _error.value = "${name.replace('_', ' ')} must be a whole number of at least 1."
                    return
                }
                built[name] = JsonPrimitive(n)
            } else {
                built[name] = JsonPrimitive(raw)
            }
        }
        if (def.params.contains("batter_id") && !built.containsKey("batter_id")) {
            _error.value = "Search the batter by name and pick one from the list."
            return
        }
        if (def.params.contains("bowler_id") && !built.containsKey("bowler_id")) {
            _error.value = "Search the bowler by name and pick one from the list."
            return
        }
        _error.value = null
        _busy.value = true
        _result.value = null
        viewModelScope.launch {
            try {
                _result.value = repository.investigate(def.key, JsonObject(built))
            } catch (e: Exception) {
                _error.value = e.userMessage()
            } finally {
                _busy.value = false
            }
        }
    }
}

@Composable
fun DetectiveScreen(viewModel: DetectiveViewModel, onBack: () -> Unit) {
    val defs by viewModel.defs.collectAsStateWithLifecycle()
    val selected by viewModel.selected.collectAsStateWithLifecycle()
    val params by viewModel.params.collectAsStateWithLifecycle()
    val hits by viewModel.hits.collectAsStateWithLifecycle()
    val result by viewModel.result.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()
    val error by viewModel.error.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(title = "Cricket Detective", subtitle = "Fixed investigations with a method and limits", onBack = onBack)
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                InfoNote("Each investigation is a stored query with a fixed rule. KRIKORA shows the rows, the sample size and the limits. It does not guess.")
            }
        }
        if (defs.isEmpty()) item { LoadingView("Loading investigations…") }
        if (defs.isNotEmpty()) {
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp)) {
                    items(defs.size) { index ->
                        SelectablePill(text = defs[index].label, selected = selected?.key == defs[index].key, onClick = { viewModel.select(defs[index]) })
                    }
                }
            }
        }
        selected?.let { def ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle(def.label)
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        if (def.needsBallByBall) {
                            TagLine("NEEDS BALL-BY-BALL DATA")
                            Spacer(Modifier.height(4.dp))
                        }
                        if (def.params.isEmpty()) {
                            Text(text = "This investigation has no inputs.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        def.params.forEach { name ->
                            val value = params[name] ?: ""
                            when {
                                name == "format" -> {
                                    Text(text = "Format (leave blank for all)", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    LazyRow {
                                        items(detectiveFormats.size) { i ->
                                            val f = detectiveFormats[i]
                                            SelectablePill(text = f.ifBlank { "All" }, selected = value == f, onClick = { viewModel.setParam(name, f) })
                                        }
                                    }
                                }
                                name == "situation" -> {
                                    Text(text = "Situation", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    LazyRow {
                                        items(situationOptions.size) { i ->
                                            val s = situationOptions[i]
                                            SelectablePill(text = s.replace('_', ' '), selected = value == s, onClick = { viewModel.setParam(name, s) })
                                        }
                                    }
                                }
                                name in nameParams -> {
                                    NameSearchField(
                                        label = "Search ${name.replace('_', ' ').removeSuffix(" id")} by name",
                                        query = value,
                                        onQueryChange = { viewModel.setParam(name, it) },
                                        hits = hits[name] ?: emptyList(),
                                        onPick = { viewModel.pickParam(name, it) },
                                        modifier = Modifier.padding(vertical = 3.dp),
                                    )
                                }
                                else -> {
                                    OutlinedTextField(
                                        value = value,
                                        onValueChange = { viewModel.setParam(name, it.filter { ch -> ch.isDigit() || ch == '-' }) },
                                        label = { Text(name.replace('_', ' ')) },
                                        singleLine = true,
                                        modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp),
                                    )
                                }
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        SecondaryActionButton(text = if (busy) "Investigating…" else "Run investigation", onClick = { if (!busy) viewModel.run() })
                    }
                }
            }
        }
        if (error != null) item { ErrorView(message = error ?: "") }
        result?.let { r ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Answer")
                    KrikoraCard(padding = PaddingValues(14.dp)) {
                        TagLine(r.recordType ?: "OFFICIAL")
                        Spacer(Modifier.height(8.dp))
                        Text(text = r.answer ?: "No answer text.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface)
                        r.sampleSize?.let { FactRow("Sample size", it.toString()) }
                        r.minimumBallsPerRow?.let { FactRow("Minimum balls per row", it.toString()) }
                    }
                }
            }
            if (r.rows.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Rows · ${r.rows.size}")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            r.rows.forEachIndexed { index, row -> InvestigationRowView(index, row) }
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Method and limits")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        NoteLine(r.method)
                        r.limitations.forEach { NoteLine("• $it") }
                        r.coverage?.let { cov ->
                            NoteLine(listOfNotNull(cov.recordType, cov.matchesInScope?.let { "$it matches in scope" }, cov.sampleSize?.let { "sample $it" }).joinToString(" · "))
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun InvestigationRowView(index: Int, row: JsonObject) {
    val titleKey = listOf("player_name", "team_name", "name", "situation", "venue_name", "competition_name")
        .firstOrNull { row[it] != null && row[it]?.let { v -> jsonText(v).isNotBlank() } == true }
    val title = titleKey?.let { jsonText(row[it]) } ?: "Row ${index + 1}"
    val detail = row.entries
        .filter { it.key != titleKey && it.key != "rank" }
        .take(6)
        .joinToString(" · ") { "${it.key.replace('_', ' ')} ${jsonText(it.value)}" }
    TapRow(title = title, detail = detail, trailing = row["rank"]?.let { jsonText(it) })
}
