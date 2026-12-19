package com.krikora.app.ui

import java.text.SimpleDateFormat
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Date
import java.util.Locale

private val dayFormat = DateTimeFormatter.ofPattern("d MMM yyyy", Locale.ENGLISH)

fun formatDate(iso: String?): String {
    if (iso.isNullOrBlank()) return "—"
    val day = iso.take(10)
    return try {
        LocalDate.parse(day).format(dayFormat)
    } catch (e: Exception) {
        day
    }
}

fun formatTimestamp(ms: Long?): String {
    if (ms == null) return "—"
    return SimpleDateFormat("d MMM, HH:mm", Locale.ENGLISH).format(Date(ms))
}

fun dec(value: Double?, digits: Int = 2): String {
    if (value == null) return "—"
    return String.format(Locale.US, "%.${digits}f", value)
}

fun pct(value: Double?): String {
    if (value == null) return "—"
    return String.format(Locale.US, "%.1f%%", value)
}

fun intOrDash(value: Int?): String = value?.toString() ?: "—"

fun matchTypeLabel(format: String?): String = when (format) {
    "Test", "MDM" -> "TEST"
    "ODI", "ODM" -> "ODI"
    "T20", "IT20" -> "T20"
    else -> format?.uppercase(Locale.ENGLISH) ?: "MATCH"
}

fun genderLabel(gender: String?): String = when (gender) {
    "male" -> "Men"
    "female" -> "Women"
    else -> "Mixed"
}

fun matchTitle(matchTeams: List<com.krikora.app.core.network.NamedRef>): String {
    val names = matchTeams.mapNotNull { it.name }
    return if (names.size >= 2) "${names[0]} vs ${names[1]}" else names.firstOrNull() ?: "Match"
}

fun coverageStatusLabel(status: String?): String = when (status) {
    "COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE" -> "Verified for source catalogue"
    "PARTIAL" -> "Partial"
    "GAPS_IDENTIFIED" -> "Gaps identified"
    "NOT_AVAILABLE" -> "Not available"
    "NOT_VERIFIED" -> "Not verified"
    "RESTRICTED_BY_LICENSE" -> "Restricted by licence"
    else -> status?.replace('_', ' ')?.lowercase(Locale.ENGLISH)?.replaceFirstChar { it.uppercase() } ?: "Unknown"
}

fun phaseLabel(phase: String?): String = when (phase) {
    "powerplay" -> "Powerplay"
    "middle" -> "Middle overs"
    "death" -> "Death overs"
    else -> phase ?: ""
}
