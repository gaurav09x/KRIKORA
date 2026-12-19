package com.krikora.app.feature.expansion

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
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
import com.krikora.app.core.network.CommunityLeaderboardsResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.dec
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class CommunityBoardsViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _state = MutableStateFlow(LoadState<CommunityLeaderboardsResponse>())
    val state = _state.asStateFlow()

    init { load() }

    fun load() {
        viewModelScope.launch { _state.runLoad { repository.communityLeaderboards() } }
    }
}

@Composable
fun CommunityBoardsScreen(viewModel: CommunityBoardsViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Community Leaderboards", subtitle = "Community-scored matches only · unverified", onBack = onBack) }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading && state.data == null) item { LoadingView("Loading leaderboards…") }
        if (state.error != null && state.data == null) item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load() }) }
        state.data?.let { data ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        TagLine(data.recordType ?: "COMMUNITY_UNVERIFIED")
                        Text(
                            text = data.notice ?: "Community scores are not official cricket records.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(top = 6.dp),
                        )
                        FactRow("Community matches considered", data.matchesConsidered.toString())
                    }
                }
            }
            if (data.matchesConsidered == 0) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        InfoNote("No published community match exists yet, so there are no rows. Score and publish a community match to fill these boards.")
                    }
                }
            }
            if (data.batting.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Batting")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            data.batting.forEachIndexed { index, row ->
                                TapRow(
                                    title = "${index + 1}. ${row.name}",
                                    detail = "${row.runs} runs · ${row.innings} inn · avg ${dec(row.average)} · SR ${dec(row.strikeRate, 1)} · ${row.matches} matches",
                                )
                            }
                        }
                    }
                }
            }
            if (data.bowling.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Bowling")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            data.bowling.forEachIndexed { index, row ->
                                TapRow(
                                    title = "${index + 1}. ${row.name}",
                                    detail = "${row.wickets} wickets · ${row.runs} runs · ${row.matches} matches · econ ${dec(row.economy)}",
                                )
                            }
                        }
                    }
                }
            }
            if (data.teams.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Teams")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            data.teams.forEachIndexed { index, row ->
                                TapRow(
                                    title = "${index + 1}. ${row.team}",
                                    detail = "${row.matches} matches · ${row.wins} wins · ${row.runs} runs",
                                )
                            }
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    data.minimumNote?.let { InfoNote(it) }
                }
            }
        }
    }
}
