package com.krikora.app.core.network

import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

/** KRIKORA API interface (see docs/API.md). */
interface KrikoraApi {

    @GET("api/v1/config/brand")
    suspend fun brand(): BrandConfig

    @GET("api/v1/health")
    suspend fun health(): Map<String, String>

    @GET("api/v1/app/release")
    suspend fun appRelease(): AppRelease

    @GET("api/v1/live/status")
    suspend fun liveStatus(): LiveStatus

    @GET("api/v1/live/matches")
    suspend fun liveMatches(): LiveMatchesResponse

    @GET("api/v1/live/fixtures")
    suspend fun liveFixtures(@Query("days") days: Int = 7): LiveFixturesResponse

    @GET("api/v1/live/recent")
    suspend fun liveRecent(@Query("days") days: Int = 7): LiveRecentResponse

    @GET("api/v1/live/match/{sourceId}")
    suspend fun liveMatchDetail(@Path("sourceId") sourceId: String): LiveMatchDetailResponse

    @GET("api/v1/coverage/summary")
    suspend fun coverageSummary(): CoverageSummary

    @GET("api/v1/coverage/freshness")
    suspend fun freshness(@Query("format") format: String? = null): Freshness

    @GET("api/v1/matches")
    suspend fun matches(
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("team_id") teamId: Int? = null,
        @Query("competition_id") competitionId: Int? = null,
        @Query("season") season: String? = null,
        @Query("country") country: String? = null,
        @Query("category") category: String? = null,
        @Query("has_result") hasResult: Boolean? = null,
        @Query("sort") sort: String = "date_desc",
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 20,
    ): PageResponse<MatchSummary>

    @GET("api/v1/matches/options")
    suspend fun matchOptions(): MatchOptions

    @GET("api/v1/matches/{id}")
    suspend fun matchDetail(
        @Path("id") id: Int,
        @Query("include_deliveries") includeDeliveries: Boolean = false,
    ): MatchDetail

    @GET("api/v1/players")
    suspend fun players(
        @Query("q") q: String? = null,
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 30,
    ): PageResponse<PlayerListItem>

    @GET("api/v1/players/{id}")
    suspend fun player(@Path("id") id: Int): PlayerProfile

    @GET("api/v1/players/{id}/stats")
    suspend fun playerStats(@Path("id") id: Int, @Query("format") format: String? = null): PlayerStats

    @GET("api/v1/players/compare")
    suspend fun comparePlayers(
        @Query("player_ids") playerIds: String,
        @Query("format") format: String? = null,
        @Query("match_category") matchCategory: String? = null,
        @Query("gender") gender: String? = null,
        @Query("date_from") dateFrom: String? = null,
        @Query("date_to") dateTo: String? = null,
    ): CompareResponse

    @GET("api/v1/teams")
    suspend fun teams(
        @Query("q") q: String? = null,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 30,
    ): PageResponse<TeamListItem>

    @GET("api/v1/teams/{id}")
    suspend fun team(@Path("id") id: Int, @Query("format") format: String? = null): TeamDetail

    @GET("api/v1/competitions")
    suspend fun competitions(
        @Query("q") q: String? = null,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 30,
    ): PageResponse<CompetitionListItem>

    @GET("api/v1/competitions/{id}")
    suspend fun competition(@Path("id") id: Int): CompetitionDetail

    @GET("api/v1/competitions/{id}/seasons/{season}/standings")
    suspend fun standings(@Path("id") id: Int, @Path("season") season: String): Standings

    @GET("api/v1/statistics/leaders")
    suspend fun leaders(
        @Query("category") category: String,
        @Query("metric") metric: String,
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("phase") phase: String? = null,
        @Query("match_category") matchCategory: String? = null,
        @Query("limit") limit: Int = 20,
    ): LeadersResponse

    // ------------------------------------------------------- analysis
    @GET("api/v1/statistics/partnerships")
    suspend fun partnerships(
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("match_category") matchCategory: String? = null,
        @Query("limit") limit: Int = 20,
    ): PartnershipsResponse

    @GET("api/v1/statistics/fall-of-wickets")
    suspend fun fallOfWickets(
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("match_category") matchCategory: String? = null,
        @Query("limit") limit: Int = 10,
    ): FallOfWicketsResponse

    @GET("api/v1/statistics/chase")
    suspend fun chase(
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("match_category") matchCategory: String? = null,
    ): ChaseResponse

    @GET("api/v1/statistics/run-rate")
    suspend fun runRateByOver(
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("match_category") matchCategory: String? = null,
        @Query("max_overs") maxOvers: Int = 20,
    ): RunRateResponse

    @GET("api/v1/statistics/trends")
    suspend fun seasonTrends(
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("match_category") matchCategory: String? = null,
        @Query("limit") limit: Int = 24,
    ): TrendsResponse

    @GET("api/v1/records")
    suspend fun records(
        @Query("format") format: String? = null,
        @Query("category") category: String? = null,
        @Query("gender") gender: String? = null,
        @Query("date_from") dateFrom: String? = null,
        @Query("date_to") dateTo: String? = null,
        @Query("limit") limit: Int = 10,
    ): RecordsResponse

    @GET("api/v1/records/eras")
    suspend fun recordEras(
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
        @Query("category") category: String? = null,
    ): RecordErasResponse

    @GET("api/v1/search")
    suspend fun search(@Query("q") q: String, @Query("limit") limit: Int = 5): SearchResponse

    @GET("api/v1/community/matches")
    suspend fun communityMatches(@Query("page") page: Int = 1, @Query("page_size") pageSize: Int = 20): CommunityMatchPage

    @GET("api/v1/community/matches/{id}/scorecard")
    suspend fun communityScorecard(@Path("id") id: Int): CommunityScorecard

    // ------------------------------------------------ community scoring writes
    @POST("api/v1/community/matches")
    suspend fun createCommunityMatch(@Body body: CommunityMatchCreateRequest): CommunityMatchCreated

    @POST("api/v1/community/matches/{id}/events")
    suspend fun addCommunityEvent(
        @Path("id") id: Int,
        @Header("X-Scorer-Key") scorerKey: String,
        @Body body: CommunityEventRequest,
    ): CommunityEventResponse

    @POST("api/v1/community/matches/{id}/events/{eventId}/correct")
    suspend fun correctCommunityEvent(
        @Path("id") id: Int,
        @Path("eventId") eventId: Int,
        @Header("X-Scorer-Key") scorerKey: String,
        @Body body: CommunityCorrectionRequest,
    ): CommunityCorrectionResponse

    @POST("api/v1/community/matches/{id}/publish")
    suspend fun publishCommunityMatch(
        @Path("id") id: Int,
        @Header("X-Scorer-Key") scorerKey: String,
    ): CommunityActionResponse

    @POST("api/v1/community/matches/{id}/complete")
    suspend fun completeCommunityMatch(
        @Path("id") id: Int,
        @Header("X-Scorer-Key") scorerKey: String,
        @Body body: CommunityCompleteRequest,
    ): CommunityActionResponse

    // ---------------------------------------------------------- intelligence
    @GET("api/v1/intelligence/query/examples")
    suspend fun intelligenceExamples(): QueryExamples

    @POST("api/v1/intelligence/query")
    suspend fun intelligenceQuery(@Body body: QueryRequest): QueryAnswer

    @POST("api/v1/intelligence/predict/chase")
    suspend fun predictChase(@Body body: ChaseRequest): ChasePrediction

    // ------------------------------------------------------------ Player DNA
    @GET("api/v1/players/{id}/dna")
    suspend fun playerDna(@Path("id") id: Int, @Query("format") format: String? = null): PlayerDnaResponse

    @GET("api/v1/players/dna/compare")
    suspend fun compareDna(@Query("player_ids") playerIds: String, @Query("format") format: String? = null): DnaCompareResponse

    // ------------------------------------------------------------- Simulation
    @GET("api/v1/simulations/model")
    suspend fun simulationModel(@Query("format") format: String = "T20"): SimulationModelResponse

    @POST("api/v1/simulations/chase")
    suspend fun simulateChase(@Body body: ChaseSimRequest): ChaseSimResponse

    @POST("api/v1/simulations/match")
    suspend fun simulateMatch(@Body body: ScenarioSimRequest): MatchSimResponse

    @POST("api/v1/simulations/tournament")
    suspend fun simulateTournament(@Body body: TournamentRequest): TournamentResponse

    @POST("api/v1/simulations/era")
    suspend fun simulateEra(@Body body: EraRequest): EraResponse

    // -------------------------------------------------------------- Rivalries
    @GET("api/v1/rivalries/teams")
    suspend fun teamRivalries(@Query("format") format: String? = null, @Query("limit") limit: Int = 20): RivalryListResponse

    @GET("api/v1/rivalries/teams/{a}/{b}")
    suspend fun teamRivalry(@Path("a") a: Int, @Path("b") b: Int): TeamRivalryResponse

    @GET("api/v1/rivalries/players")
    suspend fun playerRivalry(
        @Query("batter_id") batterId: Int,
        @Query("bowler_id") bowlerId: Int,
        @Query("format") format: String? = null,
    ): PlayerRivalryResponse

    // ---------------------------------------------------- advanced records
    @GET("api/v1/records/options")
    suspend fun recordOptions(): RecordOptionsResponse

    @GET("api/v1/records/progression")
    suspend fun recordProgression(
        @Query("category") category: String,
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
    ): RecordProgressionResponse

    @GET("api/v1/records/rarity")
    suspend fun recordRarity(
        @Query("event") event: String,
        @Query("format") format: String? = null,
        @Query("gender") gender: String? = null,
    ): RecordRarityResponse

    @GET("api/v1/records/longest-standing")
    suspend fun recordLongestStanding(@Query("format") format: String? = null, @Query("limit") limit: Int = 15): LongestStandingResponse

    @GET("api/v1/records/watch")
    suspend fun recordWatch(@Query("format") format: String? = null, @Query("limit") limit: Int = 20): RecordWatchResponse

    // --------------------------------------------------------------- Detective
    @GET("api/v1/investigations")
    suspend fun investigations(): List<InvestigationDef>

    @POST("api/v1/investigations/query")
    suspend fun investigate(@Body body: InvestigationRequest): InvestigationResponse

    @GET("api/v1/discoveries")
    suspend fun discoveries(
        @Query("category") category: String? = null,
        @Query("format") format: String? = null,
        @Query("limit") limit: Int = 8,
    ): DiscoveriesResponse

    // --------------------------------------------------------------- Dream XI
    @GET("api/v1/dream-teams")
    suspend fun dreamTeams(
        @Query("owner_key") ownerKey: String? = null,
        @Query("public_only") publicOnly: Boolean = false,
        @Query("limit") limit: Int = 50,
    ): DreamTeamListResponse

    @POST("api/v1/dream-teams")
    suspend fun createDreamTeam(@Body body: DreamTeamCreateRequest): DreamTeam

    @GET("api/v1/dream-teams/{id}")
    suspend fun dreamTeam(@Path("id") id: Int): DreamTeamDetailResponse

    @GET("api/v1/dream-teams/compare")
    suspend fun compareDreamTeams(@Query("team_a") teamA: Int, @Query("team_b") teamB: Int): DreamCompareResponse

    @DELETE("api/v1/dream-teams/{id}")
    suspend fun deleteDreamTeam(@Path("id") id: Int, @Query("owner_key") ownerKey: String): DeletedResponse

    // -------------------------------------------------------------- Knowledge
    @GET("api/v1/knowledge/rules")
    suspend fun knowledgeRules(): KnowledgeRulesResponse

    @GET("api/v1/knowledge/field")
    suspend fun knowledgeField(): KnowledgeFieldResponse

    @GET("api/v1/knowledge/bowling")
    suspend fun knowledgeBowling(): KnowledgeEntriesResponse

    @GET("api/v1/knowledge/batting")
    suspend fun knowledgeBatting(): KnowledgeEntriesResponse

    @GET("api/v1/knowledge/challenges")
    suspend fun knowledgeChallenges(@Query("topic") topic: String? = null): KnowledgeChallengesResponse

    @POST("api/v1/knowledge/challenges/answer")
    suspend fun knowledgeAnswer(@Body body: KnowledgeAnswerRequest): KnowledgeAnswerResponse

    // ------------------------------------------------------------ Archaeology
    @GET("api/v1/innings/search")
    suspend fun inningsSearch(@Query("q") q: String, @Query("limit") limit: Int = 12): InningsSearchResponse

    @GET("api/v1/innings/{id}/deliveries")
    suspend fun inningsDeliveries(
        @Path("id") id: Int,
        @Query("over_from") overFrom: Int? = null,
        @Query("over_to") overTo: Int? = null,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 60,
    ): InningsDeliveriesResponse

    @GET("api/v1/innings/{id}/turning-points")
    suspend fun inningsTurningPoints(@Path("id") id: Int): TurningPointsResponse

    // ---------------------------------------------------------------- Venues
    @GET("api/v1/venues/search")
    suspend fun venueSearch(
        @Query("q") q: String = "",
        @Query("country") country: String? = null,
        @Query("limit") limit: Int = 20,
    ): VenueSearchResponse

    @GET("api/v1/venues/{id}/universe")
    suspend fun venueUniverse(@Path("id") id: Int): VenueUniverseResponse

    @GET("api/v1/venues/compare")
    suspend fun compareVenues(@Query("venue_ids") venueIds: String): VenueCompareResponse

    // ----------------------------------------------------------------- Atlas
    @GET("api/v1/cricket-atlas")
    suspend fun atlas(): AtlasResponse

    @GET("api/v1/cricket-atlas/{country}")
    suspend fun atlasCountry(@Path("country") country: String): AtlasCountryResponse

    // ----------------------------------------------------------------- Graph
    @GET("api/v1/graph")
    suspend fun graphOverview(): GraphOverviewResponse

    @GET("api/v1/graph/search")
    suspend fun graphSearch(@Query("q") q: String, @Query("limit") limit: Int = 10): GraphSearchResponse

    @GET("api/v1/graph/{entityType}/{entityId}")
    suspend fun graphNeighbors(
        @Path("entityType") entityType: String,
        @Path("entityId") entityId: Int,
        @Query("limit") limit: Int = 25,
    ): GraphNeighborsResponse

    // ---------------------------------------------------------- Daily universe
    @GET("api/v1/daily/briefing")
    suspend fun dailyBriefing(@Query("day") day: String? = null, @Query("format") format: String? = null): DailyBriefingResponse

    @GET("api/v1/daily/challenge")
    suspend fun dailyChallenge(@Query("day") day: String? = null, @Query("owner_key") ownerKey: String? = null): DailyChallengeResponse

    @POST("api/v1/daily/challenge/answer")
    suspend fun dailyAnswer(@Body body: DailyAnswerRequest): DailyAnswerResponse

    @GET("api/v1/daily/challenge/history")
    suspend fun challengeHistory(@Query("owner_key") ownerKey: String, @Query("limit") limit: Int = 30): ChallengeHistoryResponse

    @GET("api/v1/favorites")
    suspend fun favorites(@Query("owner_key") ownerKey: String): FavoritesResponse

    @POST("api/v1/favorites")
    suspend fun addFavorite(@Body body: FavoriteRequest): FavoriteCreatedResponse

    @DELETE("api/v1/favorites/{id}")
    suspend fun removeFavorite(@Path("id") id: Int, @Query("owner_key") ownerKey: String): DeletedResponse

    @GET("api/v1/favorites/feed")
    suspend fun favoritesFeed(@Query("owner_key") ownerKey: String): FeedResponse

    // ------------------------------------------------------- Prediction arena
    @GET("api/v1/predictions/status")
    suspend fun predictionStatus(): PredictionStatusResponse

    @GET("api/v1/predictions/leaderboard")
    suspend fun predictionLeaderboard(): PredictionLeaderboardResponse

    // ---------------------------------------------------- community boards
    @GET("api/v1/community/leaderboards")
    suspend fun communityLeaderboards(@Query("limit") limit: Int = 20): CommunityLeaderboardsResponse
}
