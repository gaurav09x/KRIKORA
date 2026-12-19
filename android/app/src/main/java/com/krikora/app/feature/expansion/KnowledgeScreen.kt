package com.krikora.app.feature.expansion

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.KnowledgeAnswerResponse
import com.krikora.app.core.network.KnowledgeChallengesResponse
import com.krikora.app.core.network.KnowledgeEntriesResponse
import com.krikora.app.core.network.KnowledgeFieldResponse
import com.krikora.app.core.network.KnowledgeRulesResponse
import com.krikora.app.data.ExpansionRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.LoadingView
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

private val knowledgeTabs = listOf("Rules", "Field map", "Bowling", "Batting", "Quiz")

class KnowledgeViewModel(private val repository: ExpansionRepository) : androidx.lifecycle.ViewModel() {
    private val _tab = MutableStateFlow(0)
    val tab = _tab.asStateFlow()
    private val _rules = MutableStateFlow(LoadState<KnowledgeRulesResponse>())
    val rules = _rules.asStateFlow()
    private val _field = MutableStateFlow(LoadState<KnowledgeFieldResponse>(loading = false))
    val field = _field.asStateFlow()
    private val _bowling = MutableStateFlow(LoadState<KnowledgeEntriesResponse>(loading = false))
    val bowling = _bowling.asStateFlow()
    private val _batting = MutableStateFlow(LoadState<KnowledgeEntriesResponse>(loading = false))
    val batting = _batting.asStateFlow()
    private val _challenges = MutableStateFlow(LoadState<KnowledgeChallengesResponse>(loading = false))
    val challenges = _challenges.asStateFlow()
    private val _answers = MutableStateFlow<Map<String, KnowledgeAnswerResponse>>(emptyMap())
    val answers = _answers.asStateFlow()
    private val _answerError = MutableStateFlow<String?>(null)
    val answerError = _answerError.asStateFlow()

    init {
        viewModelScope.launch { _rules.runLoad { repository.knowledgeRules() } }
        loadField(); loadBowling(); loadBatting(); loadChallenges()
    }

    fun setTab(index: Int) { _tab.value = index }
    fun loadField() { viewModelScope.launch { _field.runLoad { repository.knowledgeField() } } }
    fun loadBowling() { viewModelScope.launch { _bowling.runLoad { repository.knowledgeBowling() } } }
    fun loadBatting() { viewModelScope.launch { _batting.runLoad { repository.knowledgeBatting() } } }
    fun loadChallenges() { viewModelScope.launch { _challenges.runLoad { repository.knowledgeChallenges(null) } } }

    fun answer(challengeId: String, option: String) {
        if (_answers.value.containsKey(challengeId) || _pending.contains(challengeId)) return
        _pending.add(challengeId)
        _answerError.value = null
        viewModelScope.launch {
            try {
                val res = repository.knowledgeAnswer(challengeId, option)
                _answers.value = _answers.value + (challengeId to res)
            } catch (e: Exception) {
                _answerError.value = e.userMessage()
            } finally {
                _pending.remove(challengeId)
            }
        }
    }

    private val _pending = mutableSetOf<String>()
}

@Composable
fun KnowledgeScreen(viewModel: KnowledgeViewModel, onBack: () -> Unit) {
    val tab by viewModel.tab.collectAsStateWithLifecycle()
    val rules by viewModel.rules.collectAsStateWithLifecycle()
    val field by viewModel.field.collectAsStateWithLifecycle()
    val bowling by viewModel.bowling.collectAsStateWithLifecycle()
    val batting by viewModel.batting.collectAsStateWithLifecycle()
    val challenges by viewModel.challenges.collectAsStateWithLifecycle()
    val answers by viewModel.answers.collectAsStateWithLifecycle()
    val answerError by viewModel.answerError.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item { ScreenHeader(title = "Cricket Knowledge", subtitle = "Rules, field places, skills and quiz", onBack = onBack) }
        item {
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
                items(knowledgeTabs.size) { index ->
                    SelectablePill(text = knowledgeTabs[index], selected = tab == index, onClick = { viewModel.setTab(index) })
                }
            }
        }

        if (tab == 0) {
            if (rules.loading && rules.data == null) item { LoadingView("Loading rules…") }
            if (rules.error != null && rules.data == null) item { ErrorView(message = rules.error ?: "") }
            rules.data?.let { r ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        r.sections.forEach { s ->
                            SectionTitle(s.title)
                            KrikoraCard(padding = PaddingValues(12.dp)) {
                                Text(text = s.summary, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface)
                                s.keyPoints.forEach { point -> NoteLine("• $point") }
                                NoteLine(s.reference?.let { "Reference: $it" })
                            }
                        }
                        if (r.references.isNotEmpty()) {
                            SectionTitle("References")
                            KrikoraCard(padding = PaddingValues(12.dp)) {
                                r.references.forEach { ref -> TapRow(title = ref.title, detail = ref.url) }
                                NoteLine(r.note)
                            }
                        }
                    }
                }
            }
        }

        if (tab == 1) {
            if (field.loading && field.data == null) item { LoadingView("Loading field map…") }
            if (field.error != null && field.data == null) item { ErrorView(message = field.error ?: "", onRetry = { viewModel.loadField() }) }
            field.data?.let { f ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Field placement")
                        val dotColor = MaterialTheme.colorScheme.primary
                        val lineColor = MaterialTheme.colorScheme.outline
                        val pitchColor = MaterialTheme.colorScheme.secondary
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            Canvas(modifier = Modifier.fillMaxWidth().height(260.dp)) {
                                val w = size.width
                                val h = size.height
                                val cx = w / 2f
                                val cy = h / 2f
                                val radius = (minOf(w, h) * 0.46f)
                                drawOval(
                                    color = lineColor,
                                    topLeft = Offset(cx - radius, cy - radius),
                                    size = Size(radius * 2f, radius * 2f),
                                    style = Stroke(width = 4f),
                                )
                                drawRect(
                                    color = pitchColor.copy(alpha = 0.35f),
                                    topLeft = Offset(cx - w * 0.035f, cy - h * 0.12f),
                                    size = Size(w * 0.07f, h * 0.24f),
                                )
                                f.positions.forEach { pos ->
                                    val px = cx - radius + (pos.x.coerceIn(0, 100) / 100f) * radius * 2f
                                    val py = cy - radius + (pos.y.coerceIn(0, 100) / 100f) * radius * 2f
                                    drawCircle(color = dotColor, radius = 10f, center = Offset(px, py))
                                }
                            }
                            NoteLine(f.coordinateNote ?: "Dots mark stored field positions. They show where a fielder stands, not exact distances.")
                        }
                        SectionTitle("Positions")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            f.positions.forEach { pos ->
                                TapRow(
                                    title = "${pos.name} (${pos.abbr})",
                                    detail = listOfNotNull(pos.side, pos.zone, pos.description).joinToString(" · "),
                                )
                            }
                        }
                        if (f.zones.isNotEmpty()) {
                            SectionTitle("Zones")
                            KrikoraCard(padding = PaddingValues(10.dp)) {
                                f.zones.forEach { z -> TapRow(title = z.label.ifBlank { z.zone.replace('_', ' ') }, detail = z.description ?: "") }
                            }
                        }
                    }
                }
            }
        }

        if (tab == 2 || tab == 3) {
            val state = if (tab == 2) bowling else batting
            if (state.loading && state.data == null) item { LoadingView("Loading lessons…") }
            if (state.error != null && state.data == null) {
                item { ErrorView(message = state.error ?: "", onRetry = { if (tab == 2) viewModel.loadBowling() else viewModel.loadBatting() }) }
            }
            state.data?.let { data ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        data.entries.forEach { e ->
                            SectionTitle(e.title.ifBlank { e.slug.replace('_', ' ') })
                            KrikoraCard(padding = PaddingValues(12.dp)) {
                                e.category?.let { TagLine(it.replace('_', ' ')) }
                                e.summary?.let {
                                    Text(
                                        text = it,
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.onSurface,
                                        modifier = Modifier.padding(top = 4.dp),
                                    )
                                }
                                e.mechanics?.let { NoteLine("Mechanics: $it") }
                                e.tactics.forEach { t -> NoteLine("• $t") }
                                e.keyPoints.forEach { t -> NoteLine("• $t") }
                            }
                        }
                        NoteLine(data.note)
                    }
                }
            }
        }

        if (tab == 4) {
            if (challenges.loading && challenges.data == null) item { LoadingView("Loading quiz…") }
            if (challenges.error != null && challenges.data == null) item { ErrorView(message = challenges.error ?: "", onRetry = { viewModel.loadChallenges() }) }
            if (answerError != null) item { ErrorView(message = answerError ?: "") }
            challenges.data?.let { data ->
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        InfoNote("${data.count} questions from the KRIKORA knowledge bank. Pick an answer to see the result and the reason.")
                        data.note?.let { NoteLine(it) }
                    }
                }
                items(data.challenges.size) { index ->
                    val c = data.challenges[index]
                    val ans = answers[c.id]
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle((c.topic.ifBlank { "Quiz" }) + " · " + (c.difficulty.ifBlank { "medium" }))
                        KrikoraCard(padding = PaddingValues(12.dp)) {
                            Text(text = c.question, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.Bold)
                            androidx.compose.foundation.layout.Spacer(Modifier.height(6.dp))
                            c.options.forEach { option ->
                                val selected = ans != null && option == ans.correctAnswer
                                SelectablePill(
                                    text = option,
                                    selected = selected,
                                    onClick = { if (ans == null) viewModel.answer(c.id, option) },
                                )
                            }
                            if (ans != null) {
                                TagLine(if (ans.correct) "CORRECT" else "NOT QUITE")
                                FactRow("Correct answer", ans.correctAnswer ?: "—")
                                NoteLine(ans.explanation)
                            }
                        }
                    }
                }
            }
        }
    }
}
