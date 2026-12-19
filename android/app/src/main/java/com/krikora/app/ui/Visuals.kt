package com.krikora.app.ui

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.krikora.app.R
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.ConcurrentHashMap

/** Small flag emoji for a country name. Falls back to a globe when no flag is known. */
fun flagEmoji(country: String?): String {
    val key = country?.trim().orEmpty()
    if (key.isEmpty()) return "🏏"
    return when (key.lowercase()) {
        "england" -> "🏴󠁧󠁢󠁥󠁮󠁧󠁿"
        "scotland" -> "🏴󠁧󠁢󠁳󠁣󠁴󠁿"
        "wales" -> "🏴󠁧󠁢󠁷󠁬󠁳󠁿"
        "west indies" -> "🌴"
        else -> {
            val code = COUNTRY_CODES[key.lowercase()]
            if (code != null) isoFlag(code) else "🌐"
        }
    }
}

private fun isoFlag(code: String): String {
    if (code.length != 2) return "🌐"
    val first = Character.toChars(0x1F1E6 + (code[0].uppercaseChar() - 'A'))
    val second = Character.toChars(0x1F1E6 + (code[1].uppercaseChar() - 'A'))
    return String(first) + String(second)
}

private val COUNTRY_CODES: Map<String, String> = mapOf(
    "afghanistan" to "AF", "antigua and barbuda" to "AG", "argentina" to "AR", "australia" to "AU",
    "austria" to "AT", "bahamas" to "BS", "bahrain" to "BH", "bangladesh" to "BD", "barbados" to "BB",
    "belgium" to "BE", "belize" to "BZ", "bermuda" to "BM", "bhutan" to "BT", "botswana" to "BW",
    "brazil" to "BR", "bulgaria" to "BG", "cambodia" to "KH", "cameroon" to "CM", "canada" to "CA",
    "cayman islands" to "KY", "chile" to "CL", "china" to "CN", "costa rica" to "CR", "croatia" to "HR",
    "cyprus" to "CY", "czechia" to "CZ", "czech republic" to "CZ", "denmark" to "DK", "dominica" to "DM",
    "estonia" to "EE", "eswatini" to "SZ", "fiji" to "FJ", "finland" to "FI", "france" to "FR",
    "germany" to "DE", "ghana" to "GH", "gibraltar" to "GI", "greece" to "GR", "grenada" to "GD",
    "guernsey" to "GG", "guyana" to "GY", "hong kong" to "HK", "hungary" to "HU", "india" to "IN",
    "indonesia" to "ID", "ireland" to "IE", "isle of man" to "IM", "israel" to "IL", "italy" to "IT",
    "jamaica" to "JM", "japan" to "JP", "jersey" to "JE", "kenya" to "KE", "kuwait" to "KW",
    "lesotho" to "LS", "luxembourg" to "LU", "malawi" to "MW", "malaysia" to "MY", "maldives" to "MV",
    "mali" to "ML", "malta" to "MT", "mexico" to "MX", "mongolia" to "MN", "mozambique" to "MZ",
    "namibia" to "NA", "nepal" to "NP", "netherlands" to "NL", "new zealand" to "NZ", "nigeria" to "NG",
    "norway" to "NO", "oman" to "OM", "pakistan" to "PK", "panama" to "PA", "papua new guinea" to "PG",
    "philippines" to "PH", "poland" to "PL", "portugal" to "PT", "qatar" to "QA", "romania" to "RO",
    "russia" to "RU", "rwanda" to "RW", "samoa" to "WS", "saudi arabia" to "SA", "serbia" to "RS",
    "seychelles" to "SC", "sierra leone" to "SL", "singapore" to "SG", "slovenia" to "SI",
    "south africa" to "ZA", "south korea" to "KR", "spain" to "ES", "sri lanka" to "LK", "sweden" to "SE",
    "switzerland" to "CH", "tanzania" to "TZ", "thailand" to "TH", "trinidad and tobago" to "TT",
    "turkey" to "TR", "uganda" to "UG", "ukraine" to "UA", "united arab emirates" to "AE",
    "united kingdom" to "GB", "united states" to "US", "united states of america" to "US",
    "vanuatu" to "VU", "zimbabwe" to "ZW",
    "saint kitts and nevis" to "KN", "saint lucia" to "LC", "saint vincent and the grenadines" to "VC",
)

/** Round badge with a vector icon (trophy, cricket, chart, compass, spark) or a short glyph. */
@Composable
fun IconBadge(painter: Painter, size: Dp = 40.dp, modifier: Modifier = Modifier) {
    Box(
        modifier = modifier
            .size(size)
            .clip(CircleShape)
            .background(MaterialTheme.colorScheme.primaryContainer),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            painter = painter,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onPrimaryContainer,
            modifier = Modifier.size(size * 0.54f),
        )
    }
}

/** Round badge with a short text glyph. Prefer the painter version for UI icons. */
@Composable
fun IconBadge(glyph: String, size: Dp = 40.dp, modifier: Modifier = Modifier) {
    Box(
        modifier = modifier
            .size(size)
            .clip(CircleShape)
            .background(MaterialTheme.colorScheme.primaryContainer),
        contentAlignment = Alignment.Center,
    ) {
        Text(text = glyph, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onPrimaryContainer)
    }
}

/** Country name with a small flag icon before it. */
@Composable
fun CountryLabel(country: String?, modifier: Modifier = Modifier, prefix: String? = null) {
    if (country.isNullOrBlank()) return
    Row(modifier = modifier, verticalAlignment = Alignment.CenterVertically) {
        Text(text = flagEmoji(country), style = MaterialTheme.typography.bodyMedium)
        Spacer(Modifier.width(5.dp))
        Text(
            text = if (prefix != null) "$prefix $country" else country,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

private val photoCache = ConcurrentHashMap<String, ImageBitmap>()

/** Loads an image from an https URL with a small in-memory cache. Draws nothing until loaded. */
@Composable
fun RemoteImage(url: String?, modifier: Modifier = Modifier, contentDescription: String? = null) {
    if (url.isNullOrBlank()) return
    val bitmap by produceState<ImageBitmap?>(initialValue = photoCache[url], key1 = url) {
        if (value != null) return@produceState
        value = withContext(Dispatchers.IO) {
            runCatching {
                val connection = (URL(url).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 10_000
                    readTimeout = 15_000
                    instanceFollowRedirects = true
                    setRequestProperty("User-Agent", "KRIKORA-Android/1.0 (player photo)")
                }
                connection.inputStream.use { BitmapFactory.decodeStream(it)?.asImageBitmap() }
            }.getOrNull()?.also { photoCache[url] = it }
        }
    }
    val image = bitmap
    if (image != null) {
        Image(
            bitmap = image,
            contentDescription = contentDescription,
            contentScale = ContentScale.Crop,
            modifier = modifier,
        )
    }
}

/** Player photo when one exists, otherwise a person icon. */
@Composable
fun PlayerAvatar(name: String, photoUrl: String? = null, size: Dp = 44.dp, modifier: Modifier = Modifier) {
    Box(
        modifier = modifier.size(size).clip(CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        IconBadge(painter = painterResource(R.drawable.ic_person), size = size)
        if (!photoUrl.isNullOrBlank()) {
            RemoteImage(
                url = photoUrl,
                contentDescription = "Photo of $name",
                modifier = Modifier.matchParentSize().clip(CircleShape),
            )
        }
    }
}

/** Team badge: a national flag for international teams, a shield icon for clubs. */
@Composable
fun TeamBadge(name: String, country: String? = null, teamType: String? = null, size: Dp = 40.dp, modifier: Modifier = Modifier) {
    val isNational = teamType == "international" || (teamType == null && !country.isNullOrBlank())
    if (isNational) {
        Box(
            modifier = modifier
                .size(size)
                .clip(CircleShape)
                .background(MaterialTheme.colorScheme.primaryContainer),
            contentAlignment = Alignment.Center,
        ) {
            Text(text = flagEmoji(country ?: name), fontSize = (size.value * 0.46f).sp)
        }
    } else {
        IconBadge(painter = painterResource(R.drawable.ic_team), size = size, modifier = modifier)
    }
}
