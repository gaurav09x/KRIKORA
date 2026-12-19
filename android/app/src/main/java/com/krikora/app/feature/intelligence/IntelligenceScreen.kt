package com.krikora.app.feature.intelligence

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
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.krikora.app.core.network.ChasePrediction
import com.krikora.app.core.network.CompareResponse
import com.krikora.app.core.network.LeaderRow
import com.krikora.app.core.network.QueryAnswer
import com.krikora.app.data.CricketRepository
import com.krikora.app.ui.components.ErrorView
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.OfflineBanner
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SecondaryActionButton
import com.krikora.app.ui.components.SectionTitle
import com.krikora.app.ui.components.SelectablePill
import com.krikora.app.ui.dec
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class IntelligenceUiState(
    val examples: List<String> = emptyList(),
    val examplesNote: String? = null,
    val question: String = "",
    val asking: Boolean = false,
    val answer: QueryAnswer? = null,
    val items: List<LeaderRow> = emptyList(),
    val compare: CompareResponse? = null,
    val error: String? = null,
    // chase predictor form
    val target: String = "",
    val score: String = "",
    val overs: String = "",
    val wickets: String = "",
    val oversLimit: String = "20",
    val predicting: Boolean = false,
    val prediction: ChasePrediction? = null,
    val predictError: String? = null,
)

class IntelligenceViewModel(private val repository: CricketRepository) : androidx.lifecycle.ViewModel() {

    private val _state = MutableStateFlow(IntelligenceUiState())
    val state = _state.asStateFlow()

    init {
        viewModelScope.launch {
            val result = runCatching { repository.intelligenceExamples() }.getOrNull()
            _state.value = _state.value.copy(
                examples = result?.examples ?: emptyList(),
                examplesNote = result?.note,
            )
        }
    }

    fun setQuestion(value: String) {
        _state.value = _state.value.copy(question = value)
    }

    fun pickExample(value: String) {
        _state.value = _state.value.copy(question = value)
        ask()
    }

    fun ask() {
        val q = _state.value.question.trim()
        if (q.length < 2) {
            _state.value = _state.value.copy(error = "Type a question with at least 2 characters.")
            return
        }
        if (_state.value.asking) return
        _state.value = _state.value.copy(
            asking = true, error = null, answer = null, items = emptyList(), compare = null,
        )
        viewModelScope.launch {
            try {
                val result = repository.askIntelligence(q)
                _state.value = _state.value.copy(
                    asking = false,
                    error = null,
                    answer = result.answer,
                    items = result.items,
                    compare = result.compare,
                )
            } catch (e: Exception) {
                _state.value = _state.value.copy(asking = false, error = e.userMessage())
            }
        }
    }

    // ------------------------------------------------------------ chase form
    fun setTarget(v: String) = updateForm { it.copy(target = v.filter { ch -> ch.isDigit() }) }
    fun setScore(v: String) = updateForm { it.copy(score = v.filter { ch -> ch.isDigit() }) }
    fun setWickets(v: String) = updateForm { it.copy(wickets = v.filter { ch -> ch.isDigit() }) }
    fun setOvers(v: String) = updateForm { it.copy(overs = v.filter { ch -> ch.isDigit() || ch == '.' }) }
    fun setOversLimit(v: String) = updateForm { it.copy(oversLimit = v.filter { ch -> ch.isDigit() }) }

    private fun updateForm(change: (IntelligenceUiState) -> IntelligenceUiState) {
        _state.value = change(_state.value)
    }

    fun predict() {
        val s = _state.value
        val target = s.target.toIntOrNull()
        val score = s.score.toIntOrNull()
        val overs = s.overs.toDoubleOrNull()
        val wickets = s.wickets.toIntOrNull()
        val oversLimit = s.oversLimit.toIntOrNull() ?: 20
        if (target == null || target < 1 || target > 600) {
            _state.value = s.copy(predictError = "Target must be a whole number from 1 to 600.")
            return
        }
        if (score == null || score < 0 || score > 600) {
            _state.value = s.copy(predictError = "Score must be a whole number from 0 to 600.")
            return
        }
        if (overs == null || overs < 0) {
            _state.value = s.copy(predictError = "Overs must be a number such as 11 or 11.4 (4 balls).")
            return
        }
        if (wickets == null || wickets < 0 || wickets > 10) {
            _state.value = s.copy(predictError = "Wickets must be a whole number from 0 to 10.")
            return
        }
        if (oversLimit < 1 || oversLimit > 50) {
            _state.value = s.copy(predictError = "Overs per innings must be from 1 to 50.")
            return
        }
        if (s.predicting) return
        _state.value = s.copy(predicting = true, predictError = null, prediction = null)
        viewModelScope.launch {
            try {
                val p = repository.predictChase(target, score, overs, wickets, oversLimit)
                _state.value = _state.value.copy(predicting = false, predictError = null, prediction = p)
            } catch (e: Exception) {
                _state.value = _state.value.copy(predicting = false, predictError = e.userMessage())
            }
        }
    }
}

@Composable
fun IntelligenceScreen(viewModel: IntelligenceViewModel, onBack: () -> Unit, onOpenPlayer: (Int) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = "Intelligence",
                subtitle = "Grounded answers and match estimates from stored data",
                onBack = onBack,
            )
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text(
                        text = "Every answer is computed from stored match data by fixed rules. Your question is matched to a predefined query. If no query fits, KRIKORA says so and does not guess. Predictions are statistical estimates, not facts.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        item {
            LazyRow(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp)) {
                items(state.examples.size) { index ->
                    val example = state.examples[index]
                    SelectablePill(example, selected = state.question == example) { viewModel.pickExample(example) }
                }
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                OutlinedTextField(
                    value = state.question,
                    onValueChange = { viewModel.setQuestion(it) },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Ask a question, or pick an example above") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                    keyboardActions = KeyboardActions(onSend = { viewModel.ask() }),
                )
                Spacer(Modifier.height(6.dp))
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    SecondaryActionButton(
                        text = if (state.asking) "Thinking…" else "Ask",
                        onClick = { if (!state.asking) viewModel.ask() },
                    )
                    if (state.error != null) {
                        Text(text = state.error ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                }
            }
        }
        if (state.answer != null) {
            item {
                Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                    SectionTitle("Answer")
                    val ans = state.answer!!
                    KrikoraCard(padding = PaddingValues(12.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Pill(
                                text = if (ans.supported) "SUPPORTED QUERY" else "NOT SUPPORTED",
                                background = if (ans.supported) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.tertiary.copy(alpha = 0.18f),
                                foreground = if (ans.supported) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.tertiary,
                            )
                            Spacer(Modifier.weight(1f))
                            ans.intent?.let {
                                Text(text = it.replace('_', ' '), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        Text(
                            text = ans.answer ?: "",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                        ans.notes.forEach { note ->
                            Spacer(Modifier.height(4.dp))
                            Text(text = "• $note", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
            if (state.items.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Results · ${state.items.size} rows")
                        KrikoraCard(padding = PaddingValues(10.dp)) {
                            state.items.forEachIndexed { index, row ->
                                val rank = if (row.rank > 0) row.rank else index + 1
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clickable { if (row.playerId > 0) onOpenPlayer(row.playerId) }
                                        .padding(vertical = 7.dp, horizontal = 2.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    Text(
                                        text = rank.toString(),
                                        style = MaterialTheme.typography.labelLarge,
                                        color = MaterialTheme.colorScheme.primary,
                                        textAlign = TextAlign.Center,
                                        modifier = Modifier.width(26.dp),
                                    )
                                    Column(modifier = Modifier.weight(1f)) {
                                        Text(
                                            text = row.playerName,
                                            style = MaterialTheme.typography.titleSmall,
                                            color = MaterialTheme.colorScheme.onSurface,
                                            fontWeight = FontWeight.SemiBold,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis,
                                        )
                                        val detail = listOfNotNull(
                                            row.runs?.let { "$it runs" },
                                            row.wickets?.let { "$it wkts" },
                                            row.overs?.let { "$it ov" },
                                            row.strikeRate?.let { "SR ${dec(it, 1)}" },
                                            row.economy?.let { "Econ ${dec(it)}" },
                                            row.average?.let { "Avg ${dec(it)}" },
                                            row.sixes?.let { "$it sixes" },
                                            row.dots?.let { "$it dots" },
                                        ).joinToString(" · ")
                                        if (detail.isNotBlank()) {
                                            Text(
                                                text = detail,
                                                style = MaterialTheme.typography.labelSmall,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                                maxLines = 2,
                                                overflow = TextOverflow.Ellipsis,
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            val compareResult = state.compare
            if (compareResult != null) {
                item {
                    CompareResultCard(compareResult)
                }
            }
            val ans = state.answer!!
            if (!ans.supported && ans.supportedQuestions.isNotEmpty()) {
                item {
                    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                        SectionTitle("Questions KRIKORA can answer")
                        KrikoraCard(padding = PaddingValues(8.dp)) {
                            ans.supportedQuestions.forEach { q ->
                                Text(
                                    text = q,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clickable { viewModel.pickExample(q) }
                                        .padding(vertical = 8.dp, horizontal = 4.dp),
                                )
                            }
                        }
                    }
                }
            }
        }

        // ------------------------------------------------------- chase predictor
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("T20 chase estimate")
                KrikoraCard(padding = PaddingValues(12.dp)) {
                    Text(
                        text = "Enter the state of a T20 run chase. The model was trained on stored T20 matches with a time-based split. It only knows the score, overs and wickets.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(8.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = state.target, onValueChange = { viewModel.setTarget(it) },
                            label = { Text("Target") }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f),
                        )
                        OutlinedTextField(
                            value = state.score, onValueChange = { viewModel.setScore(it) },
                            label = { Text("Score") }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f),
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = state.overs, onValueChange = { viewModel.setOvers(it) },
                            label = { Text("Overs (e.g. 11.4)") }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                            modifier = Modifier.weight(1.4f),
                        )
                        OutlinedTextField(
                            value = state.wickets, onValueChange = { viewModel.setWickets(it) },
                            label = { Text("Wickets") }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f),
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = state.oversLimit, onValueChange = { viewModel.setOversLimit(it) },
                            label = { Text("Overs limit") }, singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f),
                        )
                        SecondaryActionButton(
                            text = if (state.predicting) "Calculating…" else "Estimate",
                            onClick = { if (!state.predicting) viewModel.predict() },
                            modifier = Modifier.padding(top = 6.dp),
                        )
                    }
                    if (state.predictError != null) {
                        Spacer(Modifier.height(6.dp))
                        Text(text = state.predictError ?: "", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                    }
                }
            }
        }
        state.prediction?.let { p ->
            item { PredictionCard(p) }
        }
    }
}

@Composable
private fun CompareResultCard(result: CompareResponse) {
    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
        SectionTitle("Player comparison")
        result.players.forEach { p ->
            KrikoraCard(modifier = Modifier.padding(vertical = 4.dp), padding = PaddingValues(12.dp)) {
                Text(text = p.player?.name ?: "Player", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                Spacer(Modifier.height(4.dp))
                p.batting?.let { b ->
                    Text(
                        text = "Batting: ${b.runs} runs · ${b.innings} inn · avg ${dec(b.average)} · SR ${dec(b.strikeRate, 1)} · HS ${b.highScore}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                p.bowling?.let { w ->
                    Text(
                        text = "Bowling: ${w.wickets} wkts · ${w.overs} ov · econ ${dec(w.economy)} · avg ${dec(w.average)}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        if (!result.note.isNullOrBlank()) {
            Text(text = result.note ?: "", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun PredictionCard(p: ChasePrediction) {
    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
        SectionTitle("Chase estimate")
        KrikoraCard(padding = PaddingValues(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = p.probabilityPercent?.let { "${dec(it, 1)}%" } ?: p.probability?.let { dec(it * 100, 1) + "%" } ?: "—",
                    style = MaterialTheme.typography.headlineMedium,
                    color = MaterialTheme.colorScheme.primary,
                    fontWeight = FontWeight.Black,
                )
                Spacer(Modifier.width(10.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Text(text = "Chasing team win probability", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    p.confidence?.let { Text(text = "Confidence: $it", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                }
            }
            p.note?.let {
                Spacer(Modifier.height(6.dp))
                Text(text = it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface)
            }
            p.state?.let { st ->
                Spacer(Modifier.height(8.dp))
                val bits = listOfNotNull(
                    "${st.runsNeeded} runs needed",
                    "${st.ballsRemaining} balls left",
                    st.requiredRunRate?.let { "Required rate ${dec(it)}" },
                ).joinToString(" · ")
                Text(text = bits, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface)
            }
            Spacer(Modifier.height(8.dp))
            Text(
                text = p.disclosure ?: "Predictions are statistical estimates, not facts.",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            p.modelVersion?.let {
                Text(text = "Model: $it", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            p.limitations.take(4).forEach { line ->
                Spacer(Modifier.height(2.dp))
                Text(text = "• $line", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}
