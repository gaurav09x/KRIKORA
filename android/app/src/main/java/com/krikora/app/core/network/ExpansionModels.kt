package com.krikora.app.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

/**
 * Models for the expansion features (milestones 1-12). Every field has a default and
 * unknown keys are ignored, so a new backend field never breaks the app.
 */

// ---------------------------------------------------------------- coverage
@Serializable
data class RangeDates(val first: String? = null, val last: String? = null)

@Serializable
data class ExpansionSource(
    val slug: String? = null,
    val name: String? = null,
    val license: String? = null,
    val status: String? = null,
)

@Serializable
data class ExpansionCoverage(
    @SerialName("record_type") val recordType: String? = null,
    @SerialName("date_range") val dateRange: RangeDates? = null,
    @SerialName("matches_in_scope") val matchesInScope: Int? = null,
    val sources: List<ExpansionSource> = emptyList(),
    @SerialName("generated_at") val generatedAt: String? = null,
    @SerialName("engine_version") val engineVersion: String? = null,
    @SerialName("metric_version") val metricVersion: String? = null,
    @SerialName("sample_size") val sampleSize: Int? = null,
    @SerialName("ball_by_ball_only") val ballByBallOnly: Boolean? = null,
    val note: String? = null,
)

// ---------------------------------------------------------------- Player DNA
@Serializable
data class DnaDimension(val dimension: String = "", val value: Double = 0.0, val scale: Double = 100.0)

@Serializable
data class DnaAxes(
    val dimensions: List<DnaDimension> = emptyList(),
    @SerialName("scale_note") val scaleNote: String? = null,
    val anchors: Map<String, List<Double>> = emptyMap(),
)

@Serializable
data class DnaCareer(
    val batting: BattingTotals = BattingTotals(),
    val bowling: BowlingTotals = BowlingTotals(),
)

@Serializable
data class SituationSplit(
    val situation: String = "",
    val innings: Int = 0,
    val runs: Int = 0,
    @SerialName("balls_faced") val ballsFaced: Int = 0,
    @SerialName("not_outs") val notOuts: Int = 0,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    @SerialName("high_score") val highScore: Int? = null,
)

@Serializable
data class SituationsBlock(
    val splits: List<SituationSplit> = emptyList(),
    val definitions: Map<String, String> = emptyMap(),
    @SerialName("mean_match_total_in_scope") val meanMatchTotal: Double? = null,
)

@Serializable
data class ConsistencyBlock(
    val innings: Int = 0,
    val mean: Double? = null,
    val median: Double? = null,
    @SerialName("std_dev") val stdDev: Double? = null,
    @SerialName("scores_30_plus") val scores30Plus: Int = 0,
    @SerialName("scores_below_10") val scoresBelow10: Int = 0,
    @SerialName("share_30_plus") val share30Plus: Double? = null,
    @SerialName("share_below_10") val shareBelow10: Double? = null,
    val note: String? = null,
)

@Serializable
data class PhaseBattingRow(
    val format: String = "",
    val phase: String = "",
    val runs: Int = 0,
    @SerialName("balls_faced") val ballsFaced: Int = 0,
    @SerialName("strike_rate") val strikeRate: Double? = null,
)

@Serializable
data class PhaseBowlingRow(
    val format: String = "",
    val phase: String = "",
    val balls: Int = 0,
    val overs: String = "0.0",
    @SerialName("runs_conceded") val runsConceded: Int = 0,
    val wickets: Int = 0,
    val economy: Double? = null,
    val average: Double? = null,
)

@Serializable
data class DnaSplitRow(
    val name: String = "",
    val innings: Int = 0,
    val runs: Int = 0,
    @SerialName("balls_faced") val ballsFaced: Int = 0,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    @SerialName("high_score") val highScore: Int? = null,
    val fifties: Int = 0,
    val hundreds: Int = 0,
)

@Serializable
data class YearRow(
    val year: Int = 0,
    @SerialName("batting_innings") val battingInnings: Int = 0,
    val runs: Int = 0,
    @SerialName("balls_faced") val ballsFaced: Int = 0,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    @SerialName("high_score") val highScore: Int? = null,
    @SerialName("bowling_innings") val bowlingInnings: Int = 0,
    val wickets: Int = 0,
    val economy: Double? = null,
)

@Serializable
data class BestInnings(
    val runs: Int = 0,
    @SerialName("not_out") val notOut: Boolean = false,
    val date: String? = null,
    @SerialName("match_id") val matchId: Int? = null,
)

@Serializable
data class DnaTimelineBlock(
    val years: List<YearRow> = emptyList(),
    val debut: String? = null,
    @SerialName("last_appearance") val lastAppearance: String? = null,
    @SerialName("career_best_innings") val careerBestInnings: BestInnings? = null,
)

@Serializable
data class StyleMatchupRow(
    @SerialName("bowling_style") val bowlingStyle: String = "",
    val deliveries: Int = 0,
    @SerialName("balls_faced") val ballsFaced: Int = 0,
    val runs: Int = 0,
    @SerialName("bowlers_faced") val bowlersFaced: Int = 0,
    @SerialName("strike_rate") val strikeRate: Double? = null,
)

@Serializable
data class StyleMatchupsBlock(
    val styles: List<StyleMatchupRow> = emptyList(),
    @SerialName("coverage_note") val coverageNote: String? = null,
    @SerialName("minimum_balls") val minimumBalls: Int = 0,
)

@Serializable
data class MetricDefinition(
    val unit: String = "",
    val definition: String = "",
    @SerialName("minimum_sample") val minimumSample: Int? = null,
)

@Serializable
data class PlayerDnaResponse(
    val player: PlayerProfile? = null,
    val format: String? = null,
    @SerialName("record_type") val recordType: String? = null,
    val career: DnaCareer = DnaCareer(),
    val dna: DnaAxes = DnaAxes(),
    val situations: SituationsBlock = SituationsBlock(),
    val consistency: ConsistencyBlock = ConsistencyBlock(),
    @SerialName("phase_batting") val phaseBatting: List<PhaseBattingRow> = emptyList(),
    @SerialName("phase_bowling") val phaseBowling: List<PhaseBowlingRow> = emptyList(),
    @SerialName("by_venue") val byVenue: List<DnaSplitRow> = emptyList(),
    @SerialName("by_opponent") val byOpponent: List<DnaSplitRow> = emptyList(),
    @SerialName("by_year") val byYear: List<YearRow> = emptyList(),
    val timeline: DnaTimelineBlock = DnaTimelineBlock(),
    @SerialName("style_matchups") val styleMatchups: StyleMatchupsBlock = StyleMatchupsBlock(),
    @SerialName("metric_definitions") val metricDefinitions: Map<String, MetricDefinition> = emptyMap(),
    val coverage: ExpansionCoverage? = null,
    @SerialName("minimum_sample_note") val minimumSampleNote: Map<String, Int> = emptyMap(),
)

@Serializable
data class DnaComparePlayer(
    val player: PlayerProfile? = null,
    val career: DnaCareer = DnaCareer(),
    val dna: List<DnaDimension> = emptyList(),
    val consistency: ConsistencyBlock = ConsistencyBlock(),
    val situations: List<SituationSplit> = emptyList(),
)

@Serializable
data class DnaCompareResponse(
    val format: String? = null,
    @SerialName("record_type") val recordType: String? = null,
    val players: List<DnaComparePlayer> = emptyList(),
    val note: String? = null,
    val coverage: ExpansionCoverage? = null,
)

// ---------------------------------------------------------------- Simulation
@Serializable
data class RunProbability(val runs: Int = 0, val probability: Double = 0.0)

@Serializable
data class BallModel(
    val format: String = "",
    @SerialName("formats_included") val formatsIncluded: List<String> = emptyList(),
    val deliveries: Int = 0,
    @SerialName("legal_balls") val legalBalls: Int = 0,
    @SerialName("total_runs") val totalRuns: Int = 0,
    @SerialName("wicket_probability_per_legal_ball") val wicketProbabilityPerLegalBall: Double = 0.0,
    @SerialName("run_distribution") val runDistribution: List<RunProbability> = emptyList(),
    @SerialName("mean_runs_per_legal_ball") val meanRunsPerLegalBall: Double = 0.0,
    @SerialName("model_version") val modelVersion: String? = null,
)

@Serializable
data class BaselineBucket(
    val bucket: String = "",
    val chases: Int = 0,
    val wins: Int = 0,
    @SerialName("success_rate") val successRate: Double? = null,
)

@Serializable
data class ChaseBaseline(
    val format: String = "",
    val chases: Int = 0,
    val wins: Int = 0,
    @SerialName("overall_success_rate") val overallSuccessRate: Double? = null,
    val buckets: List<BaselineBucket> = emptyList(),
    val definition: String? = null,
)

@Serializable
data class SimulationModelResponse(
    val format: String = "",
    @SerialName("ball_model") val ballModel: BallModel = BallModel(),
    @SerialName("chase_baseline") val chaseBaseline: ChaseBaseline = ChaseBaseline(),
    @SerialName("record_type") val recordType: String? = null,
)

@Serializable
data class ChaseSimRequest(
    val target: Int,
    val score: Int,
    @SerialName("wickets_lost") val wicketsLost: Int,
    @SerialName("overs_completed") val oversCompleted: Double,
    @SerialName("overs_limit") val oversLimit: Int = 20,
    val format: String = "T20",
    val trials: Int = 5000,
)

@Serializable
data class ScenarioSimRequest(
    val score: Int,
    @SerialName("wickets_lost") val wicketsLost: Int,
    @SerialName("overs_completed") val oversCompleted: Double,
    @SerialName("overs_limit") val oversLimit: Int = 20,
    val format: String = "T20",
    val trials: Int = 3000,
)

@Serializable
data class SimInputs(
    val target: Int? = null,
    val score: Int = 0,
    @SerialName("wickets_lost") val wicketsLost: Int = 0,
    @SerialName("overs_completed") val oversCompleted: Double = 0.0,
    @SerialName("overs_limit") val oversLimit: Int = 0,
)

@Serializable
data class SimState(
    @SerialName("runs_needed") val runsNeeded: Int = 0,
    @SerialName("balls_left") val ballsLeft: Int = 0,
    @SerialName("wickets_left") val wicketsLeft: Int = 0,
    @SerialName("required_run_rate") val requiredRunRate: Double? = null,
    @SerialName("current_run_rate") val currentRunRate: Double? = null,
    val difficulty: String? = null,
)

@Serializable
data class ScoringRequirements(
    @SerialName("fours_if_all_runs_from_fours") val foursIfAllRunsFromFours: Int = 0,
    @SerialName("sixes_if_all_runs_from_sixes") val sixesIfAllRunsFromSixes: Int = 0,
    @SerialName("runs_per_over_required") val runsPerOverRequired: Double? = null,
    @SerialName("balls_per_boundary_if_two_per_over") val ballsPerBoundaryIfTwoPerOver: Int = 0,
)

@Serializable
data class SimOutcome(
    val trials: Int = 0,
    val wins: Int = 0,
    @SerialName("win_probability") val winProbability: Double? = null,
    @SerialName("ci95_low") val ci95Low: Double? = null,
    @SerialName("ci95_high") val ci95High: Double? = null,
    @SerialName("random_seed") val randomSeed: Long? = null,
)

@Serializable
data class HistoricalBaseline(
    val bucket: String? = null,
    @SerialName("overall_success_rate") val overallSuccessRate: Double? = null,
    @SerialName("chases_in_scope") val chasesInScope: Int = 0,
    val definition: String? = null,
)

@Serializable
data class SimModelInfo(
    val name: String = "",
    val version: String = "",
    @SerialName("ball_model") val ballModel: BallModel? = null,
    val assumptions: List<String> = emptyList(),
    val limitations: List<String> = emptyList(),
)

@Serializable
data class ChaseSimResponse(
    @SerialName("record_type") val recordType: String? = null,
    val format: String = "",
    val inputs: SimInputs = SimInputs(),
    val state: SimState = SimState(),
    @SerialName("scoring_requirements") val scoringRequirements: ScoringRequirements = ScoringRequirements(),
    val simulation: SimOutcome = SimOutcome(),
    @SerialName("historical_baseline") val historicalBaseline: HistoricalBaseline = HistoricalBaseline(),
    val model: SimModelInfo = SimModelInfo(),
    @SerialName("generated_at") val generatedAt: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class Projection(
    val trials: Int = 0,
    val median: Int = 0,
    val p10: Int = 0,
    val p25: Int = 0,
    val p75: Int = 0,
    val p90: Int = 0,
    @SerialName("current_run_rate") val currentRunRate: Double? = null,
    @SerialName("expected_run_rate_remaining") val expectedRunRateRemaining: Double? = null,
)

@Serializable
data class ScenarioBranch(
    val scenario: String = "",
    val note: String = "",
    @SerialName("projected_total") val projectedTotal: Int = 0,
)

@Serializable
data class MatchSimResponse(
    @SerialName("record_type") val recordType: String? = null,
    val format: String = "",
    val inputs: SimInputs = SimInputs(),
    val projection: Projection = Projection(),
    @SerialName("scenario_tree") val scenarioTree: List<ScenarioBranch> = emptyList(),
    val model: SimModelInfo = SimModelInfo(),
    @SerialName("generated_at") val generatedAt: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class TournamentPlayed(val team: String = "", val points: Int = 0, val nrr: Double = 0.0)

@Serializable
data class TournamentFixture(val home: String = "", val away: String = "")

@Serializable
data class TournamentRequest(
    val teams: List<String>,
    val played: List<TournamentPlayed> = emptyList(),
    val remaining: List<TournamentFixture> = emptyList(),
    @SerialName("points_win") val pointsWin: Int = 2,
    @SerialName("points_tie") val pointsTie: Int = 1,
    val qualify: Int = 2,
    val trials: Int = 2000,
)

@Serializable
data class TournamentRules(
    @SerialName("points_win") val pointsWin: Int = 0,
    @SerialName("points_tie") val pointsTie: Int = 0,
    val qualify: Int = 0,
    @SerialName("tie_break") val tieBreak: String? = null,
)

@Serializable
data class QualificationRow(val team: String = "", val percent: Double = 0.0)

@Serializable
data class TournamentResponse(
    @SerialName("record_type") val recordType: String? = null,
    val teams: List<String> = emptyList(),
    val trials: Int = 0,
    val rules: TournamentRules = TournamentRules(),
    @SerialName("qualification_probability") val qualificationProbability: List<QualificationRow> = emptyList(),
    val assumptions: List<String> = emptyList(),
    val model: SimModelInfo = SimModelInfo(),
    @SerialName("generated_at") val generatedAt: String? = null,
)

@Serializable
data class EraTotalsBatting(
    val innings: Int = 0,
    val runs: Int = 0,
    val balls: Int = 0,
    @SerialName("not_outs") val notOuts: Int = 0,
    val hundreds: Int = 0,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
)

@Serializable
data class EraTotalsBowling(
    val innings: Int = 0,
    val balls: Int = 0,
    @SerialName("runs_conceded") val runsConceded: Int = 0,
    val wickets: Int = 0,
    val economy: Double? = null,
    val average: Double? = null,
)

@Serializable
data class EraPlayer(
    @SerialName("player_id") val playerId: Int = 0,
    val name: String? = null,
    val batting: BattingTotals = BattingTotals(),
    val bowling: BowlingTotals = BowlingTotals(),
)

@Serializable
data class EraSide(
    val players: List<EraPlayer> = emptyList(),
    val batting: EraTotalsBatting = EraTotalsBatting(),
    val bowling: EraTotalsBowling = EraTotalsBowling(),
)

@Serializable
data class EraRequest(
    @SerialName("players_a") val playersA: List<Int>,
    @SerialName("players_b") val playersB: List<Int>,
    @SerialName("label_a") val labelA: String = "Selection A",
    @SerialName("label_b") val labelB: String = "Selection B",
)

@Serializable
data class EraResponse(
    @SerialName("record_type") val recordType: String? = null,
    @SerialName("label_a") val labelA: String = "",
    @SerialName("label_b") val labelB: String = "",
    val a: EraSide = EraSide(),
    val b: EraSide = EraSide(),
    val note: String? = null,
    @SerialName("generated_at") val generatedAt: String? = null,
)

// ---------------------------------------------------------------- Rivalries
@Serializable
data class RivalryPair(
    @SerialName("team_a") val teamA: NamedRef? = null,
    @SerialName("team_b") val teamB: NamedRef? = null,
    val matches: Int = 0,
)

@Serializable
data class RivalryListResponse(
    @SerialName("record_type") val recordType: String? = null,
    val rivalries: List<RivalryPair> = emptyList(),
    @SerialName("minimum_matches") val minimumMatches: Int = 0,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class RivalryFormat(
    val format: String = "",
    val matches: Int = 0,
    @SerialName("a_wins") val aWins: Int = 0,
    @SerialName("b_wins") val bWins: Int = 0,
    val ties: Int = 0,
    val draws: Int = 0,
    @SerialName("no_results") val noResults: Int = 0,
)

@Serializable
data class RivalryVenue(
    @SerialName("venue_id") val venueId: Int = 0,
    @SerialName("venue_name") val venueName: String? = null,
    val matches: Int = 0,
    @SerialName("a_wins") val aWins: Int = 0,
    @SerialName("b_wins") val bWins: Int = 0,
)

@Serializable
data class RivalryMatch(
    @SerialName("match_id") val matchId: Int = 0,
    val date: String? = null,
    val format: String? = null,
    val season: String? = null,
    @SerialName("venue_id") val venueId: Int? = null,
    @SerialName("winner_team_id") val winnerTeamId: Int? = null,
    @SerialName("outcome_text") val outcomeText: String? = null,
    @SerialName("competition_id") val competitionId: Int? = null,
)

@Serializable
data class TeamTotalsSide(
    val innings: Int = 0,
    val runs: Int = 0,
    val highest: Int = 0,
    val lowest: Int = 0,
    @SerialName("average_runs") val averageRuns: Double? = null,
    @SerialName("run_rate") val runRate: Double? = null,
)

@Serializable
data class RivalryTeamTotals(val a: TeamTotalsSide = TeamTotalsSide(), val b: TeamTotalsSide = TeamTotalsSide())

@Serializable
data class RivalryLeaders(
    @SerialName("a_batting") val aBatting: List<LeaderRow> = emptyList(),
    @SerialName("b_batting") val bBatting: List<LeaderRow> = emptyList(),
    @SerialName("a_bowling") val aBowling: List<LeaderRow> = emptyList(),
    @SerialName("b_bowling") val bBowling: List<LeaderRow> = emptyList(),
)

@Serializable
data class RivalryTeam(
    val id: Int = 0,
    val name: String = "",
    val country: String? = null,
)

@Serializable
data class TeamRivalryResponse(
    @SerialName("team_a") val teamA: RivalryTeam = RivalryTeam(),
    @SerialName("team_b") val teamB: RivalryTeam = RivalryTeam(),
    @SerialName("total_matches") val totalMatches: Int = 0,
    @SerialName("record_type") val recordType: String? = null,
    @SerialName("by_format") val byFormat: List<RivalryFormat> = emptyList(),
    @SerialName("by_venue") val byVenue: List<RivalryVenue> = emptyList(),
    val timeline: List<RivalryMatch> = emptyList(),
    @SerialName("team_totals") val teamTotals: RivalryTeamTotals = RivalryTeamTotals(),
    val leaders: RivalryLeaders = RivalryLeaders(),
    val note: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class PlayerMatchupTotals(
    val balls: Int = 0,
    val runs: Int = 0,
    val dismissals: Int = 0,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    val average: Double? = null,
    @SerialName("dot_percentage") val dotPercentage: Double? = null,
)

@Serializable
data class PlayerMatchupFormat(
    val format: String = "",
    val balls: Int = 0,
    val runs: Int = 0,
    val dismissals: Int = 0,
    @SerialName("strike_rate") val strikeRate: Double? = null,
)

@Serializable
data class PlayerRivalryResponse(
    @SerialName("record_type") val recordType: String? = null,
    val batter: NamedRef? = null,
    val bowler: NamedRef? = null,
    @SerialName("format_filter") val formatFilter: String? = null,
    val totals: PlayerMatchupTotals = PlayerMatchupTotals(),
    @SerialName("by_format") val byFormat: List<PlayerMatchupFormat> = emptyList(),
    @SerialName("sufficient_sample") val sufficientSample: Boolean = false,
    val note: String? = null,
    val coverage: ExpansionCoverage? = null,
)

// ---------------------------------------------------------------- Records
@Serializable
data class RecordOptionsResponse(
    @SerialName("progression_categories") val progressionCategories: List<String> = emptyList(),
    @SerialName("rarity_events") val rarityEvents: List<String> = emptyList(),
    val note: String? = null,
)

@Serializable
data class ProgressionChange(
    val value: String? = null,
    val date: String? = null,
    @SerialName("match_id") val matchId: Int? = null,
    @SerialName("entity_id") val entityId: Int? = null,
    @SerialName("entity_name") val entityName: String? = null,
    @SerialName("previous_value") val previousValue: String? = null,
)

@Serializable
data class RecordProgressionResponse(
    val category: String = "",
    val label: String = "",
    val description: String? = null,
    @SerialName("record_type") val recordType: String? = null,
    val changes: List<ProgressionChange> = emptyList(),
    @SerialName("total_changes") val totalChanges: Int = 0,
    val current: ProgressionChange? = null,
    @SerialName("entity_type") val entityType: String? = null,
    val note: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class RarityScope(val format: String? = null, val gender: String? = null)

@Serializable
data class RecordRarityResponse(
    val event: String = "",
    val label: String = "",
    @SerialName("record_type") val recordType: String? = null,
    val scope: RarityScope = RarityScope(),
    val occurrences: Int = 0,
    val players: Int = 0,
    @SerialName("qualifying_matches") val qualifyingMatches: Int = 0,
    @SerialName("qualifying_innings") val qualifyingInnings: Int = 0,
    @SerialName("per_100_innings") val per100Innings: Double? = null,
    @SerialName("qualifying_sample_adequate") val qualifyingSampleAdequate: Boolean = false,
    val note: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class LongestStandingRecord(
    val record: String = "",
    val label: String = "",
    val value: Int = 0,
    @SerialName("entity_name") val entityName: String = "",
    @SerialName("entity_id") val entityId: Int = 0,
    @SerialName("set_on") val setOn: String? = null,
    @SerialName("match_id") val matchId: Int? = null,
    @SerialName("years_standing") val yearsStanding: Double? = null,
)

@Serializable
data class LongestStandingResponse(
    @SerialName("record_type") val recordType: String? = null,
    val format: String? = null,
    val records: List<LongestStandingRecord> = emptyList(),
    val note: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class WatchRow(
    @SerialName("player_id") val playerId: Int = 0,
    @SerialName("player_name") val playerName: String = "",
    val metric: String = "",
    val current: Int = 0,
    val milestone: Int = 0,
    val remaining: Int = 0,
    val innings: Int = 0,
    val status: String = "",
    @SerialName("recent_runs_per_innings") val recentRunsPerInnings: Double? = null,
    @SerialName("estimated_innings_to_milestone") val estimatedInningsToMilestone: Double? = null,
    val note: String? = null,
)

@Serializable
data class MilestonesUsed(val runs: List<Int> = emptyList(), val wickets: List<Int> = emptyList())

@Serializable
data class RecordWatchResponse(
    @SerialName("record_type") val recordType: String? = null,
    val format: String? = null,
    val watch: List<WatchRow> = emptyList(),
    @SerialName("projection_method") val projectionMethod: String? = null,
    @SerialName("milestones_used") val milestonesUsed: MilestonesUsed = MilestonesUsed(),
    val coverage: ExpansionCoverage? = null,
)

// ---------------------------------------------------------------- Detective
@Serializable
data class InvestigationDef(
    val key: String = "",
    val label: String = "",
    val params: List<String> = emptyList(),
    @SerialName("needs_ball_by_ball") val needsBallByBall: Boolean = false,
)

@Serializable
data class InvestigationRequest(val key: String, val params: JsonObject)

@Serializable
data class InvestigationRow(
    val rank: Int? = null,
    @SerialName("player_id") val playerId: Int? = null,
    @SerialName("player_name") val playerName: String? = null,
    @SerialName("team_id") val teamId: Int? = null,
    @SerialName("team_name") val teamName: String? = null,
    val innings: Int? = null,
    val runs: Int? = null,
    val balls: Int? = null,
    @SerialName("balls_faced") val ballsFaced: Int? = null,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    val wickets: Int? = null,
    val economy: Double? = null,
    val matches: Int? = null,
    @SerialName("successful_chases") val successfulChases: Int? = null,
    val chases: Int? = null,
    @SerialName("win_percentage") val winPercentage: Double? = null,
    val wins: Int? = null,
    val value: JsonElement? = null,
)

@Serializable
data class InvestigationResponse(
    val answer: String? = null,
    val rows: List<JsonObject> = emptyList(),
    @SerialName("sample_size") val sampleSize: Int? = null,
    @SerialName("minimum_balls_per_row") val minimumBallsPerRow: Int? = null,
    val limitations: List<String> = emptyList(),
    val coverage: ExpansionCoverage? = null,
    val method: String? = null,
    @SerialName("question_key") val questionKey: String? = null,
    val question: String? = null,
    @SerialName("record_type") val recordType: String? = null,
    @SerialName("relevant_matches") val relevantMatches: List<JsonObject> = emptyList(),
)

// ---------------------------------------------------------------- Anomaly hunter
@Serializable
data class DiscoveryEntity(val type: String = "", val id: Int = 0, val name: String = "")

@Serializable
data class DiscoveryBaseline(val format: String? = null, val scope: String? = null)

@Serializable
data class Discovery(
    @SerialName("discovery_type") val discoveryType: String = "",
    val title: String = "",
    val explanation: String = "",
    val entity: DiscoveryEntity = DiscoveryEntity(),
    @SerialName("supporting_records") val supportingRecords: JsonObject = JsonObject(emptyMap()),
    val statistics: JsonObject = JsonObject(emptyMap()),
    @SerialName("sample_size") val sampleSize: Int? = null,
    val baseline: DiscoveryBaseline = DiscoveryBaseline(),
    @SerialName("match_id") val matchId: Int? = null,
    val date: String? = null,
    val category: String? = null,
    val method: String? = null,
    val version: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class DiscoveriesResponse(
    @SerialName("record_type") val recordType: String? = null,
    val format: String? = null,
    val category: String? = null,
    @SerialName("available_categories") val availableCategories: List<String> = emptyList(),
    val discoveries: List<Discovery> = emptyList(),
    @SerialName("methodology_note") val methodologyNote: String? = null,
    val coverage: ExpansionCoverage? = null,
)

// ---------------------------------------------------------------- Dream XI
@Serializable
data class DreamPlayerRef(
    @SerialName("player_id") val playerId: Int = 0,
    val role: String = "",
    @SerialName("bowling_type") val bowlingType: String = "unknown",
    val slot: Int = 0,
)

@Serializable
data class DreamTeam(
    val id: Int = 0,
    val name: String = "",
    @SerialName("owner_key") val ownerKey: String = "",
    val format: String? = null,
    @SerialName("era_from") val eraFrom: Int? = null,
    @SerialName("era_to") val eraTo: Int? = null,
    @SerialName("country_filter") val countryFilter: String? = null,
    @SerialName("is_public") val isPublic: Boolean = false,
    @SerialName("captain_player_id") val captainPlayerId: Int? = null,
    @SerialName("vice_captain_player_id") val viceCaptainPlayerId: Int? = null,
    val players: List<DreamPlayerRef> = emptyList(),
)

@Serializable
data class DreamTeamListResponse(
    val total: Int = 0,
    val limit: Int = 0,
    val offset: Int = 0,
    val teams: List<DreamTeam> = emptyList(),
    @SerialName("record_type") val recordType: String? = null,
)

@Serializable
data class DreamBalanceRules(
    @SerialName("min_batters_or_allrounders") val minBattersOrAllrounders: Int = 0,
    @SerialName("min_bowlers_or_allrounders") val minBowlersOrAllrounders: Int = 0,
    @SerialName("min_wickeepers") val minWickeepers: Int = 0,
    @SerialName("min_allrounders") val minAllrounders: Int = 0,
    @SerialName("spin_required") val spinRequired: Boolean = false,
)

@Serializable
data class DreamEvaluation(
    @SerialName("player_count") val playerCount: Int = 0,
    @SerialName("role_breakdown") val roleBreakdown: Map<String, Int> = emptyMap(),
    @SerialName("bowling_types") val bowlingTypes: Map<String, Int> = emptyMap(),
    val strengths: List<String> = emptyList(),
    val gaps: List<String> = emptyList(),
    @SerialName("balance_rules") val balanceRules: DreamBalanceRules = DreamBalanceRules(),
    @SerialName("rules_note") val rulesNote: String? = null,
)

@Serializable
data class DreamStatSummary(
    @SerialName("career_runs_in_scope") val careerRunsInScope: Int = 0,
    @SerialName("career_wickets_in_scope") val careerWicketsInScope: Int = 0,
    val format: String? = null,
    val note: String? = null,
)

@Serializable
data class DreamRosterRow(
    @SerialName("player_id") val playerId: Int = 0,
    @SerialName("player_name") val playerName: String = "",
    val role: String = "",
    @SerialName("bowling_type") val bowlingType: String = "",
    val slot: Int = 0,
    val captain: Boolean = false,
    val viceCaptain: Boolean = false,
    val batting: BattingTotals = BattingTotals(),
    val bowling: BowlingTotals = BowlingTotals(),
)

@Serializable
data class DreamTeamDetailResponse(
    val team: DreamTeam = DreamTeam(),
    @SerialName("record_type") val recordType: String? = null,
    val evaluation: DreamEvaluation = DreamEvaluation(),
    @SerialName("statistical_summary") val statisticalSummary: DreamStatSummary = DreamStatSummary(),
    val roster: List<DreamRosterRow> = emptyList(),
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class DreamTeamCreateRequest(
    val name: String,
    @SerialName("owner_key") val ownerKey: String = "local",
    val format: String? = null,
    @SerialName("era_from") val eraFrom: Int? = null,
    @SerialName("era_to") val eraTo: Int? = null,
    @SerialName("country_filter") val countryFilter: String? = null,
    val players: List<DreamPlayerRef> = emptyList(),
)

@Serializable
data class DreamCompareSide(
    val id: Int = 0,
    val name: String = "",
    val format: String? = null,
    val roles: Map<String, Int> = emptyMap(),
    @SerialName("bowling_types") val bowlingTypes: Map<String, Int> = emptyMap(),
    val strengths: List<String> = emptyList(),
    val gaps: List<String> = emptyList(),
    @SerialName("career_runs") val careerRuns: Int = 0,
    @SerialName("career_wickets") val careerWickets: Int = 0,
    val players: List<List<JsonElement>> = emptyList(),
)

@Serializable
data class DreamCompareResponse(
    @SerialName("record_type") val recordType: String? = null,
    @SerialName("team_a") val teamA: DreamCompareSide = DreamCompareSide(),
    @SerialName("team_b") val teamB: DreamCompareSide = DreamCompareSide(),
    @SerialName("shared_players") val sharedPlayers: List<JsonElement> = emptyList(),
    val note: String? = null,
)

// ---------------------------------------------------------------- Knowledge
@Serializable
data class RuleSection(
    val slug: String = "",
    val title: String = "",
    val summary: String = "",
    @SerialName("key_points") val keyPoints: List<String> = emptyList(),
    val reference: String? = null,
)

@Serializable
data class RuleReference(val title: String = "", val url: String = "")

@Serializable
data class KnowledgeRulesResponse(
    val sections: List<RuleSection> = emptyList(),
    val references: List<RuleReference> = emptyList(),
    val note: String? = null,
)

@Serializable
data class FieldPosition(
    val name: String = "",
    val abbr: String = "",
    val x: Int = 0,
    val y: Int = 0,
    val side: String? = null,
    val zone: String? = null,
    val description: String? = null,
)

@Serializable
data class FieldZone(val zone: String = "", val label: String = "", val description: String? = null)

@Serializable
data class KnowledgeFieldResponse(
    val positions: List<FieldPosition> = emptyList(),
    val zones: List<FieldZone> = emptyList(),
    @SerialName("coordinate_note") val coordinateNote: String? = null,
)

@Serializable
data class KnowledgeEntry(
    val slug: String = "",
    val title: String = "",
    val category: String? = null,
    val summary: String? = null,
    val mechanics: String? = null,
    val tactics: List<String> = emptyList(),
    @SerialName("key_points") val keyPoints: List<String> = emptyList(),
)

@Serializable
data class KnowledgeEntriesResponse(val entries: List<KnowledgeEntry> = emptyList(), val note: String? = null)

@Serializable
data class KnowledgeChallenge(
    val id: String = "",
    val topic: String = "",
    val type: String = "",
    val difficulty: String = "",
    val question: String = "",
    val options: List<String> = emptyList(),
    val explanation: String? = null,
)

@Serializable
data class KnowledgeChallengesResponse(
    val challenges: List<KnowledgeChallenge> = emptyList(),
    val count: Int = 0,
    val note: String? = null,
)

@Serializable
data class KnowledgeAnswerRequest(
    @SerialName("challenge_id") val challengeId: String,
    val answer: String,
)

@Serializable
data class KnowledgeAnswerResponse(
    val found: Boolean = false,
    @SerialName("challenge_id") val challengeId: String? = null,
    val correct: Boolean = false,
    @SerialName("correct_answer") val correctAnswer: String? = null,
    val explanation: String? = null,
    val topic: String? = null,
)

// ---------------------------------------------------------------- Archaeology
@Serializable
data class DeliveryExtras(
    val wides: Int = 0,
    val noballs: Int = 0,
    val byes: Int = 0,
    val legbyes: Int = 0,
    val penalty: Int = 0,
)

@Serializable
data class DeliveryWicket(val kind: String? = null, @SerialName("player_out") val playerOut: String? = null)

@Serializable
data class BallRow(
    val over: Int = 0,
    @SerialName("over_index") val overIndex: Int = 0,
    val ball: Int = 0,
    val batter: String = "",
    val bowler: String = "",
    @SerialName("runs_off_bat") val runsOffBat: Int = 0,
    val extras: DeliveryExtras = DeliveryExtras(),
    @SerialName("total_runs") val totalRuns: Int = 0,
    @SerialName("is_legal") val isLegal: Boolean = true,
    val wicket: DeliveryWicket? = null,
)

@Serializable
data class InningsScore(val totalRuns: Int = 0, val totalWickets: Int = 0, val overs: String = "0.0")

@Serializable
data class InningsDeliveriesResponse(
    val available: Boolean = false,
    @SerialName("innings_id") val inningsId: Int = 0,
    @SerialName("match_id") val matchId: Int? = null,
    @SerialName("innings_number") val inningsNumber: Int? = null,
    @SerialName("total_deliveries") val totalDeliveries: Int = 0,
    val page: Int = 0,
    @SerialName("page_size") val pageSize: Int = 0,
    @SerialName("overs_shown") val oversShown: List<Int> = emptyList(),
    val deliveries: List<BallRow> = emptyList(),
    val scorecard: InningsScore? = null,
    val reason: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class TurningPoint(
    val type: String = "",
    val over: Int = 0,
    val runs: Int? = null,
    val wickets: Int? = null,
    @SerialName("previous_over_runs") val previousOverRuns: Int? = null,
    val detail: String = "",
)

@Serializable
data class TurningPointsResponse(
    val available: Boolean = false,
    @SerialName("innings_id") val inningsId: Int = 0,
    @SerialName("turning_points") val turningPoints: List<TurningPoint> = emptyList(),
    val count: Int = 0,
    val method: String? = null,
    val reason: String? = null,
    val coverage: ExpansionCoverage? = null,
)

// ---------------------------------------------------------------- Venues
@Serializable
data class VenueHit(
    val id: Int = 0,
    val name: String = "",
    val city: String? = null,
    val country: String? = null,
    val matches: Int = 0,
)

@Serializable
data class VenueSearchResponse(val total: Int = 0, val venues: List<VenueHit> = emptyList())

@Serializable
data class VenueInfo(
    val id: Int = 0,
    val name: String = "",
    val city: String? = null,
    val country: String? = null,
    @SerialName("coordinates_available") val coordinatesAvailable: Boolean = false,
    @SerialName("coordinates_note") val coordinatesNote: String? = null,
)

@Serializable
data class FirstInningsProfile(
    val count: Int = 0,
    val average: Double? = null,
    val highest: Int? = null,
    val lowest: Int? = null,
)

@Serializable
data class VenueTeamRecord(
    @SerialName("team_id") val teamId: Int = 0,
    @SerialName("team_name") val teamName: String = "",
    val played: Int = 0,
    val wins: Int = 0,
    @SerialName("win_percent") val winPercent: Double? = null,
)

@Serializable
data class VenueTotal(
    val team: String = "",
    val runs: Int = 0,
    val wickets: Int = 0,
    val overs: String = "0.0",
    @SerialName("match_id") val matchId: Int = 0,
    val date: String? = null,
)

@Serializable
data class VenueBatLeader(
    @SerialName("player_id") val playerId: Int = 0,
    @SerialName("player_name") val playerName: String = "",
    val runs: Int = 0,
    val innings: Int = 0,
    val balls: Int = 0,
    @SerialName("strike_rate") val strikeRate: Double? = null,
)

@Serializable
data class VenueBowlLeader(
    @SerialName("player_id") val playerId: Int = 0,
    @SerialName("player_name") val playerName: String = "",
    val wickets: Int = 0,
    val innings: Int = 0,
    @SerialName("runs_conceded") val runsConceded: Int = 0,
    val balls: Int = 0,
    val economy: Double? = null,
)

@Serializable
data class VenueUniverseResponse(
    @SerialName("record_type") val recordType: String? = null,
    val venue: VenueInfo = VenueInfo(),
    @SerialName("matches_played") val matchesPlayed: Int = 0,
    val formats: Map<String, Int> = emptyMap(),
    @SerialName("first_innings") val firstInnings: FirstInningsProfile = FirstInningsProfile(),
    @SerialName("scoring_label") val scoringLabel: String? = null,
    @SerialName("scoring_note") val scoringNote: String? = null,
    @SerialName("team_records") val teamRecords: List<VenueTeamRecord> = emptyList(),
    @SerialName("highest_totals") val highestTotals: List<VenueTotal> = emptyList(),
    @SerialName("lowest_totals") val lowestTotals: List<VenueTotal> = emptyList(),
    @SerialName("batting_leaders") val battingLeaders: List<VenueBatLeader> = emptyList(),
    @SerialName("bowling_leaders") val bowlingLeaders: List<VenueBowlLeader> = emptyList(),
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class VenueCompareRow(
    @SerialName("venue_id") val venueId: Int = 0,
    val name: String = "",
    val city: String? = null,
    val country: String? = null,
    val matches: Int = 0,
    val formats: Map<String, Int> = emptyMap(),
    @SerialName("first_innings_average") val firstInningsAverage: Double? = null,
    val highest: Int? = null,
    val lowest: Int? = null,
    @SerialName("first_innings_count") val firstInningsCount: Int = 0,
    @SerialName("scoring_label") val scoringLabel: String? = null,
)

@Serializable
data class VenueCompareResponse(
    @SerialName("record_type") val recordType: String? = null,
    val venues: List<VenueCompareRow> = emptyList(),
    val note: String? = null,
)

// ---------------------------------------------------------------- Atlas
@Serializable
data class AtlasCountry(
    val country: String = "",
    val lat: Double? = null,
    val lng: Double? = null,
    val region: String? = null,
    val matches: Int = 0,
    @SerialName("international_teams") val internationalTeams: Int = 0,
    val players: Int = 0,
)

@Serializable
data class AtlasResponse(
    @SerialName("record_type") val recordType: String? = null,
    @SerialName("countries_with_matches") val countriesWithMatches: Int = 0,
    val countries: List<AtlasCountry> = emptyList(),
    val note: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class AtlasCoordinates(val lat: Double? = null, val lng: Double? = null, val region: String? = null)

@Serializable
data class AtlasTeam(
    @SerialName("team_id") val teamId: Int = 0,
    val name: String = "",
    @SerialName("team_type") val teamType: String? = null,
    val matches: Int = 0,
    val wins: Int = 0,
    @SerialName("win_percent") val winPercent: Double? = null,
)

@Serializable
data class AtlasVenue(val id: Int = 0, val name: String = "", val city: String? = null, val matches: Int = 0)

@Serializable
data class AtlasCompetition(val id: Int = 0, val name: String = "", val matches: Int = 0)

@Serializable
data class YearRange(val first: Int? = null, val last: Int? = null)

@Serializable
data class AtlasCountryResponse(
    @SerialName("record_type") val recordType: String? = null,
    val country: String = "",
    val coordinates: AtlasCoordinates = AtlasCoordinates(),
    @SerialName("team_count") val teamCount: Int = 0,
    val teams: List<AtlasTeam> = emptyList(),
    @SerialName("club_or_other_teams") val clubOrOtherTeams: Int = 0,
    val matches: Int = 0,
    val formats: Map<String, Int> = emptyMap(),
    @SerialName("year_range") val yearRange: YearRange = YearRange(),
    val venues: List<AtlasVenue> = emptyList(),
    val competitions: List<AtlasCompetition> = emptyList(),
    @SerialName("players_sample") val playersSample: List<NamedRef> = emptyList(),
    val coverage: ExpansionCoverage? = null,
)

// ---------------------------------------------------------------- Graph
@Serializable
data class GraphRelation(val key: String = "", val label: String = "")

@Serializable
data class GraphCounts(
    val players: Int = 0,
    val teams: Int = 0,
    val competitions: Int = 0,
    val venues: Int = 0,
    val matches: Int = 0,
)

@Serializable
data class GraphOverviewResponse(
    @SerialName("entity_types") val entityTypes: List<String> = emptyList(),
    val relations: List<GraphRelation> = emptyList(),
    val counts: GraphCounts = GraphCounts(),
    val note: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class GraphNode(
    val id: String = "",
    @SerialName("entity_type") val entityType: String = "",
    @SerialName("entity_id") val entityId: Int = 0,
    val label: String = "",
    val country: String? = null,
    val role: String? = null,
    @SerialName("team_type") val teamType: String? = null,
)

@Serializable
data class GraphEdge(
    val source: String = "",
    val target: String = "",
    val relation: String = "",
    val date: String? = null,
)

@Serializable
data class GraphSearchResponse(val results: List<GraphNode> = emptyList(), val query: String? = null)

@Serializable
data class GraphNeighborsResponse(
    val root: GraphNode? = null,
    val nodes: List<GraphNode> = emptyList(),
    val edges: List<GraphEdge> = emptyList(),
    val truncated: Boolean = false,
    val limit: Int = 0,
    val note: String? = null,
)

// ---------------------------------------------------------------- Daily
@Serializable
data class BriefingResult(
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("match_type") val matchType: String? = null,
    val gender: String? = null,
    val team1: String? = null,
    val team2: String? = null,
    @SerialName("winner_team_id") val winnerTeamId: Int? = null,
    val winner: String? = null,
    @SerialName("outcome_result") val outcomeResult: String? = null,
    @SerialName("outcome_text") val outcomeText: String? = null,
    @SerialName("venue_id") val venueId: Int? = null,
    val event: String? = null,
)

@Serializable
data class HistoricalNotes(
    val date: String? = null,
    @SerialName("matches_on_record") val matchesOnRecord: Int = 0,
    @SerialName("years_with_matches") val yearsWithMatches: Int = 0,
    @SerialName("earliest_year") val earliestYear: Int? = null,
    @SerialName("latest_year") val latestYear: Int? = null,
    val note: String? = null,
)

@Serializable
data class RecordsSpotlight(
    @SerialName("record_watch") val recordWatch: List<WatchRow> = emptyList(),
    @SerialName("watch_note") val watchNote: String? = null,
)

@Serializable
data class UpcomingMatches(
    val available: Boolean = false,
    val status: String? = null,
    val fixtures: List<JsonElement> = emptyList(),
    val reason: String? = null,
)

@Serializable
data class DailyBriefingResponse(
    @SerialName("record_type") val recordType: String? = null,
    val date: String? = null,
    @SerialName("date_utc_note") val dateUtcNote: String? = null,
    val format: String? = null,
    val results: List<BriefingResult> = emptyList(),
    @SerialName("results_count") val resultsCount: Int = 0,
    @SerialName("historical_notes") val historicalNotes: HistoricalNotes = HistoricalNotes(),
    @SerialName("records_spotlight") val recordsSpotlight: RecordsSpotlight = RecordsSpotlight(),
    @SerialName("upcoming_matches") val upcomingMatches: UpcomingMatches = UpcomingMatches(),
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class ChallengeAttempt(val correct: Boolean = false, @SerialName("answer_given") val answerGiven: String? = null, @SerialName("created_at") val createdAt: String? = null)

@Serializable
data class DailyChallengeResponse(
    val kind: String = "",
    val id: String = "",
    val topic: String? = null,
    val question: String = "",
    val clues: List<String> = emptyList(),
    val options: List<String> = emptyList(),
    val difficulty: String? = null,
    val date: String? = null,
    @SerialName("record_type") val recordType: String? = null,
    val method: String? = null,
    val attempt: ChallengeAttempt? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class DailyAnswerRequest(
    @SerialName("owner_key") val ownerKey: String,
    val day: String? = null,
    val answer: String,
)

@Serializable
data class DailyAnswerResponse(
    val date: String? = null,
    val correct: Boolean = false,
    @SerialName("correct_answer") val correctAnswer: String? = null,
    val explanation: String? = null,
    val streak: Int = 0,
    @SerialName("attempt_id") val attemptId: Int? = null,
    val note: String? = null,
)

@Serializable
data class ChallengeHistoryRow(
    val id: Int = 0,
    val date: String? = null,
    val kind: String? = null,
    @SerialName("challenge_id") val challengeId: String? = null,
    val correct: Boolean = false,
    @SerialName("answer_given") val answerGiven: String? = null,
)

@Serializable
data class ChallengeHistoryResponse(
    @SerialName("owner_key") val ownerKey: String? = null,
    val attempts: List<ChallengeHistoryRow> = emptyList(),
    val note: String? = null,
)

@Serializable
data class FavoriteRow(
    val id: Int = 0,
    @SerialName("entity_type") val entityType: String = "",
    @SerialName("entity_id") val entityId: String = "",
    val label: String = "",
    @SerialName("created_at") val createdAt: String? = null,
)

@Serializable
data class FavoritesResponse(
    @SerialName("owner_key") val ownerKey: String? = null,
    val favorites: List<FavoriteRow> = emptyList(),
    @SerialName("feed_note") val feedNote: String? = null,
)

@Serializable
data class FavoriteRequest(
    @SerialName("owner_key") val ownerKey: String,
    @SerialName("entity_type") val entityType: String,
    @SerialName("entity_id") val entityId: String,
    val label: String = "",
)

@Serializable
data class FavoriteCreatedResponse(val favorite: FavoriteRow = FavoriteRow(), val created: Boolean = false)

@Serializable
data class DeletedResponse(val deleted: Boolean = false, val id: Int = 0)

@Serializable
data class FeedItem(
    val kind: String = "",
    @SerialName("team_id") val teamId: Int? = null,
    @SerialName("team_name") val teamName: String? = null,
    @SerialName("player_id") val playerId: Int? = null,
    @SerialName("player_name") val playerName: String? = null,
    val text: String? = null,
)

@Serializable
data class FeedResponse(
    @SerialName("owner_key") val ownerKey: String? = null,
    @SerialName("favorites_count") val favoritesCount: Int = 0,
    val items: List<FeedItem> = emptyList(),
    val note: String? = null,
)

// ---------------------------------------------------------------- Predictions
@Serializable
data class PredictionRules(
    @SerialName("entry_cost") val entryCost: String? = null,
    @SerialName("monetary_features") val monetaryFeatures: Boolean = false,
    @SerialName("betting_odds") val bettingOdds: Boolean = false,
    val scoring: Map<String, Int> = emptyMap(),
    @SerialName("editing_rule") val editingRule: String? = null,
    @SerialName("evaluation_rule") val evaluationRule: String? = null,
)

@Serializable
data class PredictionStatusResponse(
    val feature: String = "",
    val status: String = "",
    val available: Boolean = false,
    val challenges: List<JsonElement> = emptyList(),
    val reason: String? = null,
    @SerialName("not_implemented") val notImplemented: List<String> = emptyList(),
    val rules: PredictionRules = PredictionRules(),
    val safety: String? = null,
    val coverage: ExpansionCoverage? = null,
)

@Serializable
data class PredictionLeaderboardResponse(
    val status: String = "",
    val leaderboard: List<JsonElement> = emptyList(),
    val note: String? = null,
)

// ---------------------------------------------------------------- Community
@Serializable
data class CommunityBatRow(
    val name: String = "",
    val runs: Int = 0,
    val balls: Int = 0,
    val innings: Int = 0,
    @SerialName("not_outs") val notOuts: Int = 0,
    val matches: Int = 0,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
)

@Serializable
data class CommunityBowlRow(
    val name: String = "",
    val wickets: Int = 0,
    val runs: Int = 0,
    val balls: Int = 0,
    val matches: Int = 0,
    val economy: Double? = null,
)

@Serializable
data class CommunityTeamRow(val team: String = "", val matches: Int = 0, val wins: Int = 0, val runs: Int = 0)

@Serializable
data class CommunityLeaderboardsResponse(
    @SerialName("record_type") val recordType: String? = null,
    val notice: String? = null,
    @SerialName("matches_considered") val matchesConsidered: Int = 0,
    val batting: List<CommunityBatRow> = emptyList(),
    val bowling: List<CommunityBowlRow> = emptyList(),
    val teams: List<CommunityTeamRow> = emptyList(),
    @SerialName("minimum_note") val minimumNote: String? = null,
)

// ------------------------------------------------------- Archaeology search
@Serializable
data class InningsSearchItem(
    @SerialName("innings_id") val inningsId: Int,
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    @SerialName("match_label") val matchLabel: String = "",
    @SerialName("batting_team") val battingTeam: String? = null,
    @SerialName("innings_number") val inningsNumber: Int = 0,
    @SerialName("score_text") val scoreText: String? = null,
    @SerialName("has_ball_by_ball") val hasBallByBall: Boolean = false,
)

@Serializable
data class InningsSearchResponse(
    val query: String? = null,
    val innings: List<InningsSearchItem> = emptyList(),
    val note: String? = null,
)
