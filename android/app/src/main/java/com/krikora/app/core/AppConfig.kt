package com.krikora.app.core

/**
 * Single place for brand and app-wide constants. Change the product name here
 * (and in res/values/strings.xml) without touching feature code.
 */
object AppConfig {
    const val BRAND_NAME = "KRIKORA"
    const val BRAND_TAGLINE = "THE WORLD OF CRICKET. REIMAGINED."
    const val ATTRIBUTION = "Match data provided by Cricsheet (https://cricsheet.org), licensed under the Open Data Commons Attribution License 1.0."
    const val COMMUNITY_NOTICE = "Community-scored record. Unverified. Never mixed with official match data."

    /** Public HTTPS API address (free Cloudflare tunnel to the laptop). Change in Profile if the address changes. */
    const val DEFAULT_API_BASE_URL = "https://boat-pregnancy-style-scanners.trycloudflare.com/"

    const val MATCHES_PAGE_SIZE = 20
    const val EXPLORE_PAGE_SIZE = 100
    const val SYNC_INTERVAL_HOURS = 6L
    const val CACHE_MAX_AGE_DAYS = 30L
}
