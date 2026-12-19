package com.krikora.app.feature.matches

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.MatchCountryOption
import com.krikora.app.core.network.MatchFormatOption
import com.krikora.app.core.network.MatchSummary
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.MatchCard
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class MatchesUiState(
    val format: String? = null,
    val gender: String? = null,
    val country: String? = null,
    val sort: String = "date_desc",
    val matches: List<MatchSummary> = emptyList(),
    val page: Int = 1,
    val pages: Int = 1,
    val total: Int = 0,
    val loading: Boolean = true,
    val loadingMore: Boolean = false,
    val error: String? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
    val formats: List<MatchFormatOption> = emptyList(),
    val countries: List<MatchCountryOption> = emptyList(),
    val optionsNote: String? = null,
)

class MatchesViewModel(private val repository: CricketRepository) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(MatchesUiState())
    val state = _state.asStateFlow()

    init {
        loadOptions()
        load(reset = true)
    }

    fun setFormat(format: String?) {
        _state.value = _state.value.copy(format = format)
        load(reset = true)
    }

    fun setGender(gender: String?) {
        _state.value = _state.value.copy(gender = gender)
        load(reset = true)
    }

    fun setCountry(country: String?) {
        _state.value = _state.value.copy(country = country)
        load(reset = true)
    }

    fun toggleSort() {
        val next = if (_state.value.sort == "date_desc") "date_asc" else "date_desc"
        _state.value = _state.value.copy(sort = next)
        load(reset = true)
    }

    fun loadOptions() {
        viewModelScope.launch {
            runCatching { repository.matchOptions() }.onSuccess { result ->
                _state.value = _state.value.copy(
                    formats = result.data.formats,
                    countries = result.data.countries,
                    optionsNote = result.data.note,
                )
            }
        }
    }

    fun load(reset: Boolean) {
        val current = _state.value
        val nextPage = if (reset) 1 else current.page + 1
        _state.value = if (reset) {
            current.copy(loading = true, error = null)
        } else {
            current.copy(loadingMore = true, error = null)
        }
        viewModelScope.launch {
            try {
                val result = repository.matches(
                    format = current.format,
                    gender = current.gender,
                    country = current.country,
                    sort = current.sort,
                    page = nextPage,
                )
                val page = result.data
                _state.value = _state.value.copy(
                    matches = if (reset) page.items else _state.value.matches + page.items,
                    page = page.page,
                    pages = page.pages,
                    total = page.total,
                    loading = false,
                    loadingMore = false,
                    fromCache = result.fromCache,
                    cachedAt = result.cachedAt,
                    error = null,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loading = false, loadingMore = false, error = e.userMessage())
            }
        }
    }
}

@Composable
fun MatchesScreen(viewModel: MatchesViewModel, onOpenMatch: (Int) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    Column(modifier = Modifier.fillMaxSize()) {
        ScreenHeader(
            title = "Matches",
            subtitle = if (state.total > 0) "${state.total} verified historical matches" else "Verified historical scorecards",
        )
        if (state.formats.isNotEmpty()) {
            Text(
                text = "Format",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 2.dp),
            )
            LazyRowPills {
                item { SelectablePill("All formats", state.format == null) { viewModel.setFormat(null) } }
                state.formats.forEach { option ->
                    item {
                        SelectablePill("${option.label} (${option.matches})", state.format == option.code) {
                            viewModel.setFormat(option.code)
                        }
                    }
                }
            }
        } else {
            LazyRowPills {
                item { SelectablePill("All formats", state.format == null) { viewModel.setFormat(null) } }
                item { SelectablePill("Test", state.format == "Test") { viewModel.setFormat("Test") } }
                item { SelectablePill("ODI", state.format == "ODI") { viewModel.setFormat("ODI") } }
                item { SelectablePill("T20I", state.format == "T20") { viewModel.setFormat("T20") } }
            }
        }
        if (state.countries.isNotEmpty()) {
            Text(
                text = "Country",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 2.dp),
            )
            LazyRowPills {
                item { SelectablePill("All countries", state.country == null) { viewModel.setCountry(null) } }
                state.countries.forEach { option ->
                    item {
                        SelectablePill("${option.name} (${option.matches})", state.country == option.name) {
                            viewModel.setCountry(option.name)
                        }
                    }
                }
            }
        }
        LazyRowPills {
            item { SelectablePill("All", state.gender == null) { viewModel.setGender(null) } }
            item { SelectablePill("Men", state.gender == "male") { viewModel.setGender("male") } }
            item { SelectablePill("Women", state.gender == "female") { viewModel.setGender("female") } }
        }
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 2.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            SecondaryActionButton(
                text = if (state.sort == "date_desc") "Newest first" else "Oldest first",
                onClick = { viewModel.toggleSort() },
            )
        }

        LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(top = 4.dp, bottom = 24.dp)) {
            item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
            if (state.loading) {
                item { LoadingView("Loading matches…") }
            }
            if (!state.loading && state.error != null && state.matches.isEmpty()) {
                item { ErrorView(message = state.error ?: "", onRetry = { viewModel.load(reset = true) }) }
            }
            if (!state.loading && state.matches.isEmpty() && state.error == null) {
                item {
                    Text(
                        text = "No stored matches for these filters. Try another format, country or gender.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(24.dp),
                    )
                }
            }
            items(state.matches.size) { index ->
                val match = state.matches[index]
                MatchCard(match = match, onClick = { onOpenMatch(match.id) })
            }
            if (state.error != null && state.matches.isNotEmpty()) {
                item {
                    Text(
                        text = state.error ?: "",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error,
                        modifier = Modifier.padding(16.dp),
                    )
                }
            }
            if (state.page < state.pages) {
                item {
                    Row(modifier = Modifier.fillMaxWidth().padding(16.dp), horizontalArrangement = Arrangement.Center) {
                        SecondaryActionButton(
                            text = if (state.loadingMore) "Loading…" else "Load more",
                            onClick = { if (!state.loadingMore) viewModel.load(reset = false) },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun LazyRowPills(content: androidx.compose.foundation.lazy.LazyListScope.() -> Unit) {
    androidx.compose.foundation.lazy.LazyRow(
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp),
        content = content,
    )
}
