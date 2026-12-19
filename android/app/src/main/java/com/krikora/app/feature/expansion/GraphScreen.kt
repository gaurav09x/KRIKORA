package com.krikora.app.feature.expansion

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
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
import com.krikora.app.core.network.GraphNeighborsResponse
import com.krikora.app.core.network.GraphNode
import com.krikora.app.core.network.GraphOverviewResponse
import com.krikora.app.core.network.GraphSearchResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class GraphViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _overview = MutableStateFlow(LoadState<GraphOverviewResponse>())
    val overview = _overview.asStateFlow()
    private val _query = MutableStateFlow("")
    val query = _query.asStateFlow()
    private val _results = MutableStateFlow<GraphSearchResponse?>(null)
    val results = _results.asStateFlow()
    private val _searching = MutableStateFlow(false)
    val searching = _searching.asStateFlow()
    private val _searchError = MutableStateFlow<String?>(null)
    val searchError = _searchError.asStateFlow()
    private val _neighbors = MutableStateFlow(LoadState<GraphNeighborsResponse>(loading = false))
    val neighbors = _neighbors.asStateFlow()
    private val _openNode = MutableStateFlow<GraphNode?>(null)
    val openNode = _openNode.asStateFlow()

    init { viewModelScope.launch { _overview.runLoad { repository.graphOverview() } } }

    fun setQuery(v: String) { _query.value = v }

    fun search() {
        val q = _query.value.trim()
        if (q.length < 2) {
            _searchError.value = "Type at least 2 characters to search."
            return
        }
        _searchError.value = null
        _searching.value = true
        _results.value = null
        viewModelScope.launch {
            try {
                _results.value = repository.graphSearch(q)
            } catch (e: Exception) {
                _searchError.value = e.userMessage()
            } finally {
                _searching.value = false
            }
        }
    }

    fun open(node: GraphNode) {
        if (node.entityType.isBlank() || node.entityId < 1) return
        _openNode.value = node
        viewModelScope.launch { _neighbors.runLoad { repository.graphNeighbors(node.entityType, node.entityId) } }
    }

    fun closeNode() { _openNode.value = null }
}

@Composable
fun GraphScreen(viewModel: GraphViewModel, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit, onOpenTeam: (Int) -> Unit, onOpenMatch: (Int) -> Unit) {
    val overview by viewModel.overview.collectAsStateWithLifecycle()
    val query by viewModel.query.collectAsStateWithLifecycle()
    val results by viewModel.results.collectAsStateWithLifecycle()
    val searching by viewModel.searching.collectAsStateWithLifecycle()
    val searchError by viewModel.searchError.collectAsStateWithLifecycle()
    val neighbors by viewModel.neighbors.collectAsStateWithLifecycle()
    val openNode by viewModel.openNode.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Connections Graph", subtitle = "How players, teams, venues and competitions link", onBack = onBack) }
        if (openNode != null) {
            val node = openNode!!
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Around ${node.label}")
                    SecondaryActionButton(text = "Back to search", onClick = { viewModel.closeNode() })
                }
            }
            if (neighbors.loading && neighbors.data == null) item { LoadingView("Loading connections…") }
            if (neighbors.error != null && neighbors.data == null) item { ErrorView(message = neighbors.error ?: "", onRetry = { viewModel.open(node) }) }
            neighbors.data?.let { n ->
                val edgeCounts = n.edges.groupingBy { it.relation }.eachCount().toList().sortedByDescending { it.second }
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Summary")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            TagLine(n.root?.entityType?.uppercase() ?: "ENTITY")
                            Spacer(Modifier.height(6.dp))
                            FactRow("Linked nodes", n.nodes.size.toString())
                            FactRow("Links", n.edges.size.toString())
                            edgeCounts.forEach { (rel, count) -> FactRow(rel.replace('_', ' '), count.toString()) }
                            if (n.truncated) NoteLine("This list is cut off at ${n.limit} links. Search the entity to see a smaller part.")
                            NoteLine(n.note)
                        }
                    }
                }
                val grouped = n.nodes.groupBy { it.entityType }
                grouped.forEach { (type, list) ->
                    item {
                        Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                            SectionTitle("$type · ${list.size}")
                            KrikoraCard(padding = PaddingValues(8.dp)) {
                                list.forEach { linked ->
                                    val detail = listOfNotNull(linked.country, linked.role, linked.teamType).joinToString(" · ")
                                    val tap: (() -> Unit)? = when (linked.entityType) {
                                        "player" -> ({ onOpenPlayer(linked.entityId) })
                                        "team" -> ({ onOpenTeam(linked.entityId) })
                                        "match" -> ({ onOpenMatch(linked.entityId) })
                                        else -> null
                                    }
                                    TapRow(title = linked.label, detail = detail.ifBlank { linked.entityType }, onClick = tap)
                                }
                            }
                        }
                    }
                }
            }
        } else {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        OutlinedTextField(
                            value = query,
                            onValueChange = { viewModel.setQuery(it) },
                            label = { Text("Search a player, team, competition or venue") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Spacer(Modifier.height(6.dp))
                        SecondaryActionButton(text = if (searching) "Searching…" else "Search", onClick = { if (!searching) viewModel.search() })
                        if (searchError != null) {
                            Spacer(Modifier.height(4.dp))
                            Text(text = searchError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                        }
                    }
                }
            }
            results?.let { r ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Results · ${r.results.size}")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            if (r.results.isEmpty()) {
                                Text(text = "No stored entity matches this search.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            r.results.forEach { node ->
                                TapRow(
                                    title = node.label,
                                    detail = listOfNotNull(node.entityType, node.country).joinToString(" · "),
                                    trailing = "Open",
                                    onClick = { viewModel.open(node) },
                                )
                            }
                        }
                    }
                }
            }
            overview.data?.let { o ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Stored graph")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            FactRow("Players", o.counts.players.toString())
                            FactRow("Teams", o.counts.teams.toString())
                            FactRow("Competitions", o.counts.competitions.toString())
                            FactRow("Venues", o.counts.venues.toString())
                            FactRow("Matches", o.counts.matches.toString())
                            Spacer(Modifier.height(4.dp))
                            o.relations.forEach { rel ->
                                Text(
                                    text = "${rel.label}: ${rel.key}",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                            NoteLine(o.note)
                        }
                    }
                }
            }
        }
    }
}
