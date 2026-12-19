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
import com.krikora.app.core.network.DreamCompareResponse
import com.krikora.app.core.network.DreamPlayerRef
import com.krikora.app.core.network.DreamTeamCreateRequest
import com.krikora.app.core.network.DreamTeamDetailResponse
import com.krikora.app.core.network.DreamTeamListResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.dec
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

private val dreamRoles = listOf("batter", "wicketkeeper", "all-rounder", "bowler")
private val dreamBowling = listOf("pace", "spin", "unknown")
private val dreamFormats = listOf("T20", "ODI", "Test")
private const val DREAM_OWNER = "local"

class DreamXiViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _teams = MutableStateFlow(LoadState<DreamTeamListResponse>())
    val teams = _teams.asStateFlow()
    private val _detail = MutableStateFlow(LoadState<DreamTeamDetailResponse>(loading = false))
    val detail = _detail.asStateFlow()
    private val _detailOpen = MutableStateFlow(false)
    val detailOpen = _detailOpen.asStateFlow()
    private var openId = 0

    private val _name = MutableStateFlow("")
    val name = _name.asStateFlow()
    private val _format = MutableStateFlow("ODI")
    val format = _format.asStateFlow()
    private val _playerQuery = MutableStateFlow("")
    val playerQuery = _playerQuery.asStateFlow()
    private val _playerHits = MutableStateFlow<List<NameHit>>(emptyList())
    val playerHits = _playerHits.asStateFlow()
    private val _pickedPlayer = MutableStateFlow<NameHit?>(null)
    val pickedPlayer = _pickedPlayer.asStateFlow()
    private val _playerNames = MutableStateFlow<Map<Int, String>>(emptyMap())
    val playerNames = _playerNames.asStateFlow()
    private var playerJob: kotlinx.coroutines.Job? = null
    private val _role = MutableStateFlow("batter")
    val role = _role.asStateFlow()
    private val _bowling = MutableStateFlow("unknown")
    val bowling = _bowling.asStateFlow()
    private val _draft = MutableStateFlow<List<DreamPlayerRef>>(emptyList())
    val draft = _draft.asStateFlow()
    private val _message = MutableStateFlow<String?>(null)
    val message = _message.asStateFlow()
    private val _busy = MutableStateFlow(false)
    val busy = _busy.asStateFlow()

    private val _cmpA = MutableStateFlow("")
    val cmpA = _cmpA.asStateFlow()
    private val _cmpB = MutableStateFlow("")
    val cmpB = _cmpB.asStateFlow()
    private val _compare = MutableStateFlow<DreamCompareResponse?>(null)
    val compare = _compare.asStateFlow()
    private val _compareError = MutableStateFlow<String?>(null)
    val compareError = _compareError.asStateFlow()

    init { load() }

    fun load() { viewModelScope.launch { _teams.runLoad { repository.dreamTeams(DREAM_OWNER, false) } } }

    fun setName(v: String) { _name.value = v }
    fun setFormat(v: String) { _format.value = v }
    fun setPlayerQuery(v: String) {
        _playerQuery.value = v
        _pickedPlayer.value = null
        playerJob?.cancel()
        val text = v.trim()
        if (text.length < 2) { _playerHits.value = emptyList(); return }
        playerJob = viewModelScope.launch {
            runCatching { repository.searchNames(text, 6) }
                .onSuccess { r -> _playerHits.value = playerHits(r) }
                .onFailure { _playerHits.value = emptyList() }
        }
    }

    fun pickPlayer(hit: NameHit) {
        _pickedPlayer.value = hit
        _playerQuery.value = hit.label
        _playerHits.value = emptyList()
        _message.value = null
    }
    fun setRole(v: String) { _role.value = v }
    fun setBowling(v: String) { _bowling.value = v }
    fun setCmpA(v: String) { _cmpA.value = v.filter { it.isDigit() } }
    fun setCmpB(v: String) { _cmpB.value = v.filter { it.isDigit() } }

    fun addPlayer() {
        val hit = _pickedPlayer.value
        if (hit == null) {
            _message.value = "Search a player by name and pick one from the list."
            return
        }
        val id = hit.id
        if (_draft.value.size >= 11) {
            _message.value = "A Dream XI has 11 players. Remove one first."
            return
        }
        if (_draft.value.any { it.playerId == id }) {
            _message.value = "That player is already in the team."
            return
        }
        _message.value = null
        _draft.value = _draft.value + DreamPlayerRef(id, _role.value, _bowling.value, _draft.value.size)
        _playerNames.value = _playerNames.value + (id to hit.label)
        _pickedPlayer.value = null
        _playerQuery.value = ""
    }

    fun removePlayer(index: Int) {
        val next = _draft.value.toMutableList().also { it.removeAt(index) }.mapIndexed { i, p -> p.copy(slot = i) }
        _draft.value = next
    }

    fun save() {
        val teamName = _name.value.trim()
        if (teamName.isEmpty()) {
            _message.value = "Give the team a name."
            return
        }
        _busy.value = true
        _message.value = null
        viewModelScope.launch {
            try {
                val created = repository.createDreamTeam(
                    DreamTeamCreateRequest(name = teamName, ownerKey = DREAM_OWNER, format = _format.value, players = _draft.value),
                )
                _name.value = ""
                _draft.value = emptyList()
                load()
                _message.value = "Saved '${created.name}'. User content, kept apart from official data."
                open(created.id)
            } catch (e: Exception) {
                _message.value = e.userMessage()
            } finally {
                _busy.value = false
            }
        }
    }

    fun open(id: Int) {
        openId = id
        _detailOpen.value = true
        viewModelScope.launch { _detail.runLoad { repository.dreamTeam(id) } }
    }

    fun closeDetail() {
        _detailOpen.value = false
        load()
    }

    fun retryDetail() { if (openId > 0) open(openId) }

    fun delete() {
        _busy.value = true
        viewModelScope.launch {
            try {
                repository.deleteDreamTeam(openId, DREAM_OWNER)
                _detailOpen.value = false
                load()
            } catch (e: Exception) {
                _message.value = e.userMessage()
            } finally {
                _busy.value = false
            }
        }
    }

    fun runCompare() {
        val a = _cmpA.value.toIntOrNull()
        val b = _cmpB.value.toIntOrNull()
        if (a == null || a < 1 || b == null || b < 1) {
            _compareError.value = "Pick team A and team B from your saved teams."
            return
        }
        _compareError.value = null
        viewModelScope.launch {
            try {
                _compare.value = repository.compareDreamTeams(a, b)
            } catch (e: Exception) {
                _compareError.value = e.userMessage()
            }
        }
    }
}

@Composable
fun DreamXiScreen(viewModel: DreamXiViewModel, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit) {
    val detailOpen by viewModel.detailOpen.collectAsStateWithLifecycle()
    val detail by viewModel.detail.collectAsStateWithLifecycle()
    if (detailOpen) {
        DreamTeamDetail(viewModel, detail, onBack = { viewModel.closeDetail() }, onOpenPlayer = onOpenPlayer)
        return
    }

    val teams by viewModel.teams.collectAsStateWithLifecycle()
    val name by viewModel.name.collectAsStateWithLifecycle()
    val format by viewModel.format.collectAsStateWithLifecycle()
    val playerQuery by viewModel.playerQuery.collectAsStateWithLifecycle()
    val playerHits by viewModel.playerHits.collectAsStateWithLifecycle()
    val playerNames by viewModel.playerNames.collectAsStateWithLifecycle()
    val role by viewModel.role.collectAsStateWithLifecycle()
    val bowling by viewModel.bowling.collectAsStateWithLifecycle()
    val draft by viewModel.draft.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()
    val cmpA by viewModel.cmpA.collectAsStateWithLifecycle()
    val cmpB by viewModel.cmpB.collectAsStateWithLifecycle()
    val compare by viewModel.compare.collectAsStateWithLifecycle()
    val compareError by viewModel.compareError.collectAsStateWithLifecycle()
    val savedTeams = teams.data?.teams ?: emptyList()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Dream XI Builder", subtitle = "User content · not an official team", onBack = onBack) }
        item { OfflineBanner(fromCache = teams.fromCache, cachedAt = teams.cachedAt) }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                InfoNote("A Dream XI is your own selection. KRIKORA checks balance and shows stored career totals. It does not simulate this team against another team.")
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Your saved teams")
                if (teams.loading && teams.data == null) LoadingView("Loading teams…")
                if (teams.error != null && teams.data == null) ErrorView(message = teams.error ?: "", onRetry = { viewModel.load() })
                teams.data?.let { data ->
                    KrikoraCard(padding = PaddingValues(8.dp)) {
                        TagLine(data.recordType ?: "USER_CONTENT", "${data.total} teams")
                        if (data.teams.isEmpty()) {
                            Text(
                                text = "No Dream XI saved on this device yet. Build one below.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(top = 6.dp),
                            )
                        }
                        data.teams.forEach { t ->
                            TapRow(
                                title = t.name,
                                detail = "${t.format ?: "All formats"} · ${t.players.size} players${if (t.isPublic) " · public" else ""}",
                                trailing = "→",
                                onClick = { viewModel.open(t.id) },
                            )
                        }
                    }
                }
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Build a team")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    OutlinedTextField(value = name, onValueChange = { viewModel.setName(it) }, label = { Text("Team name") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    Spacer(Modifier.height(6.dp))
                    LazyRow {
                        items(dreamFormats.size) { i ->
                            SelectablePill(text = dreamFormats[i], selected = format == dreamFormats[i], onClick = { viewModel.setFormat(dreamFormats[i]) })
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    NameSearchField(
                        label = "Search player by name",
                        query = playerQuery,
                        onQueryChange = { viewModel.setPlayerQuery(it) },
                        hits = playerHits,
                        onPick = { viewModel.pickPlayer(it) },
                    )
                    Spacer(Modifier.height(4.dp))
                    SecondaryActionButton(text = "Add player", onClick = { viewModel.addPlayer() })
                    Spacer(Modifier.height(4.dp))
                    Text(text = "Role", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    LazyRow {
                        items(dreamRoles.size) { i ->
                            SelectablePill(text = dreamRoles[i], selected = role == dreamRoles[i], onClick = { viewModel.setRole(dreamRoles[i]) })
                        }
                    }
                    Spacer(Modifier.height(4.dp))
                    Text(text = "Bowling type", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    LazyRow {
                        items(dreamBowling.size) { i ->
                            SelectablePill(text = dreamBowling[i], selected = bowling == dreamBowling[i], onClick = { viewModel.setBowling(dreamBowling[i]) })
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    if (draft.isNotEmpty()) {
                        Text(text = "Selected players (${draft.size}/11) · tap to remove", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        draft.forEachIndexed { index, p ->
                            TapRow(title = playerNames[p.playerId] ?: "Player", detail = "${p.role} · ${p.bowlingType}", trailing = "Remove", onClick = { viewModel.removePlayer(index) })
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    SecondaryActionButton(text = if (busy) "Saving…" else "Save team", onClick = { if (!busy) viewModel.save() })
                    message?.let { NoteLine(it) }
                }
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Compare two teams")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text("Team A", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        if (savedTeams.isEmpty()) item { Text("Save a team first.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                        items(savedTeams.size) { i ->
                            val t = savedTeams[i]
                            SelectablePill(text = t.name, selected = cmpA == t.id.toString(), onClick = { viewModel.setCmpA(t.id.toString()) })
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    Text("Team B", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        items(savedTeams.size) { i ->
                            val t = savedTeams[i]
                            SelectablePill(text = t.name, selected = cmpB == t.id.toString(), onClick = { viewModel.setCmpB(t.id.toString()) })
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    SecondaryActionButton(text = "Compare", onClick = { viewModel.runCompare() })
                    if (compareError != null) {
                        Spacer(Modifier.height(4.dp))
                        Text(text = compareError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                    compare?.let { c ->
                        Spacer(Modifier.height(8.dp))
                        TagLine(c.recordType ?: "USER_CONTENT")
                        CompareSide(c.teamA.name, c.teamA.roles, c.teamA.bowlingTypes, c.teamA.careerRuns, c.teamA.careerWickets, c.teamA.gaps, c.teamA.strengths)
                        Spacer(Modifier.height(8.dp))
                        CompareSide(c.teamB.name, c.teamB.roles, c.teamB.bowlingTypes, c.teamB.careerRuns, c.teamB.careerWickets, c.teamB.gaps, c.teamB.strengths)
                        NoteLine(c.note)
                    }
                }
            }
        }
    }
}

@Composable
private fun CompareSide(
    name: String,
    roles: Map<String, Int>,
    bowling: Map<String, Int>,
    runs: Int,
    wickets: Int,
    gaps: List<String>,
    strengths: List<String>,
) {
    Text(text = name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.Bold)
    FactRow("Roles", roles.entries.filter { it.value > 0 }.joinToString(" · ") { "${it.key} ${it.value}" }.ifBlank { "—" })
    FactRow("Bowling types", bowling.entries.filter { it.value > 0 }.joinToString(" · ") { "${it.key} ${it.value}" }.ifBlank { "—" })
    FactRow("Career runs in scope", runs.toString())
    FactRow("Career wickets in scope", wickets.toString())
    if (strengths.isNotEmpty()) NoteLine("Strengths: ${strengths.joinToString("; ")}")
    if (gaps.isNotEmpty()) NoteLine("Gaps: ${gaps.joinToString("; ")}")
}

@Composable
private fun DreamTeamDetail(viewModel: DreamXiViewModel, state: LoadState<DreamTeamDetailResponse>, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit) {
    val data = state.data
    val busy by viewModel.busy.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()
    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = data?.team?.name ?: "Dream XI",
                subtitle = data?.let { "${it.team.format ?: "All formats"} · user content" } ?: "Loading…",
                onBack = onBack,
            )
        }
        item { OfflineBanner(fromCache = state.fromCache, cachedAt = state.cachedAt) }
        if (state.loading && data == null) item { LoadingView("Evaluating the team…") }
        if (state.error != null && data == null) item { ErrorView(message = state.error ?: "", onRetry = { viewModel.retryDetail() }) }
        if (data != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Balance check")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        TagLine(data.recordType ?: "USER_CONTENT")
                        FactRow("Players", data.evaluation.playerCount.toString())
                        FactRow("Roles", data.evaluation.roleBreakdown.entries.filter { it.value > 0 }.joinToString(" · ") { "${it.key} ${it.value}" }.ifBlank { "—" })
                        FactRow("Bowling types", data.evaluation.bowlingTypes.entries.filter { it.value > 0 }.joinToString(" · ") { "${it.key} ${it.value}" }.ifBlank { "—" })
                        if (data.evaluation.strengths.isNotEmpty()) NoteLine("Strengths: ${data.evaluation.strengths.joinToString("; ")}")
                        if (data.evaluation.gaps.isNotEmpty()) {
                            data.evaluation.gaps.forEach { gap -> NoteLine("Gap: $gap") }
                        }
                        NoteLine(data.evaluation.rulesNote)
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Career totals in scope")
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        FactRow("Career runs", data.statisticalSummary.careerRunsInScope.toString())
                        FactRow("Career wickets", data.statisticalSummary.careerWicketsInScope.toString())
                        NoteLine(data.statisticalSummary.note)
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Roster")
                    KrikoraCard(padding = PaddingValues(8.dp)) {
                        if (data.roster.isEmpty()) {
                            Text(text = "No players added yet.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        data.roster.forEach { p ->
                            val tag = when {
                                p.captain -> "Captain · "
                                p.viceCaptain -> "Vice-captain · "
                                else -> ""
                            }
                            TapRow(
                                title = "${p.playerName}${if (p.captain) " (C)" else if (p.viceCaptain) " (VC)" else ""}",
                                detail = "${tag}${p.role} · ${p.bowlingType} · bat ${p.batting.runs} runs (avg ${dec(p.batting.average, 1)}) · bowl ${p.bowling.wickets} wkts",
                                trailing = "→",
                                onClick = { if (p.playerId > 0) onOpenPlayer(p.playerId) },
                            )
                        }
                    }
                }
            }
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    Spacer(Modifier.height(8.dp))
                    SecondaryActionButton(text = if (busy) "Deleting…" else "Delete team", onClick = { if (!busy) viewModel.delete() })
                    message?.let { NoteLine(it) }
                }
            }
        }
    }
}
