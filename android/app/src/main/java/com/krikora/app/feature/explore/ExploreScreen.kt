package com.krikora.app.feature.explore

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.R
import com.krikora.app.core.network.CompetitionListItem
import com.krikora.app.core.network.PlayerListItem
import com.krikora.app.core.network.SearchResponse
import com.krikora.app.core.network.TeamListItem
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.IconBadge
import com.krikora.app.ui.PlayerAvatar
import com.krikora.app.ui.TeamBadge
import com.krikora.app.ui.flagEmoji
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.formatDate
import com.krikora.app.ui.matchTypeLabel
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class ExploreUiState(
    val tab: Int = 0,
    val query: String = "",
    val searching: Boolean = false,
    val searchLoading: Boolean = false,
    val searchError: String? = null,
    val results: SearchResponse? = null,
    val browseLoading: Boolean = false,
    val loadingMore: Boolean = false,
    val browseError: String? = null,
    val players: List<PlayerListItem> = emptyList(),
    val playersPage: Int = 0,
    val playersPages: Int = 0,
    val playersTotal: Int = 0,
    val teams: List<TeamListItem> = emptyList(),
    val teamsPage: Int = 0,
    val teamsPages: Int = 0,
    val teamsTotal: Int = 0,
    val competitions: List<CompetitionListItem> = emptyList(),
    val compsPage: Int = 0,
    val compsPages: Int = 0,
    val compsTotal: Int = 0,
    val browseLoaded: Boolean = false,
)

class ExploreViewModel(private val repository: CricketRepository) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(ExploreUiState())
    val state = _state.asStateFlow()
    private var searchJob: Job? = null

    init {
        loadBrowse()
    }

    fun onQueryChange(value: String) {
        _state.value = _state.value.copy(query = value)
        searchJob?.cancel()
        val q = value.trim()
        if (q.isEmpty()) {
            _state.value = _state.value.copy(searching = false, searchLoading = false, results = null, searchError = null)
            return
        }
        _state.value = _state.value.copy(searching = true, searchLoading = true, searchError = null)
        searchJob = viewModelScope.launch {
            delay(250)
            runSearch(q)
        }
    }

    fun clearSearch() {
        searchJob?.cancel()
        _state.value = _state.value.copy(query = "", searching = false, searchLoading = false, results = null, searchError = null)
    }

    fun setTab(tab: Int) {
        searchJob?.cancel()
        _state.value = _state.value.copy(tab = tab, searching = false, searchLoading = false, results = null, searchError = null, query = "")
        if (!_state.value.browseLoaded) loadBrowse()
    }

    fun submitSearch() {
        val q = _state.value.query.trim()
        if (q.isEmpty()) {
            _state.value = _state.value.copy(searchError = "Type a name or word to search.")
            return
        }
        searchJob?.cancel()
        _state.value = _state.value.copy(searching = true, searchLoading = true, searchError = null)
        searchJob = viewModelScope.launch { runSearch(q) }
    }

    private suspend fun runSearch(q: String) {
        try {
            val response = repository.search(q)
            _state.value = _state.value.copy(searchLoading = false, results = response, searchError = null)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            _state.value = _state.value.copy(searchLoading = false, searchError = e.userMessage())
        }
    }

    fun loadBrowse() {
        _state.value = _state.value.copy(browseLoading = true, browseError = null)
        viewModelScope.launch {
            try {
                val players = runCatching { repository.players(page = 1) }.getOrNull()
                val teams = runCatching { repository.teams(page = 1) }.getOrNull()
                val competitions = runCatching { repository.competitions(page = 1) }.getOrNull()
                val anyError = listOf(players, teams, competitions).all { it == null }
                _state.value = _state.value.copy(
                    browseLoading = false,
                    browseLoaded = !anyError,
                    browseError = if (anyError) "No connection. Browse lists need a first successful load." else null,
                    players = players?.data?.items ?: _state.value.players,
                    playersPage = players?.data?.page ?: _state.value.playersPage,
                    playersPages = players?.data?.pages ?: _state.value.playersPages,
                    playersTotal = players?.data?.total ?: _state.value.playersTotal,
                    teams = teams?.data?.items ?: _state.value.teams,
                    teamsPage = teams?.data?.page ?: _state.value.teamsPage,
                    teamsPages = teams?.data?.pages ?: _state.value.teamsPages,
                    teamsTotal = teams?.data?.total ?: _state.value.teamsTotal,
                    competitions = competitions?.data?.items ?: _state.value.competitions,
                    compsPage = competitions?.data?.page ?: _state.value.compsPage,
                    compsPages = competitions?.data?.pages ?: _state.value.compsPages,
                    compsTotal = competitions?.data?.total ?: _state.value.compsTotal,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(browseLoading = false, browseError = e.userMessage())
            }
        }
    }

    fun loadMorePlayers() {
        val s = _state.value
        if (s.loadingMore || s.playersPage >= s.playersPages) return
        _state.value = s.copy(loadingMore = true)
        viewModelScope.launch {
            try {
                val result = repository.players(page = s.playersPage + 1).data
                _state.value = _state.value.copy(
                    loadingMore = false,
                    players = (_state.value.players + result.items).distinctBy { it.id },
                    playersPage = result.page,
                    playersPages = result.pages,
                    playersTotal = result.total,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loadingMore = false, browseError = e.userMessage())
            }
        }
    }

    fun loadMoreTeams() {
        val s = _state.value
        if (s.loadingMore || s.teamsPage >= s.teamsPages) return
        _state.value = s.copy(loadingMore = true)
        viewModelScope.launch {
            try {
                val result = repository.teams(page = s.teamsPage + 1).data
                _state.value = _state.value.copy(
                    loadingMore = false,
                    teams = (_state.value.teams + result.items).distinctBy { it.id },
                    teamsPage = result.page,
                    teamsPages = result.pages,
                    teamsTotal = result.total,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loadingMore = false, browseError = e.userMessage())
            }
        }
    }

    fun loadMoreCompetitions() {
        val s = _state.value
        if (s.loadingMore || s.compsPage >= s.compsPages) return
        _state.value = s.copy(loadingMore = true)
        viewModelScope.launch {
            try {
                val result = repository.competitions(page = s.compsPage + 1).data
                _state.value = _state.value.copy(
                    loadingMore = false,
                    competitions = (_state.value.competitions + result.items).distinctBy { it.id },
                    compsPage = result.page,
                    compsPages = result.pages,
                    compsTotal = result.total,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(loadingMore = false, browseError = e.userMessage())
            }
        }
    }
}

@Composable
fun ExploreScreen(
    viewModel: ExploreViewModel,
    onOpenPlayer: (Int) -> Unit,
    onOpenTeam: (Int) -> Unit,
    onOpenCompetition: (Int) -> Unit,
    onOpenMatch: (Int) -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 28.dp)) {
        item {
            ScreenHeader(title = "Explore", subtitle = "Search players, teams, competitions, matches")
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                OutlinedTextField(
                    value = state.query,
                    onValueChange = { viewModel.onQueryChange(it) },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Search KRIKORA") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                    keyboardActions = KeyboardActions(onSearch = { viewModel.submitSearch() }),
                    trailingIcon = {
                        if (state.query.isNotEmpty()) {
                            Text(
                                text = "Clear",
                                style = MaterialTheme.typography.labelLarge,
                                color = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.clickable { viewModel.clearSearch() },
                            )
                        }
                    },
                )
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SecondaryActionButton(text = if (state.searchLoading) "Searching…" else "Search", onClick = { if (!state.searchLoading) viewModel.submitSearch() })
                    if (state.searchError != null) {
                        Text(text = state.searchError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error, modifier = Modifier.weight(1f))
                    }
                }
            }
        }

        if (state.searching) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    state.results?.let { results -> SearchResults(results, onOpenPlayer, onOpenTeam, onOpenCompetition, onOpenMatch) }
                }
            }
        } else {
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp)) {
                    item { SelectablePill("Players", state.tab == 0) { viewModel.setTab(0) } }
                    item { SelectablePill("Teams", state.tab == 1) { viewModel.setTab(1) } }
                    item { SelectablePill("Competitions", state.tab == 2) { viewModel.setTab(2) } }
                }
            }
            if (state.browseLoading) {
                item { LoadingView("Loading…") }
            }
            if (state.browseError != null) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        Text(text = state.browseError ?: "", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(Modifier.height(8.dp))
                        SecondaryActionButton(text = "Try again", onClick = { viewModel.loadBrowse() })
                    }
                }
            }
            when (state.tab) {
                0 -> {
                    item {
                        Text(
                            text = if (state.playersTotal > 0) {
                                "${state.playersTotal} players stored · showing ${state.players.size}. Scroll down to load more."
                            } else {
                                "${state.players.size} players stored."
                            },
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                        )
                    }
                    items(state.players.size) { index ->
                        val player = state.players[index]
                        KrikoraCard(modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp), onClick = { onOpenPlayer(player.id) }) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                PlayerAvatar(name = player.fullName ?: player.name, photoUrl = player.photoUrl, size = 40.dp)
                                Spacer(Modifier.width(10.dp))
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(text = player.fullName?.takeIf { it.isNotBlank() } ?: player.name, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text(text = "${player.matches} matches · ${player.careerRuns} runs · ${player.careerWickets} wickets", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                    if (state.playersPage < state.playersPages) {
                        item {
                            LaunchedEffect(state.players.size) { viewModel.loadMorePlayers() }
                            LoadMoreFooter(
                                loading = state.loadingMore,
                                text = "Load more players (${state.players.size} of ${state.playersTotal})",
                                onClick = { viewModel.loadMorePlayers() },
                            )
                        }
                    }
                }
                1 -> {
                    item {
                        Text(
                            text = if (state.teamsTotal > 0) {
                                "${state.teamsTotal} teams stored · showing ${state.teams.size}. Scroll down to load more."
                            } else {
                                "${state.teams.size} teams stored."
                            },
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                        )
                    }
                    items(state.teams.size) { index ->
                        val team = state.teams[index]
                        KrikoraCard(modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp), onClick = { onOpenTeam(team.id) }) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                TeamBadge(name = team.name, country = team.country, teamType = team.teamType, size = 40.dp)
                                Spacer(Modifier.width(10.dp))
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(text = team.name, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text(
                                        text = "${team.matches} matches" + (team.country?.let { " · ${flagEmoji(it)} $it" } ?: ""),
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                                team.teamType?.let { Pill(text = it.uppercase()) }
                            }
                        }
                    }
                    if (state.teamsPage < state.teamsPages) {
                        item {
                            LaunchedEffect(state.teams.size) { viewModel.loadMoreTeams() }
                            LoadMoreFooter(
                                loading = state.loadingMore,
                                text = "Load more teams (${state.teams.size} of ${state.teamsTotal})",
                                onClick = { viewModel.loadMoreTeams() },
                            )
                        }
                    }
                }
                else -> {
                    item {
                        Text(
                            text = if (state.compsTotal > 0) {
                                "${state.compsTotal} competitions stored · showing ${state.competitions.size}. Scroll down to load more."
                            } else {
                                "${state.competitions.size} competitions stored."
                            },
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                        )
                    }
                    items(state.competitions.size) { index ->
                        val comp = state.competitions[index]
                        KrikoraCard(modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp), onClick = { onOpenCompetition(comp.id) }) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                IconBadge(painterResource(R.drawable.ic_trophy), size = 40.dp)
                                Spacer(Modifier.width(10.dp))
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(text = comp.name, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                    Spacer(Modifier.height(4.dp))
                                    Text(
                                        text = "${comp.matches} matches · ${comp.seasons} seasons · ${formatDate(comp.firstMatch)} to ${formatDate(comp.latestMatch)}",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                            }
                        }
                    }
                    if (state.compsPage < state.compsPages) {
                        item {
                            LaunchedEffect(state.competitions.size) { viewModel.loadMoreCompetitions() }
                            LoadMoreFooter(
                                loading = state.loadingMore,
                                text = "Load more competitions (${state.competitions.size} of ${state.compsTotal})",
                                onClick = { viewModel.loadMoreCompetitions() },
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun LoadMoreFooter(loading: Boolean, text: String, onClick: () -> Unit) {
    Row(modifier = Modifier.fillMaxWidth().padding(16.dp), horizontalArrangement = Arrangement.Center) {
        SecondaryActionButton(text = if (loading) "Loading…" else text, onClick = { if (!loading) onClick() })
    }
}

@Composable
private fun SearchResults(
    results: SearchResponse,
    onOpenPlayer: (Int) -> Unit,
    onOpenTeam: (Int) -> Unit,
    onOpenCompetition: (Int) -> Unit,
    onOpenMatch: (Int) -> Unit,
) {
    val groups = results.groups
    val empty = groups.players.isEmpty() && groups.teams.isEmpty() && groups.venues.isEmpty() && groups.competitions.isEmpty() && groups.matches.isEmpty()
    if (empty) {
        SectionTitle("Results")
        Text(
            text = "No results for \"${results.query ?: ""}\". Check the spelling or try another name.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        return
    }
    if (groups.players.isNotEmpty()) {
        SectionTitle("Players")
        groups.players.forEach { player ->
            KrikoraCard(modifier = Modifier.padding(vertical = 4.dp), onClick = { onOpenPlayer(player.id) }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    PlayerAvatar(name = player.fullName ?: player.name, photoUrl = player.photoUrl, size = 36.dp)
                    Spacer(Modifier.width(10.dp))
                    Column {
                        Text(text = player.fullName?.takeIf { it.isNotBlank() } ?: player.name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface)
                        Text(text = "${player.matches} matches", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
    if (groups.teams.isNotEmpty()) {
        SectionTitle("Teams")
        groups.teams.forEach { team ->
            KrikoraCard(modifier = Modifier.padding(vertical = 4.dp), onClick = { onOpenTeam(team.id) }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    TeamBadge(name = team.name, country = team.country, teamType = team.teamType, size = 34.dp)
                    Spacer(Modifier.width(10.dp))
                    Text(text = team.name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface)
                }
            }
        }
    }
    if (groups.competitions.isNotEmpty()) {
        SectionTitle("Competitions")
        groups.competitions.forEach { comp ->
            KrikoraCard(modifier = Modifier.padding(vertical = 4.dp), onClick = { onOpenCompetition(comp.id) }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    IconBadge(painterResource(R.drawable.ic_trophy), size = 32.dp)
                    Spacer(Modifier.width(8.dp))
                    Text(text = comp.name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface)
                }
            }
        }
    }
    if (groups.venues.isNotEmpty()) {
        SectionTitle("Venues")
        groups.venues.forEach { venue ->
            KrikoraCard(modifier = Modifier.padding(vertical = 4.dp)) {
                Text(text = listOfNotNull(venue.name, venue.city).joinToString(", "), style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface)
            }
        }
    }
    if (groups.matches.isNotEmpty()) {
        SectionTitle("Matches")
        groups.matches.forEach { match ->
            KrikoraCard(modifier = Modifier.padding(vertical = 4.dp), onClick = { onOpenMatch(match.id) }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Pill(text = matchTypeLabel(match.matchType))
                    Spacer(Modifier.width(8.dp))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(text = match.title, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(text = listOfNotNull(formatDate(match.matchDate), match.outcomeText).joinToString(" · "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
        }
    }
}
