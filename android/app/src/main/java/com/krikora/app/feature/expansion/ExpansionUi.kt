package com.krikora.app.feature.expansion

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.krikora.app.core.network.PlayerListItem
import com.krikora.app.core.network.SearchResponse
import com.krikora.app.data.CachedResult
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.Pill
import com.krikora.app.ui.userMessage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/** UI state for a screen that loads one cached payload. */
data class LoadState<T>(
    val loading: Boolean = true,
    val error: String? = null,
    val data: T? = null,
    val fromCache: Boolean = false,
    val cachedAt: Long? = null,
)

/** Runs a cached repository call and stores the result or the error message. */
suspend fun <T> MutableStateFlow<LoadState<T>>.runLoad(block: suspend () -> CachedResult<T>) {
    value = value.copy(loading = true, error = null)
    try {
        val r = block()
        value = LoadState(loading = false, error = null, data = r.data, fromCache = r.fromCache, cachedAt = r.cachedAt)
    } catch (e: Exception) {
        if (e is CancellationException) throw e
        value = value.copy(loading = false, error = e.userMessage())
    }
}

@Composable
fun InfoNote(text: String, modifier: Modifier = Modifier) {
    if (text.isBlank()) return
    KrikoraCard(modifier = modifier, padding = androidx.compose.foundation.layout.PaddingValues(12.dp)) {
        Text(text = text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
fun NoteLine(text: String?, modifier: Modifier = Modifier) {
    if (text.isNullOrBlank()) return
    Text(
        text = text,
        style = MaterialTheme.typography.labelSmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier.padding(top = 4.dp, start = 2.dp),
    )
}

@Composable
fun TagLine(vararg tags: String) {
    val clean = tags.filter { it.isNotBlank() }
    if (clean.isEmpty()) return
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        clean.forEach { t ->
            Pill(
                text = t,
                background = MaterialTheme.colorScheme.secondary.copy(alpha = 0.16f),
                foreground = MaterialTheme.colorScheme.secondary,
            )
        }
    }
}

/** One text line with a bold value at the end. */
@Composable
fun FactRow(label: String, value: String) {
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.weight(1f),
        )
        Spacer(Modifier.width(8.dp))
        Text(
            text = value,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurface,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.weight(1.2f),
        )
    }
}

/** A horizontal bar built from plain boxes. No chart library needed. */
@Composable
fun BarRow(label: String, value: Double, max: Double, caption: String) {
    val fraction = if (max <= 0.0) 0f else (value / max).coerceIn(0.0, 1.0).toFloat()
    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = label,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.weight(1f),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(text = caption, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Spacer(Modifier.height(3.dp))
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(8.dp)
                .clip(RoundedCornerShape(4.dp))
                .background(MaterialTheme.colorScheme.surfaceVariant)
                .border(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.35f), RoundedCornerShape(4.dp)),
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(fraction.coerceAtLeast(0.02f))
                    .height(8.dp)
                    .clip(RoundedCornerShape(4.dp))
                    .background(MaterialTheme.colorScheme.primary),
            )
        }
    }
}

/** A clickable list row with a title and one detail line. */
@Composable
fun TapRow(title: String, detail: String, onClick: (() -> Unit)? = null, trailing: String? = null) {
    val base = if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier
    Row(
        modifier = Modifier.fillMaxWidth().then(base).padding(horizontal = 4.dp, vertical = 7.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onSurface,
                fontWeight = FontWeight.SemiBold,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            if (detail.isNotBlank()) {
                Text(
                    text = detail,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 3,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
        if (!trailing.isNullOrBlank()) {
            Spacer(Modifier.width(8.dp))
            Text(
                text = trailing,
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.primary,
                fontWeight = FontWeight.Bold,
            )
        }
    }
}

/** Renders any JSON value as short text. */
fun jsonText(element: JsonElement?): String = when (element) {
    null -> "—"
    is JsonPrimitive -> element.content
    else -> element.toString()
}

/** Turns a JSON object of statistics into readable "key: value" lines. */
fun statLines(stats: JsonObject): List<String> = stats.entries.map { (key, value) ->
    val label = key.replace('_', ' ').replaceFirstChar { it.uppercaseChar() }
    "$label: ${jsonText(value)}"
}

/** One selectable search result (player, team, venue, competition or innings). */
data class NameHit(val id: Int, val label: String, val detail: String = "")

/** Full name for display. Falls back to the short name only when no full name is stored. */
fun displayName(fullName: String?, name: String): String = fullName?.takeIf { it.isNotBlank() }?.trim() ?: name

fun PlayerListItem.displayName(): String = displayName(fullName, name)

/** Player results from a unified search. */
fun playerHits(response: SearchResponse, limit: Int = 6): List<NameHit> =
    response.groups.players.take(limit).map { p ->
        NameHit(p.id, p.displayName(), listOfNotNull(p.country?.takeIf { it.isNotBlank() }, if (p.matches > 0) "${p.matches} matches" else null).joinToString(" · "))
    }

/** Team results from a unified search. */
fun teamHits(response: SearchResponse, limit: Int = 6): List<NameHit> =
    response.groups.teams.take(limit).map { t ->
        NameHit(t.id, t.name, listOfNotNull(t.teamType?.replaceFirstChar { it.uppercase() }, t.country?.takeIf { it.isNotBlank() }).joinToString(" · "))
    }

/** Venue results from a unified search. */
fun venueHits(response: SearchResponse, limit: Int = 6): List<NameHit> =
    response.groups.venues.take(limit).map { v -> NameHit(v.id, v.name, listOfNotNull(v.city?.takeIf { it.isNotBlank() }).joinToString("")) }

/** Competition results from a unified search. */
fun competitionHits(response: SearchResponse, limit: Int = 6): List<NameHit> =
    response.groups.competitions.take(limit).map { c -> NameHit(c.id, c.name, c.matchTypes.joinToString(", ")) }

/** Text field that searches by name. Shows matches under the field; tap one to pick it. */
@Composable
fun NameSearchField(
    label: String,
    query: String,
    onQueryChange: (String) -> Unit,
    hits: List<NameHit>,
    onPick: (NameHit) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth()) {
        OutlinedTextField(
            value = query,
            onValueChange = onQueryChange,
            label = { Text(label) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        if (hits.isNotEmpty()) {
            Spacer(Modifier.height(4.dp))
            KrikoraCard(padding = androidx.compose.foundation.layout.PaddingValues(6.dp)) {
                hits.forEach { hit ->
                    TapRow(title = hit.label, detail = hit.detail, trailing = "Pick", onClick = { onPick(hit) })
                }
            }
        }
    }
}
