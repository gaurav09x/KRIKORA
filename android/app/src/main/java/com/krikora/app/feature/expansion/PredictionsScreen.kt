package com.krikora.app.feature.expansion

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.PredictionLeaderboardResponse
import com.krikora.app.core.network.PredictionStatusResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class PredictionsViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _status = MutableStateFlow(LoadState<PredictionStatusResponse>())
    val status = _status.asStateFlow()
    private val _board = MutableStateFlow(LoadState<PredictionLeaderboardResponse>(loading = false))
    val board = _board.asStateFlow()

    init { load() }

    fun load() {
        viewModelScope.launch { _status.runLoad { repository.predictionStatus() } }
        viewModelScope.launch { _board.runLoad { repository.predictionLeaderboard() } }
    }
}

@Composable
fun PredictionsScreen(viewModel: PredictionsViewModel, onBack: () -> Unit) {
    val status by viewModel.status.collectAsStateWithLifecycle()
    val board by viewModel.board.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Prediction Arena", subtitle = "Free community predictions · no betting", onBack = onBack) }
        item { OfflineBanner(fromCache = status.fromCache, cachedAt = status.cachedAt) }
        if (status.loading && status.data == null) item { LoadingView("Checking arena status…") }
        if (status.error != null && status.data == null) item { ErrorView(message = status.error ?: "", onRetry = { viewModel.load() }) }
        status.data?.let { s ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Status")
                    KrikoraCard(padding = PaddingValues(14.dp)) {
                        TagLine(s.status.replace('_', ' '), if (s.available) "AVAILABLE" else "NOT AVAILABLE")
                        Text(
                            text = s.reason ?: "The arena is not open yet.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier.padding(top = 8.dp),
                        )
                        if (s.notImplemented.isNotEmpty()) {
                            Spacer(Modifier.height(6.dp))
                            Text(text = "Not built yet", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface)
                            s.notImplemented.forEach { NoteLine("• $it") }
                        }
                        s.safety?.let { NoteLine(it) }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Arena rules")
                    KrikoraCard(padding = PaddingValues(14.dp)) {
                        FactRow("Entry cost", s.rules.entryCost ?: "—")
                        FactRow("Money features", if (s.rules.monetaryFeatures) "Yes" else "No")
                        FactRow("Betting odds", if (s.rules.bettingOdds) "Yes" else "No")
                        s.rules.scoring.forEach { (key, points) ->
                            FactRow("${key.replace('_', ' ')} points", points.toString())
                        }
                        NoteLine(s.rules.editingRule)
                        NoteLine(s.rules.evaluationRule)
                    }
                }
            }
        }
        if (board.loading && board.data == null) item { LoadingView("Loading leaderboard…") }
        if (board.error != null && board.data == null) item { ErrorView(message = board.error ?: "", onRetry = { viewModel.load() }) }
        board.data?.let { b ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Leaderboard")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        TagLine(b.status.replace('_', ' '))
                        if (b.leaderboard.isEmpty()) {
                            Text(
                                text = b.note ?: "No entries yet.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(top = 6.dp),
                            )
                        } else {
                            b.leaderboard.forEachIndexed { index, entry ->
                                TapRow(title = "Entry ${index + 1}", detail = jsonText(entry))
                            }
                            NoteLine(b.note)
                        }
                    }
                }
            }
        }
    }
}
