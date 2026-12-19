package com.krikora.app.feature.coverage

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
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.CoverageSummary
import com.krikora.app.core.network.Freshness
import com.krikora.app.core.network.LiveStatus
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.FreshnessCard
import com.krikora.app.ui.components.KeyValueRow
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.LiveDisabledCard
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.StatTile
import com.krikora.app.ui.coverageStatusLabel
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class CoverageUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val coverage: CoverageSummary? = null,
    val freshness: Freshness? = null,
    val live: LiveStatus? = null,
)

class CoverageViewModel(private val repository: CricketRepository) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(CoverageUiState())
    val state = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        _state.value = _state.value.copy(loading = true, error = null)
        viewModelScope.launch {
            try {
                val coverage = runCatching { repository.coverageSummary() }.getOrNull()
                val freshness = runCatching { repository.freshness(null) }.getOrNull()
                val live = runCatching { repository.liveStatus() }.getOrNull()
                if (coverage == null && freshness == null) {
                    throw IllegalStateException("Coverage data is not reachable.")
                }
                _state.value = CoverageUiState(
                    loading = false,
                    error = null,
                    coverage = coverage?.data,
                    freshness = freshness?.data,
                    live = live?.data,
                    fromCache = (coverage?.fromCache == true) || (freshness?.fromCache == true),
                    cachedAt = listOfNotNull(coverage?.cachedAt, freshness?.cachedAt).minOrNull(),
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, error = e.userMessage())
            }
        }
    }
}

@Composable
fun CoverageScreen(viewModel: CoverageViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val coverage = state.coverage
    val overall = coverage?.overall

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Data coverage", subtitle = "What KRIKORA has, and what it does not have", onBack = onBack) }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading) item { LoadingView("Loading coverage…") }
        if (!state.loading && state.error != null && coverage == null) {
            item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        }
        if (state.freshness != null) item { FreshnessCard(state.freshness) }

        if (overall != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Overall")
                    KrikoraCard {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Pill(
                                text = coverageStatusLabel(overall.coverageStatus).uppercase(),
                                background = if (overall.gapCount > 0) MaterialTheme.colorScheme.tertiary.copy(alpha = 0.18f) else MaterialTheme.colorScheme.primaryContainer,
                                foreground = if (overall.gapCount > 0) MaterialTheme.colorScheme.tertiary else MaterialTheme.colorScheme.onPrimaryContainer,
                            )
                        }
                        Spacer(Modifier.height(10.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            StatTile("Matches", overall.totalMatches.toString(), Modifier.weight(1f))
                            StatTile("Ball-by-ball", overall.matchesWithBallByBall.toString(), Modifier.weight(1f))
                        }
                        Spacer(Modifier.height(8.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            StatTile("Partial", overall.matchesPartial.toString(), Modifier.weight(1f))
                            StatTile("Gaps", overall.gapCount.toString(), Modifier.weight(1f))
                        }
                        Spacer(Modifier.height(10.dp))
                        KeyValueRow("Earliest match", formatDate(overall.earliestMatchDate))
                        KeyValueRow("Latest match", formatDate(overall.latestMatchDate))
                        KeyValueRow("Last audit", formatDate(overall.lastAuditAt))
                        if (!overall.coverageLabel.isNullOrBlank()) {
                            Spacer(Modifier.height(4.dp))
                            Text(text = overall.coverageLabel, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = "The latest match date is not a completeness date. Coverage compares stored matches against the known source catalogue. Complete for the catalogue does not mean worldwide complete.",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }

        if (coverage != null && coverage.formats.isNotEmpty()) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("By format")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        coverage.formats.forEach { f ->
                            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(text = f.format, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.Bold)
                                    Text(
                                        text = "${f.totalMatches} matches · latest ${formatDate(f.latestMatchDate)}",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                    Text(
                                        text = coverageStatusLabel(f.coverageStatus) + if (f.gapCount > 0) " · ${f.gapCount} gaps" else "",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = if (f.gapCount > 0) MaterialTheme.colorScheme.tertiary else MaterialTheme.colorScheme.primary,
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Known gaps and limits")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text(text = "· IPL match-number gaps and one date gap (2021) are recorded in the coverage audit. They are shown, not hidden.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(6.dp))
                    Text(text = "· Country / home-away splits: not in the source. Not available.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(6.dp))
                    Text(text = "· Pace vs spin, shot zones, wagon wheel, pitch map: no coordinates or bowler type in the source. Not provided.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(6.dp))
                    Text(text = "· Domestic competitions from other Cricsheet archives are not imported yet.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }

        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp).padding(top = 4.dp)) {
                SectionTitle("Live data")
                LiveDisabledCard(state.live)
            }
        }
    }
}
