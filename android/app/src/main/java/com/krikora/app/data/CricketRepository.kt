package com.krikora.app.data

import com.krikora.app.core.AppConfig
import com.krikora.app.core.db.CacheDao
import com.krikora.app.core.db.CacheEntity
import com.krikora.app.core.network.ApiProvider
import com.krikora.app.core.network.AppRelease
import com.krikora.app.core.network.BrandConfig
import com.krikora.app.core.network.ChasePrediction
import com.krikora.app.core.network.LiveMatchDetailResponse
import com.krikora.app.core.network.ChaseRequest
import com.krikora.app.core.network.ChaseResponse
import com.krikora.app.core.network.FallOfWicketsResponse
import com.krikora.app.core.network.PartnershipsResponse
import com.krikora.app.core.network.RunRateResponse
import com.krikora.app.core.network.TrendsResponse
import com.krikora.app.core.network.CommunityActionResponse
import com.krikora.app.core.network.CommunityCompleteRequest
import com.krikora.app.core.network.CommunityCorrectionRequest
import com.krikora.app.core.network.CommunityCorrectionResponse
import com.krikora.app.core.network.CommunityEventRequest
import com.krikora.app.core.network.CommunityEventResponse
import com.krikora.app.core.network.CommunityMatchCreated
import com.krikora.app.core.network.CommunityMatchCreateRequest
import com.krikora.app.core.network.CommunityMatchPage
import com.krikora.app.core.network.CommunityScorecard
import com.krikora.app.core.network.CompareResponse
import com.krikora.app.core.network.CompetitionDetail
import com.krikora.app.core.network.CompetitionListItem
import com.krikora.app.core.network.CoverageSummary
import com.krikora.app.core.network.DeliveryDto
import com.krikora.app.core.network.Freshness
import com.krikora.app.core.network.LeadersResponse
import com.krikora.app.core.network.LiveFixturesResponse
import com.krikora.app.core.network.LiveMatchesResponse
import com.krikora.app.core.network.LiveRecentResponse
import com.krikora.app.core.network.LiveStatus
import com.krikora.app.core.network.MatchDetail
import com.krikora.app.core.network.MatchOptions
import com.krikora.app.core.network.MatchSummary
import com.krikora.app.core.network.LeaderRow
import com.krikora.app.core.network.PageResponse
import com.krikora.app.core.network.PlayerListItem
import com.krikora.app.core.network.PlayerProfile
import com.krikora.app.core.network.PlayerStats
import com.krikora.app.core.network.QueryAnswer
import com.krikora.app.core.network.QueryExamples
import com.krikora.app.core.network.QueryRequest
import com.krikora.app.core.network.RecordsResponse
import com.krikora.app.core.network.SearchResponse
import com.krikora.app.core.network.Standings
import com.krikora.app.core.network.TeamDetail
import com.krikora.app.core.network.TeamListItem
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.decodeFromJsonElement

data class CachedResult<T>(val data: T, val fromCache: Boolean, val cachedAt: Long?)

/** Structured question answer with typed rows extracted from the flexible `data` payload. */
data class IntelligenceAnswer(
    val answer: QueryAnswer,
    val items: List<LeaderRow> = emptyList(),
    val compare: CompareResponse? = null,
)

/**
 * Single data layer for the app. Reads go to the API first; on any failure the
 * last saved copy from Room is returned with `fromCache = true` so the UI can
 * show an offline/stale label instead of an empty screen.
 */
class CricketRepository(
    private val apiProvider: ApiProvider,
    private val cache: CacheDao,
    private val json: Json,
) {

    private suspend inline fun <reified T> cached(key: String, crossinline fetch: suspend () -> T): CachedResult<T> {
        return try {
            val fresh = fetch()
            val now = System.currentTimeMillis()
            cache.put(CacheEntity(cacheKey = key, payload = json.encodeToString(fresh), updatedAt = now))
            CachedResult(fresh, fromCache = false, cachedAt = now)
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            val local = cache.get(key) ?: throw e
            CachedResult(json.decodeFromString<T>(local.payload), fromCache = true, cachedAt = local.updatedAt)
        }
    }

    suspend fun brand(): CachedResult<BrandConfig> = cached("brand") { apiProvider.api().brand() }

    suspend fun liveStatus(): CachedResult<LiveStatus> = cached("live_status") { apiProvider.api().liveStatus() }

    /** Live matches from the configured provider. Never cached: a stale live score would be wrong. */
    suspend fun liveMatches(): LiveMatchesResponse = apiProvider.api().liveMatches()

    /** Upcoming fixtures for the next days from the configured provider. Never cached. */
    suspend fun liveFixtures(days: Int = 7): LiveFixturesResponse = apiProvider.api().liveFixtures(days)

    /** Recently finished matches from the configured provider. Never cached. */
    suspend fun liveRecent(days: Int = 7): LiveRecentResponse = apiProvider.api().liveRecent(days)

    /** Scorecard for one live or recent provider match. Cached by the server, not here. */
    suspend fun liveMatchDetail(sourceId: String): LiveMatchDetailResponse = apiProvider.api().liveMatchDetail(sourceId)

    suspend fun coverageSummary(): CachedResult<CoverageSummary> = cached("coverage_summary") { apiProvider.api().coverageSummary() }

    suspend fun freshness(format: String?): CachedResult<Freshness> =
        cached("freshness_${format ?: "all"}") { apiProvider.api().freshness(format) }

    suspend fun matches(
        format: String? = null,
        gender: String? = null,
        country: String? = null,
        category: String? = null,
        teamId: Int? = null,
        competitionId: Int? = null,
        season: String? = null,
        hasResult: Boolean? = null,
        sort: String = "date_desc",
        page: Int = 1,
    ): CachedResult<PageResponse<MatchSummary>> {
        val key = "matches_${format}_${gender}_${country}_${category}_${teamId}_${competitionId}_${season}_${hasResult}_${sort}_$page"
        return cached(key) {
            apiProvider.api().matches(
                format = format,
                gender = gender,
                country = country,
                category = category,
                teamId = teamId,
                competitionId = competitionId,
                season = season,
                hasResult = hasResult,
                sort = sort,
                page = page,
                pageSize = AppConfig.MATCHES_PAGE_SIZE,
            )
        }
    }

    suspend fun matchOptions(): CachedResult<MatchOptions> =
        cached("match_options") { apiProvider.api().matchOptions() }

    suspend fun match(id: Int): CachedResult<MatchDetail> = cached("match_$id") { apiProvider.api().matchDetail(id, false) }

    /** Ball-by-ball timeline is fetched on demand and is not cached (it is large). */
    suspend fun matchDeliveries(id: Int): List<DeliveryDto> = apiProvider.api().matchDetail(id, true).deliveries ?: emptyList()

    suspend fun players(q: String? = null, page: Int = 1, gender: String? = null): CachedResult<PageResponse<PlayerListItem>> =
        cached("players_${q ?: ""}_${gender ?: "all"}_$page") {
            apiProvider.api().players(q = q, gender = gender, page = page, pageSize = AppConfig.EXPLORE_PAGE_SIZE)
        }

    suspend fun player(id: Int): CachedResult<PlayerProfile> = cached("player_$id") { apiProvider.api().player(id) }

    suspend fun playerStats(id: Int, format: String? = null): CachedResult<PlayerStats> =
        cached("player_stats_${id}_${format ?: "all"}") { apiProvider.api().playerStats(id, format) }

    suspend fun comparePlayers(
        ids: List<Int>,
        format: String? = null,
        matchCategory: String? = null,
        gender: String? = null,
        dateFrom: String? = null,
        dateTo: String? = null,
    ): CachedResult<CompareResponse> =
        cached("compare_${ids.joinToString("-")}_${format ?: "all"}_${matchCategory ?: "all"}_${gender ?: "all"}_${dateFrom ?: ""}_${dateTo ?: ""}") {
            apiProvider.api().comparePlayers(ids.joinToString(","), format, matchCategory, gender, dateFrom, dateTo)
        }

    suspend fun teams(q: String? = null, page: Int = 1): CachedResult<PageResponse<TeamListItem>> =
        cached("teams_${q ?: ""}_$page") { apiProvider.api().teams(q = q, page = page, pageSize = AppConfig.EXPLORE_PAGE_SIZE) }

    suspend fun team(id: Int, format: String? = null): CachedResult<TeamDetail> =
        cached("team_${id}_${format ?: "all"}") { apiProvider.api().team(id, format) }

    suspend fun competitions(q: String? = null, page: Int = 1): CachedResult<PageResponse<CompetitionListItem>> =
        cached("competitions_${q ?: ""}_$page") { apiProvider.api().competitions(q = q, page = page, pageSize = AppConfig.EXPLORE_PAGE_SIZE) }

    suspend fun competition(id: Int): CachedResult<CompetitionDetail> = cached("competition_$id") { apiProvider.api().competition(id) }

    suspend fun standings(id: Int, season: String): CachedResult<Standings> =
        cached("standings_${id}_$season") { apiProvider.api().standings(id, season) }

    suspend fun leaders(
        category: String,
        metric: String,
        format: String? = null,
        gender: String? = null,
        phase: String? = null,
        matchCategory: String? = null,
        limit: Int = 20,
    ): CachedResult<LeadersResponse> =
        cached("leaders_${category}_${metric}_${format}_${gender}_${phase}_${matchCategory ?: "all"}_$limit") {
            apiProvider.api().leaders(category = category, metric = metric, format = format, gender = gender, phase = phase, matchCategory = matchCategory, limit = limit)
        }

    // ------------------------------------------------------------- analysis
    suspend fun partnerships(format: String?, gender: String?, matchCategory: String?, limit: Int = 20): CachedResult<PartnershipsResponse> =
        cached("partnerships_${format ?: "all"}_${gender ?: "all"}_${matchCategory ?: "all"}_$limit") {
            apiProvider.api().partnerships(format, gender, matchCategory, limit)
        }

    suspend fun fallOfWickets(format: String?, gender: String?, matchCategory: String?, limit: Int = 10): CachedResult<FallOfWicketsResponse> =
        cached("fow_${format ?: "all"}_${gender ?: "all"}_${matchCategory ?: "all"}_$limit") {
            apiProvider.api().fallOfWickets(format, gender, matchCategory, limit)
        }

    suspend fun chase(format: String?, gender: String?, matchCategory: String?): CachedResult<ChaseResponse> =
        cached("chase_${format ?: "all"}_${gender ?: "all"}_${matchCategory ?: "all"}") {
            apiProvider.api().chase(format, gender, matchCategory)
        }

    suspend fun runRateByOver(format: String?, gender: String?, matchCategory: String?): CachedResult<RunRateResponse> {
        val maxOvers = if (format == "ODI" || format == "ODM") 50 else 20
        return cached("runrate_${format ?: "all"}_${gender ?: "all"}_${matchCategory ?: "all"}_$maxOvers") {
            apiProvider.api().runRateByOver(format, gender, matchCategory, maxOvers)
        }
    }

    suspend fun seasonTrends(format: String?, gender: String?, matchCategory: String?, limit: Int = 24): CachedResult<TrendsResponse> =
        cached("trends_${format ?: "all"}_${gender ?: "all"}_${matchCategory ?: "all"}_$limit") {
            apiProvider.api().seasonTrends(format, gender, matchCategory, limit)
        }

    suspend fun records(
        format: String? = null,
        limit: Int = 10,
        category: String? = "international",
        gender: String? = null,
        dateFrom: String? = null,
        dateTo: String? = null,
    ): CachedResult<RecordsResponse> =
        cached("records_${format ?: "all"}_${category ?: "all"}_${gender ?: "all"}_${dateFrom ?: ""}_${dateTo ?: ""}_$limit") {
            apiProvider.api().records(format = format, category = category, gender = gender, dateFrom = dateFrom, dateTo = dateTo, limit = limit)
        }

    suspend fun recordEras(format: String? = null, gender: String? = null, category: String? = null): List<String> =
        apiProvider.api().recordEras(format = format, gender = gender, category = category).eras

    /** Live search is always online; a failure surfaces as an error message. */
    suspend fun search(q: String): SearchResponse = apiProvider.api().search(q, limit = 8)

    suspend fun communityMatches(page: Int = 1): CachedResult<CommunityMatchPage> =
        cached("community_matches_$page") { apiProvider.api().communityMatches(page) }

    suspend fun communityScorecard(id: Int): CachedResult<CommunityScorecard> =
        cached("community_scorecard_$id") { apiProvider.api().communityScorecard(id) }

    // ------------------------------------------------------------ intelligence
    suspend fun intelligenceExamples(): QueryExamples = apiProvider.api().intelligenceExamples()

    suspend fun askIntelligence(question: String): IntelligenceAnswer {
        val answer = apiProvider.api().intelligenceQuery(QueryRequest(question.trim()))
        var items: List<LeaderRow> = emptyList()
        var compare: CompareResponse? = null
        val payload: JsonElement? = answer.data
        if (payload is JsonObject) {
            if (answer.intent == "compare_players") {
                compare = runCatching { json.decodeFromJsonElement<CompareResponse>(payload) }.getOrNull()
            } else {
                val arr = payload["items"] as? kotlinx.serialization.json.JsonArray
                if (arr != null) {
                    items = runCatching { json.decodeFromJsonElement<List<LeaderRow>>(arr) }.getOrDefault(emptyList())
                }
            }
        }
        return IntelligenceAnswer(answer = answer, items = items, compare = compare)
    }

    suspend fun predictChase(target: Int, score: Int, oversCompleted: Double, wicketsLost: Int, oversLimit: Int = 20): ChasePrediction =
        apiProvider.api().predictChase(ChaseRequest(target, score, oversCompleted, wicketsLost, oversLimit))

    // ------------------------------------------------ community scoring writes
    suspend fun createCommunityMatch(body: CommunityMatchCreateRequest): CommunityMatchCreated =
        apiProvider.api().createCommunityMatch(body)

    suspend fun addCommunityEvent(matchId: Int, scorerKey: String, body: CommunityEventRequest): CommunityEventResponse =
        apiProvider.api().addCommunityEvent(matchId, scorerKey, body)

    suspend fun correctCommunityEvent(matchId: Int, eventId: Int, scorerKey: String, body: CommunityCorrectionRequest): CommunityCorrectionResponse =
        apiProvider.api().correctCommunityEvent(matchId, eventId, scorerKey, body)

    suspend fun publishCommunityMatch(matchId: Int, scorerKey: String): CommunityActionResponse =
        apiProvider.api().publishCommunityMatch(matchId, scorerKey)

    suspend fun completeCommunityMatch(matchId: Int, scorerKey: String, winner: String?, resultText: String?): CommunityActionResponse =
        apiProvider.api().completeCommunityMatch(matchId, scorerKey, CommunityCompleteRequest(winner, resultText))

    /** Used by the background sync worker and pull-to-refresh to warm the offline cache. */
    suspend fun prefetchHome() {
        runCatching { coverageSummary() }
        runCatching { freshness(null) }
        runCatching { liveStatus() }
        runCatching { brand() }
        runCatching { matches(category = "international,league", page = 1) }
        val cutoff = System.currentTimeMillis() - AppConfig.CACHE_MAX_AGE_DAYS * 24L * 3600L * 1000L
        runCatching { cache.evictOlderThan(cutoff) }
    }

    suspend fun lastSyncAt(): Long? = cache.lastUpdatedAt()

    // ----------------------------------------------------------- app update
    suspend fun appRelease(): AppRelease = apiProvider.api().appRelease()
}
