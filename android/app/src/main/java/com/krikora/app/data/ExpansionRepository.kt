package com.krikora.app.data

import com.krikora.app.core.db.CacheDao
import com.krikora.app.core.db.CacheEntity
import com.krikora.app.core.network.ApiProvider
import com.krikora.app.core.network.AtlasCountryResponse
import com.krikora.app.core.network.AtlasResponse
import com.krikora.app.core.network.ChallengeHistoryResponse
import com.krikora.app.core.network.ChaseSimRequest
import com.krikora.app.core.network.ChaseSimResponse
import com.krikora.app.core.network.CommunityLeaderboardsResponse
import com.krikora.app.core.network.DailyAnswerRequest
import com.krikora.app.core.network.DailyAnswerResponse
import com.krikora.app.core.network.DailyBriefingResponse
import com.krikora.app.core.network.DailyChallengeResponse
import com.krikora.app.core.network.DeletedResponse
import com.krikora.app.core.network.DiscoveriesResponse
import com.krikora.app.core.network.DnaCompareResponse
import com.krikora.app.core.network.DreamCompareResponse
import com.krikora.app.core.network.DreamTeam
import com.krikora.app.core.network.DreamTeamCreateRequest
import com.krikora.app.core.network.DreamTeamDetailResponse
import com.krikora.app.core.network.DreamTeamListResponse
import com.krikora.app.core.network.EraRequest
import com.krikora.app.core.network.EraResponse
import com.krikora.app.core.network.FavoriteRequest
import com.krikora.app.core.network.FavoritesResponse
import com.krikora.app.core.network.FeedResponse
import com.krikora.app.core.network.GraphNeighborsResponse
import com.krikora.app.core.network.GraphOverviewResponse
import com.krikora.app.core.network.GraphSearchResponse
import com.krikora.app.core.network.InningsDeliveriesResponse
import com.krikora.app.core.network.InningsSearchResponse
import com.krikora.app.core.network.InvestigationDef
import com.krikora.app.core.network.InvestigationRequest
import com.krikora.app.core.network.InvestigationResponse
import com.krikora.app.core.network.KnowledgeAnswerRequest
import com.krikora.app.core.network.KnowledgeAnswerResponse
import com.krikora.app.core.network.KnowledgeChallengesResponse
import com.krikora.app.core.network.KnowledgeEntriesResponse
import com.krikora.app.core.network.KnowledgeFieldResponse
import com.krikora.app.core.network.KnowledgeRulesResponse
import com.krikora.app.core.network.LongestStandingResponse
import com.krikora.app.core.network.MatchSimResponse
import com.krikora.app.core.network.PlayerDnaResponse
import com.krikora.app.core.network.PlayerRivalryResponse
import com.krikora.app.core.network.PredictionLeaderboardResponse
import com.krikora.app.core.network.PredictionStatusResponse
import com.krikora.app.core.network.RecordOptionsResponse
import com.krikora.app.core.network.RecordProgressionResponse
import com.krikora.app.core.network.RecordRarityResponse
import com.krikora.app.core.network.RecordWatchResponse
import com.krikora.app.core.network.RivalryListResponse
import com.krikora.app.core.network.ScenarioSimRequest
import com.krikora.app.core.network.SearchResponse
import com.krikora.app.core.network.SimulationModelResponse
import com.krikora.app.core.network.TeamRivalryResponse
import com.krikora.app.core.network.TournamentRequest
import com.krikora.app.core.network.TournamentResponse
import com.krikora.app.core.network.TurningPointsResponse
import com.krikora.app.core.network.VenueCompareResponse
import com.krikora.app.core.network.VenueSearchResponse
import com.krikora.app.core.network.VenueUniverseResponse
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject

/**
 * Data layer for the expansion features. Reads follow the same rule as
 * [CricketRepository]: API first, then the last saved copy from Room.
 * Simulation and answer writes are never cached because they are user inputs.
 */
class ExpansionRepository(
    private val apiProvider: ApiProvider,
    private val cache: CacheDao,
    private val json: Json,
) {

    private suspend inline fun <reified T> cached(key: String, crossinline fetch: suspend () -> T): CachedResult<T> {
        return try {
            val fresh = fetch()
            val now = System.currentTimeMillis()
            cache.put(CacheEntity(cacheKey = "x_$key", payload = json.encodeToString(fresh), updatedAt = now))
            CachedResult(fresh, fromCache = false, cachedAt = now)
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            val local = cache.get("x_$key") ?: throw e
            CachedResult(json.decodeFromString<T>(local.payload), fromCache = true, cachedAt = local.updatedAt)
        }
    }

    // ------------------------------------------------------------ Name search
    /** Search players, teams, venues and competitions by name. Never cached: names change by query. */
    suspend fun searchNames(q: String, limit: Int = 8): SearchResponse = apiProvider.api().search(q.trim(), limit)

    /** Find stored innings by player or team name. */
    suspend fun inningsSearch(q: String, limit: Int = 12): InningsSearchResponse = apiProvider.api().inningsSearch(q.trim(), limit)

    // ------------------------------------------------------------ Player DNA
    suspend fun dna(playerId: Int, format: String?): CachedResult<PlayerDnaResponse> =
        cached("dna_${playerId}_${format ?: "all"}") { apiProvider.api().playerDna(playerId, format) }

    suspend fun compareDna(ids: List<Int>, format: String?): CachedResult<DnaCompareResponse> =
        cached("dna_cmp_${ids.joinToString("-")}_${format ?: "all"}") {
            apiProvider.api().compareDna(ids.joinToString(","), format)
        }

    // ------------------------------------------------------------ Simulation
    suspend fun simulationModel(format: String): CachedResult<SimulationModelResponse> =
        cached("sim_model_$format") { apiProvider.api().simulationModel(format) }

    suspend fun simulateChase(body: ChaseSimRequest): ChaseSimResponse = apiProvider.api().simulateChase(body)

    suspend fun simulateMatch(body: ScenarioSimRequest): MatchSimResponse = apiProvider.api().simulateMatch(body)

    suspend fun simulateTournament(body: TournamentRequest): TournamentResponse = apiProvider.api().simulateTournament(body)

    suspend fun simulateEra(body: EraRequest): EraResponse = apiProvider.api().simulateEra(body)

    // ------------------------------------------------------------ Rivalries
    suspend fun rivalries(format: String?, limit: Int = 20): CachedResult<RivalryListResponse> =
        cached("rivalries_${format ?: "all"}_$limit") { apiProvider.api().teamRivalries(format, limit) }

    suspend fun teamRivalry(a: Int, b: Int): CachedResult<TeamRivalryResponse> =
        cached("rivalry_${a}_$b") { apiProvider.api().teamRivalry(a, b) }

    suspend fun playerRivalry(batterId: Int, bowlerId: Int, format: String?): PlayerRivalryResponse =
        apiProvider.api().playerRivalry(batterId, bowlerId, format)

    // ------------------------------------------------------ advanced records
    suspend fun recordOptions(): CachedResult<RecordOptionsResponse> =
        cached("rec_options") { apiProvider.api().recordOptions() }

    suspend fun recordProgression(category: String, format: String?): CachedResult<RecordProgressionResponse> =
        cached("rec_prog_${category}_${format ?: "all"}") { apiProvider.api().recordProgression(category, format) }

    suspend fun recordRarity(event: String, format: String?): CachedResult<RecordRarityResponse> =
        cached("rec_rarity_${event}_${format ?: "all"}") { apiProvider.api().recordRarity(event, format) }

    suspend fun longestStanding(format: String?): CachedResult<LongestStandingResponse> =
        cached("rec_longest_${format ?: "all"}") { apiProvider.api().recordLongestStanding(format) }

    suspend fun recordWatch(format: String?): CachedResult<RecordWatchResponse> =
        cached("rec_watch_${format ?: "all"}") { apiProvider.api().recordWatch(format) }

    // ------------------------------------------------------------ Detective
    suspend fun investigations(): List<InvestigationDef> = apiProvider.api().investigations()

    suspend fun investigate(key: String, params: JsonObject): InvestigationResponse =
        apiProvider.api().investigate(InvestigationRequest(key, params))

    suspend fun discoveries(category: String?, format: String?): CachedResult<DiscoveriesResponse> =
        cached("discoveries_${category ?: "all"}_${format ?: "all"}") { apiProvider.api().discoveries(category, format) }

    // ------------------------------------------------------------ Dream XI
    suspend fun dreamTeams(ownerKey: String?, publicOnly: Boolean): CachedResult<DreamTeamListResponse> =
        cached("dream_list_${ownerKey ?: "all"}_$publicOnly") { apiProvider.api().dreamTeams(ownerKey, publicOnly) }

    suspend fun dreamTeam(id: Int): CachedResult<DreamTeamDetailResponse> =
        cached("dream_$id") { apiProvider.api().dreamTeam(id) }

    suspend fun createDreamTeam(body: DreamTeamCreateRequest): DreamTeam = apiProvider.api().createDreamTeam(body)

    suspend fun compareDreamTeams(a: Int, b: Int): DreamCompareResponse = apiProvider.api().compareDreamTeams(a, b)

    suspend fun deleteDreamTeam(id: Int, ownerKey: String): DeletedResponse = apiProvider.api().deleteDreamTeam(id, ownerKey)

    // ------------------------------------------------------------ Knowledge
    suspend fun knowledgeRules(): CachedResult<KnowledgeRulesResponse> = cached("k_rules") { apiProvider.api().knowledgeRules() }

    suspend fun knowledgeField(): CachedResult<KnowledgeFieldResponse> = cached("k_field") { apiProvider.api().knowledgeField() }

    suspend fun knowledgeBowling(): CachedResult<KnowledgeEntriesResponse> = cached("k_bowling") { apiProvider.api().knowledgeBowling() }

    suspend fun knowledgeBatting(): CachedResult<KnowledgeEntriesResponse> = cached("k_batting") { apiProvider.api().knowledgeBatting() }

    suspend fun knowledgeChallenges(topic: String?): CachedResult<KnowledgeChallengesResponse> =
        cached("k_challenges_${topic ?: "all"}") { apiProvider.api().knowledgeChallenges(topic) }

    suspend fun knowledgeAnswer(challengeId: String, answer: String): KnowledgeAnswerResponse =
        apiProvider.api().knowledgeAnswer(KnowledgeAnswerRequest(challengeId, answer))

    // ------------------------------------------------------------ Archaeology
    suspend fun inningsDeliveries(inningsId: Int, overFrom: Int?, overTo: Int?, page: Int): CachedResult<InningsDeliveriesResponse> =
        cached("deliv_${inningsId}_${overFrom}_${overTo}_$page") {
            apiProvider.api().inningsDeliveries(inningsId, overFrom, overTo, page)
        }

    suspend fun inningsTurningPoints(inningsId: Int): CachedResult<TurningPointsResponse> =
        cached("turning_$inningsId") { apiProvider.api().inningsTurningPoints(inningsId) }

    // ------------------------------------------------------------ Venues
    suspend fun venueSearch(q: String): CachedResult<VenueSearchResponse> =
        cached("venue_search_${q.trim().lowercase()}") { apiProvider.api().venueSearch(q.trim()) }

    suspend fun venueUniverse(id: Int): CachedResult<VenueUniverseResponse> = cached("venue_$id") { apiProvider.api().venueUniverse(id) }

    suspend fun compareVenues(ids: List<Int>): VenueCompareResponse = apiProvider.api().compareVenues(ids.joinToString(","))

    // ------------------------------------------------------------ Atlas
    suspend fun atlas(): CachedResult<AtlasResponse> = cached("atlas") { apiProvider.api().atlas() }

    suspend fun atlasCountry(country: String): CachedResult<AtlasCountryResponse> =
        cached("atlas_${country.lowercase()}") { apiProvider.api().atlasCountry(country) }

    // ------------------------------------------------------------ Graph
    suspend fun graphOverview(): CachedResult<GraphOverviewResponse> = cached("graph") { apiProvider.api().graphOverview() }

    suspend fun graphSearch(q: String): GraphSearchResponse = apiProvider.api().graphSearch(q)

    suspend fun graphNeighbors(entityType: String, entityId: Int): CachedResult<GraphNeighborsResponse> =
        cached("graph_${entityType}_$entityId") { apiProvider.api().graphNeighbors(entityType, entityId) }

    // ------------------------------------------------------------ Daily
    suspend fun dailyBriefing(day: String?, format: String?): CachedResult<DailyBriefingResponse> =
        cached("briefing_${day ?: "today"}_${format ?: "all"}") { apiProvider.api().dailyBriefing(day, format) }

    suspend fun dailyChallenge(ownerKey: String): CachedResult<DailyChallengeResponse> =
        cached("challenge_$ownerKey") { apiProvider.api().dailyChallenge(null, ownerKey) }

    suspend fun dailyAnswer(ownerKey: String, day: String?, answer: String): DailyAnswerResponse =
        apiProvider.api().dailyAnswer(DailyAnswerRequest(ownerKey, day, answer))

    suspend fun challengeHistory(ownerKey: String): CachedResult<ChallengeHistoryResponse> =
        cached("challenge_hist_$ownerKey") { apiProvider.api().challengeHistory(ownerKey) }

    suspend fun favorites(ownerKey: String): CachedResult<FavoritesResponse> =
        cached("favorites_$ownerKey") { apiProvider.api().favorites(ownerKey) }

    suspend fun addFavorite(ownerKey: String, entityType: String, entityId: String, label: String): Boolean =
        apiProvider.api().addFavorite(FavoriteRequest(ownerKey, entityType, entityId, label)).created

    suspend fun removeFavorite(ownerKey: String, favoriteId: Int): DeletedResponse =
        apiProvider.api().removeFavorite(favoriteId, ownerKey)

    suspend fun feed(ownerKey: String): CachedResult<FeedResponse> = cached("feed_$ownerKey") { apiProvider.api().favoritesFeed(ownerKey) }

    // ------------------------------------------------------------ Predictions
    suspend fun predictionStatus(): CachedResult<PredictionStatusResponse> = cached("pred_status") { apiProvider.api().predictionStatus() }

    suspend fun predictionLeaderboard(): CachedResult<PredictionLeaderboardResponse> =
        cached("pred_board") { apiProvider.api().predictionLeaderboard() }

    // ------------------------------------------------------------ Community
    suspend fun communityLeaderboards(): CachedResult<CommunityLeaderboardsResponse> =
        cached("community_lb") { apiProvider.api().communityLeaderboards() }
}
