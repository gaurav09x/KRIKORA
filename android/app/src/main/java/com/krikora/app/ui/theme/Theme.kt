package com.krikora.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import com.krikora.app.R

// KRIKORA "floodlit scorebook" palette: deep pitch green, electric lime signal, warm chalk ink.
val Charcoal = Color(0xFF07120E)
val CharcoalSurface = Color(0xFF0E1D16)
val CharcoalElevated = Color(0xFF172B21)
val Turf = Color(0xFF3DDC97)
val TurfDeep = Color(0xFF0B6B44)
val Lime = Color(0xFFD6F45B)
val Amber = Color(0xFFFFB454)
val Ink = Color(0xFFF4F7EE)
val MutedInk = Color(0xFF9DB3A5)
val Line = Color(0xFF2C4437)
val Paper = Color(0xFFF3F6EC)
val PaperSurface = Color(0xFFFFFFFF)
val PaperElevated = Color(0xFFE5ECDD)
val PaperInk = Color(0xFF0B1711)
val PaperMuted = Color(0xFF52655B)
val PaperLine = Color(0xFFC6D3C1)

// Display: Bebas Neue (condensed scoreboard headline). Body: Barlow (clean sports UI text).
val DisplayFamily = FontFamily(Font(R.font.bebasneue, FontWeight.Normal))
val BodyFamily = FontFamily(
    Font(R.font.barlow_regular, FontWeight.Normal),
    Font(R.font.barlow_medium, FontWeight.Medium),
    Font(R.font.barlow_semibold, FontWeight.SemiBold),
    Font(R.font.barlow_bold, FontWeight.Bold),
)

private val DarkColors = darkColorScheme(
    primary = Turf,
    onPrimary = Color(0xFF03291C),
    primaryContainer = Color(0xFF124832),
    onPrimaryContainer = Color(0xFFCDF7E2),
    secondary = Lime,
    onSecondary = Color(0xFF1B2A04),
    secondaryContainer = Color(0xFF33420F),
    onSecondaryContainer = Color(0xFFEAF9B8),
    tertiary = Amber,
    onTertiary = Color(0xFF2B1A00),
    background = Charcoal,
    onBackground = Ink,
    surface = CharcoalSurface,
    onSurface = Ink,
    surfaceVariant = CharcoalElevated,
    onSurfaceVariant = MutedInk,
    outline = Line,
    outlineVariant = Color(0xFF21352A),
    error = Color(0xFFFF7A72),
    onError = Color(0xFF2B0707),
)

private val LightColors = lightColorScheme(
    primary = TurfDeep,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFC7EEDB),
    onPrimaryContainer = Color(0xFF00281B),
    secondary = Color(0xFF4F6700),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFDDF3AE),
    onSecondaryContainer = Color(0xFF161F00),
    tertiary = Color(0xFF8A5300),
    onTertiary = Color.White,
    background = Paper,
    onBackground = PaperInk,
    surface = PaperSurface,
    onSurface = PaperInk,
    surfaceVariant = PaperElevated,
    onSurfaceVariant = PaperMuted,
    outline = PaperLine,
    outlineVariant = Color(0xFFDCE5D6),
    error = Color(0xFFB3261E),
    onError = Color.White,
)

val KrikoraTypography = Typography(
    displaySmall = TextStyle(
        fontFamily = DisplayFamily,
        fontWeight = FontWeight.Normal,
        fontSize = 48.sp,
        lineHeight = 48.sp,
        letterSpacing = 1.sp,
    ),
    headlineMedium = TextStyle(
        fontFamily = DisplayFamily,
        fontWeight = FontWeight.Normal,
        fontSize = 34.sp,
        lineHeight = 36.sp,
        letterSpacing = 0.8.sp,
    ),
    headlineSmall = TextStyle(
        fontFamily = DisplayFamily,
        fontWeight = FontWeight.Normal,
        fontSize = 28.sp,
        lineHeight = 30.sp,
        letterSpacing = 0.6.sp,
    ),
    titleLarge = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.Bold,
        fontSize = 19.sp,
        lineHeight = 24.sp,
        letterSpacing = (-0.1).sp,
    ),
    titleMedium = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.SemiBold,
        fontSize = 16.sp,
        lineHeight = 21.sp,
    ),
    titleSmall = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.SemiBold,
        fontSize = 14.sp,
        lineHeight = 18.sp,
        letterSpacing = 0.1.sp,
    ),
    bodyLarge = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.Normal,
        fontSize = 16.sp,
        lineHeight = 23.sp,
    ),
    bodyMedium = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp,
    ),
    bodySmall = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.Normal,
        fontSize = 12.5.sp,
        lineHeight = 18.sp,
    ),
    labelLarge = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.SemiBold,
        fontSize = 14.sp,
        lineHeight = 18.sp,
    ),
    labelMedium = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.SemiBold,
        fontSize = 11.5.sp,
        lineHeight = 15.sp,
        letterSpacing = 0.6.sp,
    ),
    labelSmall = TextStyle(
        fontFamily = BodyFamily,
        fontWeight = FontWeight.Medium,
        fontSize = 11.sp,
        lineHeight = 15.sp,
        letterSpacing = 0.5.sp,
    ),
)

@Composable
fun KrikoraTheme(themeMode: String = "system", content: @Composable () -> Unit) {
    val dark = when (themeMode) {
        "dark" -> true
        "light" -> false
        else -> isSystemInDarkTheme()
    }
    MaterialTheme(
        colorScheme = if (dark) DarkColors else LightColors,
        typography = KrikoraTypography,
        content = content,
    )
}
