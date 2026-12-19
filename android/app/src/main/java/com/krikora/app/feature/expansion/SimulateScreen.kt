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
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.ChaseSimRequest
import com.krikora.app.core.network.ChaseSimResponse
import com.krikora.app.core.network.EraRequest
import com.krikora.app.core.network.EraResponse
import com.krikora.app.core.network.MatchSimResponse
import com.krikora.app.core.network.ScenarioSimRequest
import com.krikora.app.core.network.SimulationModelResponse
import com.krikora.app.core.network.TournamentFixture
import com.krikora.app.core.network.TournamentPlayed
import com.krikora.app.core.network.TournamentRequest
import com.krikora.app.core.network.TournamentResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.dec
import com.krikora.app.ui.pct
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class SimForm(
    val format: String = "T20",
    val target: String = "",
    val score: String = "",
    val overs: String = "",
    val wickets: String = "",
    val oversLimit: String = "20",
    val teams: String = "",
    val fixtures: String = "",
    val played: String = "",
    val qualify: String = "2",
    val idsA: String = "",
    val idsB: String = "",
    val labelA: String = "Selection A",
    val labelB: String = "Selection B",
)

private val simTabs = listOf("Chase", "Innings", "Tournament", "Era")
private val simFormats = listOf("T20", "ODI", "Test")

class SimulateViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _tab = MutableStateFlow(0)
    val tab = _tab.asStateFlow()
    private val _form = MutableStateFlow(SimForm())
    val form = _form.asStateFlow()
    private val _model = MutableStateFlow(LoadState<SimulationModelResponse>())
    val model = _model.asStateFlow()
    private val _busy = MutableStateFlow(false)
    val busy = _busy.asStateFlow()
    private val _error = MutableStateFlow<String?>(null)
    val error = _error.asStateFlow()
    private val _chase = MutableStateFlow<ChaseSimResponse?>(null)
    val chase = _chase.asStateFlow()
    private val _match = MutableStateFlow<MatchSimResponse?>(null)
    val match = _match.asStateFlow()
    private val _tournament = MutableStateFlow<TournamentResponse?>(null)
    val tournament = _tournament.asStateFlow()
    private val _era = MutableStateFlow<EraResponse?>(null)
    val era = _era.asStateFlow()

    init { loadModel("T20") }

    fun setTab(index: Int) { _tab.value = index }
    fun update(change: (SimForm) -> SimForm) { _form.value = change(_form.value) }

    fun setFormat(value: String) {
        _form.value = _form.value.copy(format = value, oversLimit = if (value == "T20") "20" else if (value == "ODI") "50" else "90")
        loadModel(value)
    }

    private fun loadModel(format: String) {
        viewModelScope.launch { _model.runLoad { repository.simulationModel(format) } }
    }

    private fun fail(message: String) { _error.value = message }

    private fun digitsOnly(v: String) = v.filter { it.isDigit() }

    fun setTarget(v: String) = update { it.copy(target = digitsOnly(v)) }
    fun setScore(v: String) = update { it.copy(score = digitsOnly(v)) }
    fun setWickets(v: String) = update { it.copy(wickets = digitsOnly(v)) }
    fun setOvers(v: String) = update { it.copy(overs = v.filter { ch -> ch.isDigit() || ch == '.' }) }
    fun setOversLimit(v: String) = update { it.copy(oversLimit = digitsOnly(v)) }
    fun setTeams(v: String) = update { it.copy(teams = v) }
    fun setFixtures(v: String) = update { it.copy(fixtures = v) }
    fun setPlayed(v: String) = update { it.copy(played = v) }
    fun setQualify(v: String) = update { it.copy(qualify = digitsOnly(v)) }
    private val _eraQueryA = MutableStateFlow("")
    val eraQueryA = _eraQueryA.asStateFlow()
    private val _eraHitsA = MutableStateFlow<List<NameHit>>(emptyList())
    val eraHitsA = _eraHitsA.asStateFlow()
    private val _eraPickedA = MutableStateFlow<List<NameHit>>(emptyList())
    val eraPickedA = _eraPickedA.asStateFlow()
    private val _eraQueryB = MutableStateFlow("")
    val eraQueryB = _eraQueryB.asStateFlow()
    private val _eraHitsB = MutableStateFlow<List<NameHit>>(emptyList())
    val eraHitsB = _eraHitsB.asStateFlow()
    private val _eraPickedB = MutableStateFlow<List<NameHit>>(emptyList())
    val eraPickedB = _eraPickedB.asStateFlow()
    private var eraJobA: kotlinx.coroutines.Job? = null
    private var eraJobB: kotlinx.coroutines.Job? = null

    fun setEraQueryA(v: String) {
        _eraQueryA.value = v
        eraJobA?.cancel()
        val text = v.trim()
        if (text.length < 2) { _eraHitsA.value = emptyList(); return }
        eraJobA = viewModelScope.launch {
            runCatching { repository.searchNames(text, 6) }
                .onSuccess { r -> _eraHitsA.value = playerHits(r).filter { p -> _eraPickedA.value.none { it.id == p.id } } }
                .onFailure { _eraHitsA.value = emptyList() }
        }
    }

    fun pickEraA(hit: NameHit) {
        if (_eraPickedA.value.size >= 20 || _eraPickedA.value.any { it.id == hit.id }) return
        _eraPickedA.value = _eraPickedA.value + hit
        _eraQueryA.value = ""
        _eraHitsA.value = emptyList()
    }

    fun removeEraA(id: Int) { _eraPickedA.value = _eraPickedA.value.filter { it.id != id } }

    fun setEraQueryB(v: String) {
        _eraQueryB.value = v
        eraJobB?.cancel()
        val text = v.trim()
        if (text.length < 2) { _eraHitsB.value = emptyList(); return }
        eraJobB = viewModelScope.launch {
            runCatching { repository.searchNames(text, 6) }
                .onSuccess { r -> _eraHitsB.value = playerHits(r).filter { p -> _eraPickedB.value.none { it.id == p.id } } }
                .onFailure { _eraHitsB.value = emptyList() }
        }
    }

    fun pickEraB(hit: NameHit) {
        if (_eraPickedB.value.size >= 20 || _eraPickedB.value.any { it.id == hit.id }) return
        _eraPickedB.value = _eraPickedB.value + hit
        _eraQueryB.value = ""
        _eraHitsB.value = emptyList()
    }

    fun removeEraB(id: Int) { _eraPickedB.value = _eraPickedB.value.filter { it.id != id } }
    fun setLabelA(v: String) = update { it.copy(labelA = v) }
    fun setLabelB(v: String) = update { it.copy(labelB = v) }

    fun runChase() {
        val f = _form.value
        val target = f.target.toIntOrNull()
        val score = f.score.toIntOrNull()
        val overs = f.overs.toDoubleOrNull()
        val wickets = f.wickets.toIntOrNull()
        val limit = f.oversLimit.toIntOrNull() ?: 20
        if (target == null || target < 1 || target > 600) return fail("Target must be a whole number from 1 to 600.")
        if (score == null || score < 0) return fail("Score must be a whole number.")
        if (overs == null || overs < 0) return fail("Overs must be a number such as 11 or 11.4.")
        if (wickets == null || wickets < 0 || wickets > 10) return fail("Wickets must be a whole number from 0 to 10.")
        if (limit < 1 || limit > 50) return fail("Overs limit must be from 1 to 50.")
        _error.value = null
        _busy.value = true
        _chase.value = null
        viewModelScope.launch {
            try {
                _chase.value = repository.simulateChase(ChaseSimRequest(target, score, wickets, overs, limit, f.format, 3000))
            } catch (e: Exception) {
                _error.value = e.userMessage()
            } finally {
                _busy.value = false
            }
        }
    }

    fun runMatch() {
        val f = _form.value
        val score = f.score.toIntOrNull()
        val overs = f.overs.toDoubleOrNull()
        val wickets = f.wickets.toIntOrNull()
        val limit = f.oversLimit.toIntOrNull() ?: 20
        if (score == null || score < 0) return fail("Score must be a whole number.")
        if (overs == null || overs < 0) return fail("Overs must be a number such as 11 or 11.4.")
        if (wickets == null || wickets < 0 || wickets > 10) return fail("Wickets must be a whole number from 0 to 10.")
        if (limit < 1 || limit > 50) return fail("Overs limit must be from 1 to 50.")
        _error.value = null
        _busy.value = true
        _match.value = null
        viewModelScope.launch {
            try {
                _match.value = repository.simulateMatch(ScenarioSimRequest(score, wickets, overs, limit, f.format, 2000))
            } catch (e: Exception) {
                _error.value = e.userMessage()
            } finally {
                _busy.value = false
            }
        }
    }

    fun runTournament() {
        val f = _form.value
        val teams = f.teams.split(",", "\n").map { it.trim() }.filter { it.isNotEmpty() }.distinct()
        if (teams.size < 2) return fail("Enter at least 2 team names, separated by commas.")
        if (teams.size > 12) return fail("Enter 12 teams or fewer.")
        val known = teams.map { it.lowercase() }.toSet()
        val remaining = mutableListOf<TournamentFixture>()
        f.fixtures.lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { index, line ->
            val parts = line.split(" vs ", ",", " v ").map { it.trim() }.filter { it.isNotEmpty() }
            if (parts.size < 2) return fail("Fixture line ${index + 1} needs two teams. Example: India vs Australia")
            val home = teams.firstOrNull { it.lowercase() == parts[0].lowercase() }
            val away = teams.firstOrNull { it.lowercase() == parts[1].lowercase() }
            if (home == null || away == null) return fail("Fixture line ${index + 1} uses a team that is not in the team list.")
            remaining.add(TournamentFixture(home, away))
        }
        val played = mutableListOf<TournamentPlayed>()
        f.played.lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { index, line ->
            val parts = line.split(",").map { it.trim() }
            if (parts.size < 2) return fail("Played line ${index + 1} needs: team, points. Example: India,4")
            val team = teams.firstOrNull { it.lowercase() == parts[0].lowercase() }
            if (team == null) return fail("Played line ${index + 1} uses a team that is not in the team list.")
            val points = parts[1].toIntOrNull() ?: return fail("Played line ${index + 1}: points must be a whole number.")
            val nrr = parts.getOrNull(2)?.toDoubleOrNull() ?: 0.0
            played.add(TournamentPlayed(team, points, nrr))
        }
        val qualify = f.qualify.toIntOrNull() ?: 2
        if (known.isEmpty()) return fail("Enter team names.")
        _error.value = null
        _busy.value = true
        _tournament.value = null
        viewModelScope.launch {
            try {
                _tournament.value = repository.simulateTournament(
                    TournamentRequest(teams, played, remaining, qualify = qualify.coerceIn(1, teams.size), trials = 1500),
                )
            } catch (e: Exception) {
                _error.value = e.userMessage()
            } finally {
                _busy.value = false
            }
        }
    }

    fun runEra() {
        val f = _form.value
        val a = _eraPickedA.value.map { it.id }.distinct()
        val b = _eraPickedB.value.map { it.id }.distinct()
        if (a.isEmpty() || b.isEmpty()) return fail("Search players by name and pick at least one player for each selection.")
        if (a.size > 20 || b.size > 20) return fail("Use 20 players or fewer per selection.")
        _error.value = null
        _busy.value = true
        _era.value = null
        viewModelScope.launch {
            try {
                _era.value = repository.simulateEra(EraRequest(a, b, f.labelA.ifBlank { "Selection A" }, f.labelB.ifBlank { "Selection B" }))
            } catch (e: Exception) {
                _error.value = e.userMessage()
            } finally {
                _busy.value = false
            }
        }
    }
}

@Composable
fun SimulateScreen(viewModel: SimulateViewModel, onBack: () -> Unit) {
    val tab by viewModel.tab.collectAsStateWithLifecycle()
    val form by viewModel.form.collectAsStateWithLifecycle()
    val eraQueryA by viewModel.eraQueryA.collectAsStateWithLifecycle()
    val eraHitsA by viewModel.eraHitsA.collectAsStateWithLifecycle()
    val eraPickedA by viewModel.eraPickedA.collectAsStateWithLifecycle()
    val eraQueryB by viewModel.eraQueryB.collectAsStateWithLifecycle()
    val eraHitsB by viewModel.eraHitsB.collectAsStateWithLifecycle()
    val eraPickedB by viewModel.eraPickedB.collectAsStateWithLifecycle()
    val model by viewModel.model.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()
    val error by viewModel.error.collectAsStateWithLifecycle()
    val chase by viewModel.chase.collectAsStateWithLifecycle()
    val match by viewModel.match.collectAsStateWithLifecycle()
    val tournament by viewModel.tournament.collectAsStateWithLifecycle()
    val era by viewModel.era.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(title = "What-If Simulator", subtitle = "Hypothetical results from stored ball-by-ball data", onBack = onBack)
        }
        item { OfflineBanner(fromCache = model.fromCache, cachedAt = model.cachedAt) }
        item {
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
                items(simTabs.size) { index ->
                    SelectablePill(text = simTabs[index], selected = tab == index, onClick = { viewModel.setTab(index) })
                }
            }
        }
        if (tab != 3) {
            item {
                LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp)) {
                    items(simFormats.size) { index ->
                        val f = simFormats[index]
                        SelectablePill(text = f, selected = form.format == f, onClick = { viewModel.setFormat(f) })
                    }
                }
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                InfoNote("All results on this screen are HYPOTHETICAL. They come from a Monte Carlo model with the stored empirical ball distribution and a fixed seed. They are not predictions of real matches.")
            }
        }

        if (tab == 0) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Chase probability")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(value = form.target, onValueChange = { viewModel.setTarget(it) }, label = { Text("Target") }, singleLine = true, modifier = Modifier.weight(1f))
                            OutlinedTextField(value = form.score, onValueChange = { viewModel.setScore(it) }, label = { Text("Score") }, singleLine = true, modifier = Modifier.weight(1f))
                        }
                        Spacer(Modifier.height(6.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(value = form.overs, onValueChange = { viewModel.setOvers(it) }, label = { Text("Overs (e.g. 11.4)") }, singleLine = true, modifier = Modifier.weight(1.3f))
                            OutlinedTextField(value = form.wickets, onValueChange = { viewModel.setWickets(it) }, label = { Text("Wickets") }, singleLine = true, modifier = Modifier.weight(1f))
                        }
                        Spacer(Modifier.height(6.dp))
                        OutlinedTextField(value = form.oversLimit, onValueChange = { viewModel.setOversLimit(it) }, label = { Text("Overs limit") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        Spacer(Modifier.height(8.dp))
                        SecondaryActionButton(text = if (busy) "Simulating…" else "Run simulation", onClick = { if (!busy) viewModel.runChase() })
                    }
                }
            }
            chase?.let { c ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Result")
                        KrikoraCard(padding = PaddingValues(14.dp)) {
                            TagLine("HYPOTHETICAL", c.recordType ?: "", c.format)
                            Spacer(Modifier.height(8.dp))
                            Text(
                                text = pct(c.simulation.winProbability?.let { it * 100.0 }),
                                style = MaterialTheme.typography.headlineMedium,
                                color = MaterialTheme.colorScheme.primary,
                            )
                            Text(
                                text = "Chasing team win probability · 95% CI ${pct(c.simulation.ci95Low?.let { it * 100.0 })} to ${pct(c.simulation.ci95High?.let { it * 100.0 })} · ${c.simulation.wins} of ${c.simulation.trials} trials",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            Spacer(Modifier.height(8.dp))
                            FactRow("Runs needed", "${c.state.runsNeeded} from ${c.state.ballsLeft} balls")
                            FactRow("Wickets in hand", c.state.wicketsLeft.toString())
                            FactRow("Required run rate", dec(c.state.requiredRunRate))
                            FactRow("Current run rate", dec(c.state.currentRunRate))
                            FactRow("Difficulty", c.state.difficulty ?: "—")
                            Spacer(Modifier.height(6.dp))
                            FactRow("4s if all runs are fours", c.scoringRequirements.foursIfAllRunsFromFours.toString())
                            FactRow("6s if all runs are sixes", c.scoringRequirements.sixesIfAllRunsFromSixes.toString())
                            FactRow("Runs per over required", dec(c.scoringRequirements.runsPerOverRequired))
                            NoteLine("Historical baseline: ${pct(c.historicalBaseline.overallSuccessRate?.let { it })} overall success rate from ${c.historicalBaseline.chasesInScope} chases. ${c.historicalBaseline.definition ?: ""}")
                            NoteLine(c.historicalBaseline.bucket?.let { "Bucket: $it required runs per over." })
                            NoteLine("Model: ${c.model.name} ${c.model.version}. Seed ${c.simulation.randomSeed ?: "—"}.")
                            c.model.limitations.forEach { NoteLine("• $it") }
                        }
                    }
                }
            }
        }

        if (tab == 1) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Innings projection")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(value = form.score, onValueChange = { viewModel.setScore(it) }, label = { Text("Score") }, singleLine = true, modifier = Modifier.weight(1f))
                            OutlinedTextField(value = form.wickets, onValueChange = { viewModel.setWickets(it) }, label = { Text("Wickets") }, singleLine = true, modifier = Modifier.weight(1f))
                        }
                        Spacer(Modifier.height(6.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(value = form.overs, onValueChange = { viewModel.setOvers(it) }, label = { Text("Overs") }, singleLine = true, modifier = Modifier.weight(1.2f))
                            OutlinedTextField(value = form.oversLimit, onValueChange = { viewModel.setOversLimit(it) }, label = { Text("Overs limit") }, singleLine = true, modifier = Modifier.weight(1f))
                        }
                        Spacer(Modifier.height(8.dp))
                        SecondaryActionButton(text = if (busy) "Simulating…" else "Project total", onClick = { if (!busy) viewModel.runMatch() })
                    }
                }
            }
            match?.let { m ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Projection")
                        KrikoraCard(padding = PaddingValues(14.dp)) {
                            TagLine("HYPOTHETICAL", m.recordType ?: "", m.format)
                            Spacer(Modifier.height(8.dp))
                            FactRow("Median total", "${m.projection.median} runs")
                            FactRow("80% range (P10 to P90)", "${m.projection.p10} to ${m.projection.p90}")
                            FactRow("50% range (P25 to P75)", "${m.projection.p25} to ${m.projection.p75}")
                            FactRow("Current run rate", dec(m.projection.currentRunRate))
                            FactRow("Expected rate for the rest", dec(m.projection.expectedRunRateRemaining))
                            FactRow("Trials", m.projection.trials.toString())
                            m.scenarioTree.forEach { branch ->
                                Spacer(Modifier.height(4.dp))
                                TapRow(title = "${branch.scenario}: ${branch.projectedTotal}", detail = branch.note)
                            }
                            NoteLine("Model: ${m.model.name} ${m.model.version}")
                            m.model.assumptions.forEach { NoteLine("• $it") }
                            m.model.limitations.forEach { NoteLine("• $it") }
                        }
                    }
                }
            }
        }

        if (tab == 2) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Tournament qualification odds")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        OutlinedTextField(value = form.teams, onValueChange = { viewModel.setTeams(it) }, label = { Text("Teams (comma separated)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        Spacer(Modifier.height(6.dp))
                        OutlinedTextField(value = form.fixtures, onValueChange = { viewModel.setFixtures(it) }, label = { Text("Remaining fixtures (one per line: India vs Australia)") }, modifier = Modifier.fillMaxWidth(), minLines = 2)
                        Spacer(Modifier.height(6.dp))
                        OutlinedTextField(value = form.played, onValueChange = { viewModel.setPlayed(it) }, label = { Text("Points so far (one per line: India,4,0.35)") }, modifier = Modifier.fillMaxWidth(), minLines = 2)
                        Spacer(Modifier.height(6.dp))
                        OutlinedTextField(value = form.qualify, onValueChange = { viewModel.setQualify(it) }, label = { Text("Teams that qualify") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        Spacer(Modifier.height(8.dp))
                        SecondaryActionButton(text = if (busy) "Simulating…" else "Run simulation", onClick = { if (!busy) viewModel.runTournament() })
                    }
                }
            }
            tournament?.let { t ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Qualification probability")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            TagLine("HYPOTHETICAL", t.recordType ?: "")
                            Spacer(Modifier.height(6.dp))
                            Text(
                                text = "${t.trials} trials · top ${t.rules.qualify} qualify · ${t.rules.pointsWin} points per win, ${t.rules.pointsTie} per tie",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            Spacer(Modifier.height(6.dp))
                            t.qualificationProbability.forEach { row ->
                                BarRow(label = row.team, value = row.percent, max = 100.0, caption = "${dec(row.percent, 1)}%")
                            }
                            t.assumptions.forEach { NoteLine("• $it") }
                            NoteLine("${t.model.name} ${t.model.version}")
                        }
                    }
                }
            }
        }

        if (tab == 3) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Era comparison")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        OutlinedTextField(value = form.labelA, onValueChange = { viewModel.setLabelA(it) }, label = { Text("Label A") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        Spacer(Modifier.height(6.dp))
                        NameSearchField(
                            label = "Search selection A players by name",
                            query = eraQueryA,
                            onQueryChange = { viewModel.setEraQueryA(it) },
                            hits = eraHitsA,
                            onPick = { viewModel.pickEraA(it) },
                        )
                        NoteLine("Selection A · ${eraPickedA.size}/20 picked · tap a name to remove")
                        eraPickedA.forEach { p -> TapRow(title = p.label, detail = p.detail, trailing = "Remove", onClick = { viewModel.removeEraA(p.id) }) }
                        Spacer(Modifier.height(6.dp))
                        OutlinedTextField(value = form.labelB, onValueChange = { viewModel.setLabelB(it) }, label = { Text("Label B") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        Spacer(Modifier.height(6.dp))
                        NameSearchField(
                            label = "Search selection B players by name",
                            query = eraQueryB,
                            onQueryChange = { viewModel.setEraQueryB(it) },
                            hits = eraHitsB,
                            onPick = { viewModel.pickEraB(it) },
                        )
                        NoteLine("Selection B · ${eraPickedB.size}/20 picked · tap a name to remove")
                        eraPickedB.forEach { p -> TapRow(title = p.label, detail = p.detail, trailing = "Remove", onClick = { viewModel.removeEraB(p.id) }) }
                        Spacer(Modifier.height(8.dp))
                        SecondaryActionButton(text = if (busy) "Comparing…" else "Compare selections", onClick = { if (!busy) viewModel.runEra() })
                    }
                }
            }
            era?.let { e ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Descriptive comparison")
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            TagLine("DESCRIPTIVE", e.recordType ?: "")
                            Spacer(Modifier.height(6.dp))
                            EraSideCard(e.labelA, e.a)
                            Spacer(Modifier.height(10.dp))
                            EraSideCard(e.labelB, e.b)
                            NoteLine(e.note)
                        }
                    }
                }
            }
        }

        if (error != null) {
            item { ErrorView(message = error ?: "") }
        }

        model.data?.let { m ->
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Model input · ${m.format}")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        val bm = m.ballModel
                        FactRow("Legal balls in model", bm.legalBalls.toString())
                        FactRow("Mean runs per ball", dec(bm.meanRunsPerLegalBall, 3))
                        FactRow("Wicket chance per ball", dec(bm.wicketProbabilityPerLegalBall, 4))
                        FactRow("Model version", bm.modelVersion ?: "—")
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = "Chase baseline: ${m.chaseBaseline.chases} chases · ${pct(m.chaseBaseline.overallSuccessRate)} won by the chasing team",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        m.chaseBaseline.buckets.forEach { b ->
                            TapRow(
                                title = "Required rate ${b.bucket}",
                                detail = "${b.wins} wins from ${b.chases} chases",
                                trailing = pct(b.successRate),
                            )
                        }
                        NoteLine(m.chaseBaseline.definition)
                    }
                }
            }
        }
    }
}

@Composable
private fun EraSideCard(label: String, side: com.krikora.app.core.network.EraSide) {
    Column {
        Text(text = label, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.Bold)
        FactRow("Batting", "${side.batting.innings} inn · ${side.batting.runs} runs · avg ${dec(side.batting.average)} · SR ${dec(side.batting.strikeRate, 1)}")
        FactRow("Bowling", "${side.bowling.innings} inn · ${side.bowling.wickets} wkts · econ ${dec(side.bowling.economy)} · avg ${dec(side.bowling.average)}")
        side.players.forEach { p ->
            TapRow(
                title = p.name ?: "Player ${p.playerId}",
                detail = "Bat: ${p.batting.runs} runs (${p.batting.innings} inn) · Bowl: ${p.bowling.wickets} wkts (${p.bowling.innings} inn)",
            )
        }
    }
}
