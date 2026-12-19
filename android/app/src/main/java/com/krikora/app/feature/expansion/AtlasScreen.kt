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
import com.krikora.app.core.network.AtlasCountryResponse
import com.krikora.app.core.network.AtlasResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.dec
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class AtlasViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _atlas = MutableStateFlow(LoadState<AtlasResponse>())
    val atlas = _atlas.asStateFlow()
    private val _country = MutableStateFlow(LoadState<AtlasCountryResponse>(loading = false))
    val country = _country.asStateFlow()
    private val _countryOpen = MutableStateFlow(false)
    val countryOpen = _countryOpen.asStateFlow()
    private var lastCountry = ""

    init { load() }

    fun load() { viewModelScope.launch { _atlas.runLoad { repository.atlas() } } }

    fun open(name: String) {
        if (name.isBlank()) return
        lastCountry = name
        _countryOpen.value = true
        viewModelScope.launch { _country.runLoad { repository.atlasCountry(name) } }
    }

    fun close() { _countryOpen.value = false }

    fun retry() { if (lastCountry.isNotBlank()) open(lastCountry) }
}

@Composable
fun AtlasScreen(viewModel: AtlasViewModel, onBack: () -> Unit, onOpenTeam: (Int) -> Unit, onOpenPlayer: (Int) -> Unit) {
    val atlas by viewModel.atlas.collectAsStateWithLifecycle()
    val countryOpen by viewModel.countryOpen.collectAsStateWithLifecycle()
    val country by viewModel.country.collectAsStateWithLifecycle()

    if (countryOpen) {
        AtlasCountryView(viewModel, country, onBack = { viewModel.close() }, onOpenTeam = onOpenTeam, onOpenPlayer = onOpenPlayer)
        return
    }

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Global Atlas", subtitle = "Countries, teams, venues and competitions on record", onBack = onBack) }
        item { OfflineBanner(fromCache = atlas.fromCache, cachedAt = atlas.cachedAt) }
        if (atlas.loading && atlas.data == null) item { LoadingView("Building the atlas…") }
        if (atlas.error != null && atlas.data == null) item { ErrorView(message = atlas.error ?: "", onRetry = { viewModel.load() }) }
        atlas.data?.let { data ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    InfoNote("${data.countriesWithMatches} countries have stored matches. Coordinates are country centres for reference only. They do not mark venues.")
                    data.note?.let { NoteLine(it) }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Countries")
                    val ordered = data.countries.sortedByDescending { it.matches }
                    KrikoraCard(padding = PaddingValues(8.dp)) {
                        ordered.forEach { c ->
                            TapRow(
                                title = c.country,
                                detail = "${c.region ?: "Region unknown"} · ${c.internationalTeams} international teams · ${c.players} players",
                                trailing = "${c.matches}",
                                onClick = { viewModel.open(c.country) },
                            )
                        }
                        NoteLine("The number on the right is the stored match count.")
                    }
                }
            }
        }
    }
}

@Composable
private fun AtlasCountryView(viewModel: AtlasViewModel, state: LoadState<AtlasCountryResponse>, onBack: () -> Unit, onOpenTeam: (Int) -> Unit, onOpenPlayer: (Int) -> Unit) {
    val data = state.data
    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = data?.country ?: "Country",
                subtitle = data?.coordinates?.region ?: "Atlas profile",
                onBack = onBack,
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading && data == null) item { LoadingView("Loading country profile…") }
        if (state.error != null && data == null) item { ErrorView(message = state.error ?: "", onRetry = { viewModel.retry() }) }
        if (data != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Overview")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        TagLine(data.recordType ?: "OFFICIAL")
                        FactRow("Matches stored", data.matches.toString())
                        FactRow("Teams", "${data.teamCount} (${data.clubOrOtherTeams} clubs or other)")
                        FactRow("Years on record", listOfNotNull(data.yearRange.first, data.yearRange.last).joinToString(" to "))
                        data.coordinates.lat?.let { lat ->
                            FactRow("Reference point", "${dec(lat, 2)}, ${dec(data.coordinates.lng, 2)}")
                        }
                        data.formats.forEach { (fmt, count) -> FactRow("Format $fmt", count.toString()) }
                    }
                }
            }
            if (data.teams.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Teams")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            data.teams.forEach { t ->
                                TapRow(
                                    title = t.name,
                                    detail = "${t.teamType ?: "team"} · ${t.matches} matches · ${t.wins} wins · ${dec(t.winPercent, 1)}%",
                                    trailing = "→",
                                    onClick = { if (t.teamId > 0) onOpenTeam(t.teamId) },
                                )
                            }
                        }
                    }
                }
            }
            if (data.venues.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Venues")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            data.venues.forEach { v ->
                                TapRow(title = v.name, detail = listOfNotNull(v.city, "${v.matches} matches").joinToString(" · "))
                            }
                        }
                    }
                }
            }
            if (data.competitions.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Competitions")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            data.competitions.forEach { c -> TapRow(title = c.name, detail = "${c.matches} matches") }
                        }
                    }
                }
            }
            if (data.playersSample.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Player sample")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            data.playersSample.forEach { p ->
                                TapRow(title = p.name ?: "Player", detail = "Player profile", trailing = "→", onClick = { p.id?.let { pid -> onOpenPlayer(pid) } })
                            }
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Coverage")
                    InfoNote(
                        listOfNotNull(
                            data.coverage?.recordType,
                            data.coverage?.matchesInScope?.let { "$it matches in scope" },
                            data.coverage?.note,
                        ).joinToString(" · "),
                    )
                    androidx.compose.foundation.layout.Spacer(Modifier.padding(top = 8.dp))
                    SecondaryActionButton(text = "Back to atlas", onClick = onBack)
                }
            }
        }
    }
}
