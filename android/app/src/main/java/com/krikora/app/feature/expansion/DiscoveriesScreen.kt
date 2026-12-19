package com.krikora.app.feature.expansion

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.DiscoveriesResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.formatDate
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class DiscoveriesViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _state = MutableStateFlow(LoadState<DiscoveriesResponse>())
    val state = _state.asStateFlow()
    private val _category = MutableStateFlow<String?>(null)
    val category = _category.asStateFlow()

    init { load() }

    fun select(value: String?) {
        if (_category.value == value) return
        _category.value = value
        load()
    }

    fun load() {
        viewModelScope.launch { _state.runLoad { repository.discoveries(_category.value, null) } }
    }
}

@Composable
fun DiscoveriesScreen(viewModel: DiscoveriesViewModel, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit, onOpenMatch: (Int) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val category by viewModel.category.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Anomaly Hunter", subtitle = "Statistical outliers from stored data", onBack = onBack) }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                InfoNote("A discovery is a number that is far from its baseline. Each one shows the rule, the baseline and the sample size. It describes data. It does not explain why it happened.")
            }
        }
        val cats = state.data?.availableCategories ?: emptyList()
        if (cats.isNotEmpty()) {
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp)) {
                    item { SelectablePill(text = "All", selected = category == null, onClick = { viewModel.select(null) }) }
                    items(cats.size) { index ->
                        SelectablePill(text = cats[index].replace('_', ' '), selected = category == cats[index], onClick = { viewModel.select(cats[index]) })
                    }
                }
            }
        }
        if (state.loading && state.data == null) item { LoadingView("Searching for outliers…") }
        if (state.error != null && state.data == null) item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        state.data?.let { data ->
            if (data.discoveries.isEmpty()) {
                item { Column(modifier = Modifier.padding(horizontal = 16.dp)) { InfoNote("No discovery met the rule in this scope.") } }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Discoveries · ${data.discoveries.size}")
                }
            }
            items(data.discoveries.size) { index ->
                val d = data.discoveries[index]
                Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)) {
                    KrikoraCard(padding = PaddingValues(14.dp)) {
                        TagLine((d.category ?: d.discoveryType).replace('_', ' ').uppercase(), d.baseline.format ?: "ALL FORMATS")
                        Spacer(Modifier.height(6.dp))
                        Text(
                            text = d.title,
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            fontWeight = FontWeight.Bold,
                        )
                        Spacer(Modifier.height(4.dp))
                        Text(text = d.explanation, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(Modifier.height(6.dp))
                        val lines = statLines(d.statistics)
                        if (lines.isNotEmpty()) {
                            lines.forEach { line ->
                                Text(text = line, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurface)
                            }
                        }
                        FactRow("Entity", "${d.entity.name} (${d.entity.type})")
                        d.sampleSize?.let { FactRow("Sample size", it.toString()) }
                        FactRow("Baseline", listOfNotNull(d.baseline.format, d.baseline.scope).joinToString(" · "))
                        d.date?.let { FactRow("Date", formatDate(it)) }
                        NoteLine("Method: ${d.method ?: "—"}")
                        NoteLine("Version ${d.version ?: "—"}")
                        Spacer(Modifier.height(4.dp))
                        val playerId = if (d.entity.type == "player") d.entity.id else 0
                        if (playerId > 0) {
                            TapRow(title = "Open ${d.entity.name}", detail = "Player profile", trailing = "→", onClick = { onOpenPlayer(playerId) })
                        } else if ((d.matchId ?: 0) > 0) {
                            TapRow(title = "Open match ${d.matchId}", detail = "Match centre", trailing = "→", onClick = { onOpenMatch(d.matchId ?: 0) })
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    NoteLine(data.methodologyNote)
                }
            }
        }
    }
}
