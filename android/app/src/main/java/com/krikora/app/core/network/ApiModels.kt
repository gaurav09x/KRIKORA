package com.krikora.app.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

// All API DTOs mirror backend/app/services payloads (snake_case JSON).

@Serializable
data class AppRelease(
    @SerialName("version_code") val versionCode: Int = 0,
    @SerialName("version_name") val versionName: String = "",
    @SerialName("download_path") val downloadPath: String = "",
    @SerialName("download_available") val downloadAvailable: Boolean = false,
    val sha256: String = "",
    @SerialName("size_bytes") val sizeBytes: Long = 0,
    val notes: String = "",
    @SerialName("published_at") val publishedAt: String? = null,
)

@Serializable
data class NamedRef(val id: Int? = null, val name: String? = null, val country: String? = null)

@Serializable
data class VenueRef(val id: Int? = null, val name: String? = null, val city: String? = null, val country: String? = null)

@Serializable
data class SourceRef(val slug: String? = null, val name: String? = null)

@Serializable
data class SourceDetail(
    val slug: String? = null,
    val name: String? = null,
    val url: String? = null,
    val license: String? = null,
    @SerialName("license_url") val licenseUrl: String? = null,
    val attribution: String? = null,
)

@Serializable
data class PageResponse<T>(
    val items: List<T> = emptyList(),
    val page: Int = 1,
    @SerialName("page_size") val pageSize: Int = 20,
    val total: Int = 0,
    val pages: Int = 0,
)

@Serializable
data class InningsSummary(
    @SerialName("innings_number") val inningsNumber: Int = 0,
    @SerialName("batting_team") val battingTeam: String? = null,
    val total_runs: Int = 0,
    val wickets: Int = 0,
    val overs: String = "0.0",
    @SerialName("is_super_over") val isSuperOver: Boolean = false,
    val text: String? = null,
)

@Serializable
data class MatchSummary(
    val id: Int,
    @SerialName("source_match_id") val sourceMatchId: String? = null,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val gender: String? = null,
    @SerialName("team_type") val teamType: String? = null,
    val season: String? = null,
    val competition: NamedRef? = null,
    @SerialName("event_match_number") val eventMatchNumber: Int? = null,
    val venue: VenueRef? = null,
    val country: String? = null,
    val city: String? = null,
    val teams: List<NamedRef> = emptyList(),
    @SerialName("winner_team_id") val winnerTeamId: Int? = null,
    @SerialName("outcome_result") val outcomeResult: String? = null,
    @SerialName("outcome_text") val outcomeText: String? = null,
    val innings: List<InningsSummary> = emptyList(),
    @SerialName("has_ball_by_ball") val hasBallByBall: Boolean = false,
    @SerialName("verification_status") val verificationStatus: String? = null,
    val source: SourceRef? = null,
    @SerialName("record_type") val recordType: String? = null,
)

@Serializable
data class MatchFormatOption(
    val code: String = "",
    val label: String = "",
    val matches: Int = 0,
)

@Serializable
data class MatchCountryOption(
    val name: String = "",
    val matches: Int = 0,
)

@Serializable
data class MatchOptions(
    val formats: List<MatchFormatOption> = emptyList(),
    val countries: List<MatchCountryOption> = emptyList(),
    val note: String? = null,
)

@Serializable
data class BattingLine(
    val player: String = "",
    val position: Int = 0,
    val runs: Int = 0,
    val balls: Int = 0,
    val fours: Int = 0,
    val sixes: Int = 0,
    val dots: Int = 0,
    @SerialName("not_out") val notOut: Boolean = false,
    @SerialName("dismissal_kind") val dismissalKind: String? = null,
    val bowler: String? = null,
    val fielders: List<String> = emptyList(),
    val batted: Boolean = true,
    @SerialName("strike_rate") val strikeRate: Double? = null,
)

@Serializable
data class BowlingLine(
    val player: String = "",
    val overs: String = "0.0",
    val balls: Int = 0,
    @SerialName("runs_conceded") val runsConceded: Int = 0,
    val wickets: Int = 0,
    val maidens: Int = 0,
    val dots: Int = 0,
    val wides: Int = 0,
    val noballs: Int = 0,
    @SerialName("fours_conceded") val foursConceded: Int = 0,
    @SerialName("sixes_conceded") val sixesConceded: Int = 0,
    val economy: Double? = null,
)

@Serializable
data class FallOfWicket(
    val wicket: Int = 0,
    val score: Int = 0,
    val over: String = "0.0",
    @SerialName("ball_in_over") val ballInOver: Int? = null,
    @SerialName("player_out") val playerOut: String? = null,
    val kind: String? = null,
)

@Serializable
data class PartnershipDto(
    val wicket: Int = 0,
    val batter1: String? = null,
    val batter2: String? = null,
    val runs: Int = 0,
    val balls: Int = 0,
    val unbroken: Boolean = false,
)

@Serializable
data class InningsDetail(
    @SerialName("innings_number") val inningsNumber: Int = 0,
    @SerialName("batting_team") val battingTeam: NamedRef? = null,
    @SerialName("bowling_team") val bowlingTeam: NamedRef? = null,
    @SerialName("is_super_over") val isSuperOver: Boolean = false,
    val declared: Boolean = false,
    val forfeited: Boolean = false,
    val target: Int? = null,
    @SerialName("total_runs") val totalRuns: Int = 0,
    @SerialName("total_wickets") val totalWickets: Int = 0,
    @SerialName("legal_balls") val legalBalls: Int = 0,
    val overs: String = "0.0",
    @SerialName("run_rate") val runRate: Double? = null,
    val extras: Map<String, Int> = emptyMap(),
    val batting: List<BattingLine> = emptyList(),
    val bowling: List<BowlingLine> = emptyList(),
    @SerialName("fall_of_wickets") val fallOfWickets: List<FallOfWicket> = emptyList(),
    val partnerships: List<PartnershipDto> = emptyList(),
    @SerialName("has_ball_by_ball") val hasBallByBall: Boolean = false,
)

@Serializable
data class TossInfo(
    @SerialName("winner_team_id") val winnerTeamId: Int? = null,
    val winner: String? = null,
    val decision: String? = null,
    val uncontested: Boolean = false,
)

@Serializable
data class OutcomeInfo(
    val result: String? = null,
    @SerialName("winner_team_id") val winnerTeamId: Int? = null,
    val winner: String? = null,
    @SerialName("by_runs") val byRuns: Int? = null,
    @SerialName("by_wickets") val byWickets: Int? = null,
    @SerialName("by_innings") val byInnings: Int? = null,
    val method: String? = null,
    val text: String? = null,
)

@Serializable
data class InningsTotal(
    @SerialName("innings_number") val inningsNumber: Int = 0,
    val team: String? = null,
    val runs: Int = 0,
    val wickets: Int = 0,
    val overs: String = "0.0",
)

@Serializable
data class MatchStats(
    val fours: Int = 0,
    val sixes: Int = 0,
    val extras: Int = 0,
    @SerialName("innings_totals") val inningsTotals: List<InningsTotal> = emptyList(),
)

@Serializable
data class MatchData(
    @SerialName("has_ball_by_ball") val hasBallByBall: Boolean = false,
    @SerialName("data_completeness") val dataCompleteness: String? = null,
    @SerialName("verification_status") val verificationStatus: String? = null,
    val source: SourceDetail? = null,
    @SerialName("source_url") val sourceUrl: String? = null,
    @SerialName("source_match_id") val sourceMatchId: String? = null,
    @SerialName("imported_at") val importedAt: String? = null,
    val limitations: String? = null,
)

@Serializable
data class WicketDto(val player_out: String? = null, val kind: String? = null, val fielders: List<String> = emptyList())

@Serializable
data class DeliveryDto(
    @SerialName("innings_number") val inningsNumber: Int = 1,
    val over: Int = 0,
    val ball: Int = 1,
    val batter: String? = null,
    val bowler: String? = null,
    @SerialName("non_striker") val nonStriker: String? = null,
    val runs: Int = 0,
    @SerialName("batter_runs") val batterRuns: Int = 0,
    val extras: Map<String, Int> = emptyMap(),
    @SerialName("is_legal") val isLegal: Boolean = true,
    val wickets: List<WicketDto> = emptyList(),
)

@Serializable
data class MatchDetail(
    val id: Int,
    @SerialName("source_match_id") val sourceMatchId: String? = null,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    @SerialName("match_type_number") val matchTypeNumber: Int? = null,
    val gender: String? = null,
    @SerialName("team_type") val teamType: String? = null,
    val season: String? = null,
    val competition: NamedRef? = null,
    @SerialName("event_name") val eventName: String? = null,
    @SerialName("event_match_number") val eventMatchNumber: Int? = null,
    @SerialName("event_stage") val eventStage: String? = null,
    val venue: VenueRef? = null,
    val teams: List<NamedRef> = emptyList(),
    @SerialName("overs_limit") val oversLimit: Int? = null,
    @SerialName("balls_per_over") val ballsPerOver: Int = 6,
    val toss: TossInfo? = null,
    val outcome: OutcomeInfo? = null,
    @SerialName("player_of_match") val playerOfMatch: List<NamedRef> = emptyList(),
    val officials: Map<String, List<String>> = emptyMap(),
    val innings: List<InningsDetail> = emptyList(),
    @SerialName("match_statistics") val matchStatistics: MatchStats? = null,
    val data: MatchData? = null,
    @SerialName("record_type") val recordType: String? = null,
    val deliveries: List<DeliveryDto>? = null,
)

// ---------------------------------------------------------------- players
@Serializable
data class AliasDto(val alias: String = "", val source: String? = null, val verified: Boolean = true)

@Serializable
data class FormatBatting(
    val matches: Int = 0,
    val innings: Int = 0,
    val runs: Int = 0,
    @SerialName("balls_faced") val ballsFaced: Int = 0,
    @SerialName("not_outs") val notOuts: Int = 0,
    val dismissals: Int = 0,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    val fours: Int = 0,
    val sixes: Int = 0,
    @SerialName("high_score") val highScore: Int = 0,
    val hundreds: Int = 0,
    val fifties: Int = 0,
    @SerialName("first_match") val firstMatch: String? = null,
    @SerialName("last_match") val lastMatch: String? = null,
)

@Serializable
data class FormatBowling(
    val matches: Int = 0,
    val innings: Int = 0,
    val balls: Int = 0,
    val overs: String = "0.0",
    @SerialName("runs_conceded") val runsConceded: Int = 0,
    val wickets: Int = 0,
    val maidens: Int = 0,
    val average: Double? = null,
    val economy: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    @SerialName("first_match") val firstMatch: String? = null,
    @SerialName("last_match") val lastMatch: String? = null,
)

@Serializable
data class FormatCareer(val format: String = "", val batting: FormatBatting? = null, val bowling: FormatBowling? = null)

@Serializable
data class HighestScoreInfo(val score: String? = null, val runs: Int? = null, val balls: Int? = null, val not_out: Boolean? = null, val date: String? = null)

@Serializable
data class BestBowlingInfo(val figures: String? = null, val wickets: Int? = null, @SerialName("runs_conceded") val runsConceded: Int? = null, val overs: String? = null, val date: String? = null)

@Serializable
data class PlayerRecords(val highest_score: HighestScoreInfo? = null, val best_bowling: BestBowlingInfo? = null)

@Serializable
data class RecentBatting(
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val opponent: String? = null,
    val runs: Int = 0,
    val balls: Int = 0,
    val fours: Int = 0,
    val sixes: Int = 0,
    @SerialName("not_out") val notOut: Boolean = false,
    @SerialName("dismissal_kind") val dismissalKind: String? = null,
    @SerialName("outcome_text") val outcomeText: String? = null,
)

@Serializable
data class RecentBowling(
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val opponent: String? = null,
    val overs: String = "0.0",
    @SerialName("runs_conceded") val runsConceded: Int = 0,
    val wickets: Int = 0,
    val economy: Double? = null,
    val maidens: Int = 0,
)

@Serializable
data class CoverageNote(
    @SerialName("first_match_date") val firstMatchDate: String? = null,
    @SerialName("last_match_date") val lastMatchDate: String? = null,
    val matches: Int? = null,
    val note: String? = null,
)

@Serializable
data class PlayerListItem(
    val id: Int,
    val name: String = "",
    @SerialName("unique_name") val uniqueName: String? = null,
    @SerialName("full_name") val fullName: String? = null,
    @SerialName("cricsheet_id") val cricsheetId: String? = null,
    val country: String? = null,
    @SerialName("date_of_birth") val dateOfBirth: String? = null,
    @SerialName("photo_url") val photoUrl: String? = null,
    val matches: Int = 0,
    @SerialName("career_runs") val careerRuns: Int = 0,
    @SerialName("career_wickets") val careerWickets: Int = 0,
)

@Serializable
data class PlayerProfile(
    val id: Int,
    val name: String = "",
    @SerialName("unique_name") val uniqueName: String? = null,
    @SerialName("full_name") val fullName: String? = null,
    @SerialName("cricsheet_id") val cricsheetId: String? = null,
    val country: String? = null,
    @SerialName("date_of_birth") val dateOfBirth: String? = null,
    @SerialName("photo_url") val photoUrl: String? = null,
    @SerialName("photo_credit") val photoCredit: String? = null,
    @SerialName("batting_style") val battingStyle: String? = null,
    @SerialName("bowling_style") val bowlingStyle: String? = null,
    @SerialName("playing_role") val playingRole: String? = null,
    val aliases: List<AliasDto> = emptyList(),
    @SerialName("career_by_format") val careerByFormat: List<FormatCareer> = emptyList(),
    val records: PlayerRecords? = null,
    @SerialName("recent_batting") val recentBatting: List<RecentBatting> = emptyList(),
    @SerialName("recent_bowling") val recentBowling: List<RecentBowling> = emptyList(),
    @SerialName("data_coverage") val dataCoverage: CoverageNote? = null,
)

@Serializable
data class BattingTotals(
    val innings: Int = 0,
    val runs: Int = 0,
    @SerialName("balls_faced") val ballsFaced: Int = 0,
    @SerialName("not_outs") val notOuts: Int = 0,
    val dismissals: Int = 0,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    val fours: Int = 0,
    val sixes: Int = 0,
    @SerialName("high_score") val highScore: Int = 0,
    @SerialName("high_score_not_out") val highScoreNotOut: Boolean? = null,
    @SerialName("highest_score_text") val highestScoreText: String? = null,
    val thirties: Int = 0,
    val fifties: Int = 0,
    val hundreds: Int = 0,
    val ducks: Int = 0,
    val dots: Int = 0,
    @SerialName("dot_ball_percentage") val dotBallPercentage: Double? = null,
    @SerialName("boundary_percentage") val boundaryPercentage: Double? = null,
)

@Serializable
data class BowlingTotals(
    val innings: Int = 0,
    val balls: Int = 0,
    val overs: String = "0.0",
    @SerialName("runs_conceded") val runsConceded: Int = 0,
    val wickets: Int = 0,
    val maidens: Int = 0,
    val average: Double? = null,
    val economy: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    val dots: Int = 0,
    @SerialName("dot_ball_percentage") val dotBallPercentage: Double? = null,
    val wides: Int = 0,
    val noballs: Int = 0,
    @SerialName("three_wicket_hauls") val threeWicketHauls: Int = 0,
    @SerialName("five_wicket_hauls") val fiveWicketHauls: Int = 0,
    @SerialName("best_bowling") val bestBowling: String? = null,
    @SerialName("boundary_conceded_percentage") val boundaryConcededPercentage: Double? = null,
)

@Serializable
data class SplitRow(val name: String = "", val batting: BattingTotals? = null, val bowling: BowlingTotals? = null)

@Serializable
data class PlayerSplits(
    val format: List<SplitRow> = emptyList(),
    val opponent: List<SplitRow> = emptyList(),
    val venue: List<SplitRow> = emptyList(),
    val season: List<SplitRow> = emptyList(),
    val competition: List<SplitRow> = emptyList(),
)

@Serializable
data class PlayerStats(
    val player: NamedRef? = null,
    val batting: BattingTotals? = null,
    val bowling: BowlingTotals? = null,
    val splits: PlayerSplits = PlayerSplits(),
    @SerialName("sample_note") val sampleNote: String? = null,
)

@Serializable
data class ComparePlayer(val player: NamedRef? = null, val batting: BattingTotals? = null, val bowling: BowlingTotals? = null)

@Serializable
data class CompareResponse(val players: List<ComparePlayer> = emptyList(), val note: String? = null)

// ---------------------------------------------------------------- teams
@Serializable
data class TeamListItem(val id: Int, val name: String = "", @SerialName("team_type") val teamType: String? = null, val country: String? = null, val matches: Int = 0)

@Serializable
data class RecordLine(
    val played: Int = 0,
    val won: Int = 0,
    val lost: Int = 0,
    val tied: Int = 0,
    val draw: Int = 0,
    @SerialName("no_result") val noResult: Int = 0,
    @SerialName("win_percentage") val winPercentage: Double? = null,
)

@Serializable
data class FormatRecord(
    val format: String = "",
    val played: Int = 0,
    val won: Int = 0,
    val lost: Int = 0,
    val tied: Int = 0,
    val draw: Int = 0,
    @SerialName("no_result") val noResult: Int = 0,
    @SerialName("win_percentage") val winPercentage: Double? = null,
    @SerialName("first_match") val firstMatch: String? = null,
    @SerialName("last_match") val lastMatch: String? = null,
)

@Serializable
data class TeamRecord(val overall: RecordLine = RecordLine(), @SerialName("by_format") val byFormat: List<FormatRecord> = emptyList())

@Serializable
data class HeadToHead(val opponent_id: Int = 0, val opponent: String? = null, val played: Int = 0, val won: Int = 0, val lost: Int = 0, val tied: Int = 0, @SerialName("no_result") val noResult: Int = 0, @SerialName("win_percentage") val winPercentage: Double? = null)

@Serializable
data class TopRunScorer(val player_id: Int = 0, val player: String? = null, val runs: Int = 0, val innings: Int = 0, @SerialName("strike_rate") val strikeRate: Double? = null)

@Serializable
data class TopWicketTaker(val player_id: Int = 0, val player: String? = null, val wickets: Int = 0, val innings: Int = 0, val economy: Double? = null)

@Serializable
data class TeamDetail(
    val id: Int,
    val name: String = "",
    @SerialName("team_type") val teamType: String? = null,
    val country: String? = null,
    val record: TeamRecord? = null,
    @SerialName("head_to_head") val headToHead: List<HeadToHead> = emptyList(),
    @SerialName("top_run_scorers") val topRunScorers: List<TopRunScorer> = emptyList(),
    @SerialName("top_wicket_takers") val topWicketTakers: List<TopWicketTaker> = emptyList(),
    @SerialName("recent_matches") val recentMatches: List<MatchSummary> = emptyList(),
    @SerialName("data_coverage") val dataCoverage: CoverageNote? = null,
)

// ------------------------------------------------------------ competitions
@Serializable
data class CompetitionListItem(
    val id: Int,
    val name: String = "",
    @SerialName("competition_type") val competitionType: String? = null,
    val gender: String? = null,
    @SerialName("match_types") val matchTypes: List<String> = emptyList(),
    val matches: Int = 0,
    @SerialName("first_match") val firstMatch: String? = null,
    @SerialName("latest_match") val latestMatch: String? = null,
    val seasons: Int = 0,
)

@Serializable
data class SeasonItem(val season: String = "", val matches: Int = 0, @SerialName("start_date") val startDate: String? = null, @SerialName("end_date") val endDate: String? = null)

@Serializable
data class CompetitionDetail(
    val id: Int,
    val name: String = "",
    @SerialName("competition_type") val competitionType: String? = null,
    val gender: String? = null,
    @SerialName("match_types") val matchTypes: List<String> = emptyList(),
    @SerialName("first_match") val firstMatch: String? = null,
    @SerialName("latest_match") val latestMatch: String? = null,
    @SerialName("total_matches") val totalMatches: Int = 0,
    val seasons: List<SeasonItem> = emptyList(),
    val note: String? = null,
)

@Serializable
data class StandingRow(
    val position: Int = 0,
    @SerialName("team_id") val teamId: Int = 0,
    val team: String = "",
    val played: Int = 0,
    val won: Int = 0,
    val lost: Int = 0,
    val tied: Int = 0,
    @SerialName("no_result") val noResult: Int = 0,
    val points: Int = 0,
    @SerialName("net_run_rate") val netRunRate: Double? = null,
)

@Serializable
data class Standings(
    val season: String? = null,
    val available: Boolean = false,
    val reason: String? = null,
    @SerialName("points_rule") val pointsRule: String? = null,
    @SerialName("matches_counted") val matchesCounted: Int? = null,
    val standings: List<StandingRow> = emptyList(),
    val notes: List<String> = emptyList(),
)

// ---------------------------------------------------- statistics / records
@Serializable
data class LeaderRow(
    val rank: Int = 0,
    @SerialName("player_id") val playerId: Int = 0,
    @SerialName("player_name") val playerName: String = "",
    val phase: String? = null,
    val format: String? = null,
    val innings: Int? = null,
    val runs: Int? = null,
    @SerialName("balls_faced") val ballsFaced: Int? = null,
    @SerialName("not_outs") val notOuts: Int? = null,
    val dismissals: Int? = null,
    val average: Double? = null,
    @SerialName("strike_rate") val strikeRate: Double? = null,
    val fours: Int? = null,
    val sixes: Int? = null,
    @SerialName("high_score") val highScore: Int? = null,
    val thirties: Int? = null,
    val fifties: Int? = null,
    val hundreds: Int? = null,
    val ducks: Int? = null,
    val balls: Int? = null,
    val overs: String? = null,
    @SerialName("runs_conceded") val runsConceded: Int? = null,
    val wickets: Int? = null,
    val maidens: Int? = null,
    val economy: Double? = null,
    val dots: Int? = null,
    val wides: Int? = null,
    val noballs: Int? = null,
    @SerialName("best_bowling") val bestBowling: String? = null,
    @SerialName("dot_ball_percentage") val dotBallPercentage: Double? = null,
)

@Serializable
data class LeadersResponse(
    val category: String? = null,
    val metric: String? = null,
    val phase: String? = null,
    val format: String? = null,
    val items: List<LeaderRow> = emptyList(),
    val note: String? = null,
)

@Serializable
data class HighestScoreRow(
    @SerialName("player_id") val playerId: Int = 0,
    val player: String = "",
    val runs: Int = 0,
    @SerialName("score_text") val scoreText: String = "",
    val opponent: String? = null,
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val competition: String? = null,
)

@Serializable
data class BestBowlingRow(
    @SerialName("player_id") val playerId: Int = 0,
    val player: String = "",
    val figures: String = "",
    val opponent: String? = null,
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val competition: String? = null,
)

@Serializable
data class PlayerCountRow(
    val rank: Int = 0,
    @SerialName("player_id") val playerId: Int = 0,
    @SerialName("player_name") val playerName: String = "",
    val value: Int = 0,
)

@Serializable
data class TeamTotalRow(
    val team: String = "",
    val opponent: String? = null,
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("score_text") val scoreText: String = "",
    val overs: String = "0.0",
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val competition: String? = null,
)

@Serializable
data class BiggestWinRow(
    val team: String = "",
    val opponent: String? = null,
    @SerialName("match_id") val matchId: Int = 0,
    val margin: String = "",
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val competition: String? = null,
)

@Serializable
data class RecordErasResponse(val eras: List<String> = emptyList())

@Serializable
data class RecordsResponse(
    val eras: List<String> = emptyList(),
    val most_runs: List<LeaderRow> = emptyList(),
    val most_wickets: List<LeaderRow> = emptyList(),
    val highest_scores: List<HighestScoreRow> = emptyList(),
    val best_bowling: List<BestBowlingRow> = emptyList(),
    val most_sixes: List<LeaderRow> = emptyList(),
    val most_fours: List<LeaderRow> = emptyList(),
    val most_hundreds: List<LeaderRow> = emptyList(),
    val most_fifties: List<LeaderRow> = emptyList(),
    val most_ducks: List<LeaderRow> = emptyList(),
    val most_catches: List<PlayerCountRow> = emptyList(),
    val most_stumpings: List<PlayerCountRow> = emptyList(),
    val most_player_of_match: List<PlayerCountRow> = emptyList(),
    val highest_team_totals: List<TeamTotalRow> = emptyList(),
    val biggest_wins_runs: List<BiggestWinRow> = emptyList(),
    val biggest_wins_wickets: List<BiggestWinRow> = emptyList(),
    val note: String? = null,
)

// ---------------------------------------------------------------- coverage
@Serializable
data class CoverageSnap(
    @SerialName("scope_type") val scopeType: String? = null,
    @SerialName("scope_key") val scopeKey: String? = null,
    @SerialName("scope_label") val scopeLabel: String? = null,
    @SerialName("coverage_status") val coverageStatus: String? = null,
    @SerialName("coverage_label") val coverageLabel: String? = null,
    @SerialName("earliest_match_date") val earliestMatchDate: String? = null,
    @SerialName("latest_match_date") val latestMatchDate: String? = null,
    @SerialName("total_matches") val totalMatches: Int = 0,
    @SerialName("matches_with_ball_by_ball") val matchesWithBallByBall: Int = 0,
    @SerialName("matches_partial") val matchesPartial: Int = 0,
    @SerialName("gap_count") val gapCount: Int = 0,
    @SerialName("last_audit_at") val lastAuditAt: String? = null,
    val details: Map<String, String> = emptyMap(),
)

@Serializable
data class FormatCoverage(
    val format: String = "",
    @SerialName("total_matches") val totalMatches: Int = 0,
    @SerialName("latest_match_date") val latestMatchDate: String? = null,
    @SerialName("coverage_status") val coverageStatus: String? = null,
    @SerialName("coverage_label") val coverageLabel: String? = null,
    @SerialName("gap_count") val gapCount: Int = 0,
)

@Serializable
data class CoverageSummary(
    val overall: CoverageSnap? = null,
    val formats: List<FormatCoverage> = emptyList(),
    @SerialName("last_audit_at") val lastAuditAt: String? = null,
)

@Serializable
data class Freshness(
    val scope: String? = null,
    val label: String = "",
    @SerialName("latest_match_date") val latestMatchDate: String? = null,
    @SerialName("coverage_label") val coverageLabel: String? = null,
    @SerialName("total_matches") val totalMatches: Int? = null,
    @SerialName("last_sync_at") val lastSyncAt: String? = null,
    @SerialName("last_audit_at") val lastAuditAt: String? = null,
    val note: String? = null,
)

@Serializable
data class LiveStatus(
    val provider: String? = null,
    val enabled: Boolean = false,
    val message: String = "",
    @SerialName("live_scoring_enabled") val liveScoringEnabled: Boolean = false,
    @SerialName("community_scoring_available") val communityScoringAvailable: Boolean = true,
)

// ------------------------------------------------ live scores (SportMonks)
@Serializable
data class LiveScoreRow(
    @SerialName("team_id") val teamId: Int? = null,
    val team: String? = null,
    val inning: Int? = null,
    val runs: Int? = null,
    val wickets: Int? = null,
    val overs: Double? = null,
)

@Serializable
data class LiveTeam(val id: Int? = null, val name: String? = null)

@Serializable
data class LiveLeague(val id: Int? = null, val name: String? = null)

@Serializable
data class LiveVenue(
    val id: Int? = null,
    val name: String? = null,
    val city: String? = null,
    val country: String? = null,
)

@Serializable
data class LiveMatch(
    val id: Int = 0,
    @SerialName("source_id") val sourceId: String? = null,
    val status: String? = null,
    @SerialName("is_live") val isLive: Boolean = false,
    val live: Boolean = false,
    val note: String? = null,
    @SerialName("starting_at") val startingAt: String? = null,
    val format: String? = null,
    val round: String? = null,
    val league: LiveLeague? = null,
    val venue: LiveVenue? = null,
    @SerialName("home_team") val homeTeam: LiveTeam? = null,
    @SerialName("away_team") val awayTeam: LiveTeam? = null,
    val scores: List<LiveScoreRow> = emptyList(),
    val category: String? = null,
    val priority: Int? = null,
)

@Serializable
data class LiveMatchesResponse(
    val enabled: Boolean = false,
    val provider: String? = null,
    @SerialName("provider_name") val providerName: String? = null,
    val message: String? = null,
    val error: String? = null,
    val count: Int = 0,
    val matches: List<LiveMatch> = emptyList(),
    val note: String? = null,
    @SerialName("fetched_at") val fetchedAt: String? = null,
    val stale: Boolean = false,
    @SerialName("cached_at") val cachedAt: String? = null,
)

@Serializable
data class LiveFixturesResponse(
    val enabled: Boolean = false,
    val provider: String? = null,
    @SerialName("provider_name") val providerName: String? = null,
    val message: String? = null,
    val error: String? = null,
    val count: Int = 0,
    val fixtures: List<LiveMatch> = emptyList(),
    val note: String? = null,
    @SerialName("fetched_at") val fetchedAt: String? = null,
    val stale: Boolean = false,
    @SerialName("cached_at") val cachedAt: String? = null,
)

@Serializable
data class LiveRecentResponse(
    val enabled: Boolean = false,
    val provider: String? = null,
    @SerialName("provider_name") val providerName: String? = null,
    val message: String? = null,
    val error: String? = null,
    val count: Int = 0,
    val matches: List<LiveMatch> = emptyList(),
    val note: String? = null,
    @SerialName("fetched_at") val fetchedAt: String? = null,
    val stale: Boolean = false,
    @SerialName("cached_at") val cachedAt: String? = null,
)

@Serializable
data class LiveMatchDetailResponse(
    val enabled: Boolean = false,
    val provider: String? = null,
    @SerialName("provider_name") val providerName: String? = null,
    val message: String? = null,
    val error: String? = null,
    val match: MatchDetail? = null,
    val note: String? = null,
    @SerialName("fetched_at") val fetchedAt: String? = null,
    val stale: Boolean = false,
    @SerialName("cached_at") val cachedAt: String? = null,
)

@Serializable
data class BrandConfig(
    val brand_name: String = "KRIKORA",
    val brand_tagline: String = "",
    val free_product: Boolean = true,
    val live_scoring_enabled: Boolean = false,
)

// ------------------------------------------------------------------ search
@Serializable data class SearchTeam(val id: Int, val name: String = "", @SerialName("team_type") val teamType: String? = null, val country: String? = null)
@Serializable data class SearchVenue(val id: Int, val name: String = "", val city: String? = null)
@Serializable data class SearchCompetition(val id: Int, val name: String = "", @SerialName("match_types") val matchTypes: List<String> = emptyList())
@Serializable data class SearchMatch(val id: Int, val title: String = "", @SerialName("match_date") val matchDate: String? = null, @SerialName("match_type") val matchType: String? = null, val gender: String? = null, @SerialName("outcome_text") val outcomeText: String? = null)
@Serializable data class SearchRecord(val key: String = "", val title: String = "", val endpoint: String? = null)
@Serializable data class SearchGroups(
    val players: List<PlayerListItem> = emptyList(),
    val teams: List<SearchTeam> = emptyList(),
    val venues: List<SearchVenue> = emptyList(),
    val competitions: List<SearchCompetition> = emptyList(),
    val matches: List<SearchMatch> = emptyList(),
    val records: List<SearchRecord> = emptyList(),
)
@Serializable data class SearchResponse(val query: String? = null, val groups: SearchGroups = SearchGroups())

// --------------------------------------------------------------- community
@Serializable
data class CommunityMatchItem(
    val id: Int,
    val title: String = "",
    val venue: String? = null,
    @SerialName("team1_name") val team1Name: String = "",
    @SerialName("team1_players") val team1Players: List<String> = emptyList(),
    @SerialName("team2_players") val team2Players: List<String> = emptyList(),
    @SerialName("team2_name") val team2Name: String = "",
    @SerialName("overs_limit") val oversLimit: Int = 20,
    val status: String? = null,
    val published: Boolean = false,
    @SerialName("result_text") val resultText: String? = null,
    @SerialName("record_type") val recordType: String? = null,
    @SerialName("scorer_name") val scorerName: String? = null,
    @SerialName("created_at") val createdAt: String? = null,
    val notice: String? = null,
)

@Serializable
data class CommunityMatchPage(val items: List<CommunityMatchItem> = emptyList(), val total: Int = 0)

@Serializable
data class CommunityDeliveryItem(
    val id: Int = 0,
    val over: Int = 0,
    val ball: Int = 0,
    @SerialName("over_display") val overDisplay: String? = null,
    val batter: String? = null,
    val bowler: String? = null,
    @SerialName("batter_runs") val batterRuns: Int = 0,
    @SerialName("extra_runs") val extraRuns: Int = 0,
    @SerialName("extra_type") val extraType: String? = null,
    @SerialName("wicket_kind") val wicketKind: String? = null,
    @SerialName("player_out") val playerOut: String? = null,
    @SerialName("created_by") val createdBy: String? = null,
)

@Serializable
data class CommunityInnings(
    @SerialName("innings_number") val inningsNumber: Int = 1,
    @SerialName("batting_team") val battingTeam: String? = null,
    @SerialName("total_runs") val totalRuns: Int = 0,
    @SerialName("total_wickets") val totalWickets: Int = 0,
    val overs: String = "0.0",
    val extras: Map<String, Int> = emptyMap(),
    val batting: List<BattingLine> = emptyList(),
    val bowling: List<BowlingLine> = emptyList(),
    @SerialName("fall_of_wickets") val fallOfWickets: List<FallOfWicket> = emptyList(),
)

@Serializable
data class CommunityScorecard(
    val match: CommunityMatchItem? = null,
    val status: String? = null,
    val innings: List<CommunityInnings> = emptyList(),
    @SerialName("events_count") val eventsCount: Int = 0,
    @SerialName("recent_balls") val recentBalls: List<CommunityDeliveryItem> = emptyList(),
    val notice: String? = null,
)

// ------------------------------------------------------------ intelligence
@Serializable
data class QueryRequest(val question: String)

@Serializable
data class QueryExamples(val examples: List<String> = emptyList(), val note: String? = null)

@Serializable
data class QueryAnswer(
    val supported: Boolean = false,
    val question: String? = null,
    val intent: String? = null,
    val answer: String? = null,
    val notes: List<String> = emptyList(),
    val data: JsonElement? = null,
    @SerialName("supported_questions") val supportedQuestions: List<String> = emptyList(),
)

@Serializable
data class ChaseRequest(
    val target: Int,
    val score: Int,
    @SerialName("overs_completed") val oversCompleted: Double,
    @SerialName("wickets_lost") val wicketsLost: Int,
    @SerialName("overs_limit") val oversLimit: Int = 20,
)

@Serializable
data class ChaseState(
    val target: Int = 0,
    val score: Int = 0,
    @SerialName("runs_needed") val runsNeeded: Int = 0,
    @SerialName("balls_remaining") val ballsRemaining: Int = 0,
    @SerialName("required_run_rate") val requiredRunRate: Double? = null,
)

@Serializable
data class ChasePrediction(
    @SerialName("chasing_team_win_probability") val probability: Double? = null,
    @SerialName("probability_percent") val probabilityPercent: Double? = null,
    val confidence: String? = null,
    val state: ChaseState? = null,
    val note: String? = null,
    @SerialName("model_version") val modelVersion: String? = null,
    val disclaimer: String? = null,
    val disclosure: String? = null,
    val limitations: List<String> = emptyList(),
)

// ------------------------------------------------ community scoring writes
@Serializable
data class CommunityMatchCreateRequest(
    val title: String,
    @SerialName("venue_text") val venueText: String = "",
    @SerialName("team1_name") val team1Name: String,
    @SerialName("team2_name") val team2Name: String,
    @SerialName("team1_players") val team1Players: List<String> = emptyList(),
    @SerialName("team2_players") val team2Players: List<String> = emptyList(),
    @SerialName("overs_limit") val oversLimit: Int = 20,
    @SerialName("scorer_name") val scorerName: String,
)

@Serializable
data class CommunityMatchCreated(
    val match: CommunityMatchItem,
    @SerialName("scorer_key") val scorerKey: String = "",
    @SerialName("scorer_key_note") val scorerKeyNote: String? = null,
)

@Serializable
data class CommunityEventRequest(
    @SerialName("client_event_id") val clientEventId: String,
    @SerialName("innings_number") val inningsNumber: Int = 1,
    @SerialName("batter_name") val batterName: String,
    @SerialName("bowler_name") val bowlerName: String,
    @SerialName("non_striker_name") val nonStrikerName: String = "",
    @SerialName("batter_runs") val batterRuns: Int = 0,
    @SerialName("extra_runs") val extraRuns: Int = 0,
    @SerialName("extra_type") val extraType: String = "",
    @SerialName("wicket_kind") val wicketKind: String = "",
    @SerialName("player_out") val playerOut: String = "",
)

@Serializable
data class CommunityEventItem(
    val id: Int = 0,
    @SerialName("client_event_id") val clientEventId: String? = null,
    @SerialName("innings_number") val inningsNumber: Int = 1,
    val over: Int = 0,
    val ball: Int = 0,
    @SerialName("over_display") val overDisplay: String? = null,
    val batter: String? = null,
    val bowler: String? = null,
    @SerialName("batter_runs") val batterRuns: Int = 0,
    @SerialName("extra_runs") val extraRuns: Int = 0,
    @SerialName("extra_type") val extraType: String? = null,
    @SerialName("wicket_kind") val wicketKind: String? = null,
    @SerialName("player_out") val playerOut: String? = null,
)

@Serializable
data class CommunityEventResponse(
    val event: CommunityEventItem? = null,
    val scorecard: CommunityScorecard? = null,
    @SerialName("idempotent_replay") val idempotentReplay: Boolean = false,
)

@Serializable
data class CommunityCorrectionRequest(
    val reason: String,
    @SerialName("batter_runs") val batterRuns: Int? = null,
    @SerialName("extra_runs") val extraRuns: Int? = null,
    @SerialName("extra_type") val extraType: String? = null,
    @SerialName("wicket_kind") val wicketKind: String? = null,
    @SerialName("player_out") val playerOut: String? = null,
)

@Serializable
data class CommunityCorrectionResponse(val scorecard: CommunityScorecard? = null)

@Serializable
data class CommunityCompleteRequest(val winner: String? = null, @SerialName("result_text") val resultText: String? = null)

@Serializable
data class CommunityActionResponse(val match: CommunityMatchItem? = null, val scorecard: CommunityScorecard? = null)

// ------------------------------------------------------- analysis (Statistics > Analysis)
@Serializable
data class PartnershipItem(
    val rank: Int = 0, val runs: Int = 0, val balls: Int = 0, val wicket: Int = 0,
    val unbroken: Boolean = false,
    val batter1: String = "", val batter2: String = "",
    val team: String = "", val opponent: String = "",
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val competition: String? = null,
)

@Serializable
data class PartnershipsResponse(val items: List<PartnershipItem> = emptyList(), val note: String? = null)

@Serializable
data class WicketAverage(
    val wicket: Int = 0,
    @SerialName("sample_size") val sampleSize: Int = 0,
    @SerialName("average_score") val averageScore: Double = 0.0,
    @SerialName("lowest_score") val lowestScore: Int = 0,
    @SerialName("highest_score") val highestScore: Int = 0,
)

@Serializable
data class CollapseItem(
    val team: String = "", val opponent: String = "", val wicket: Int = 0, val score: Int = 0,
    @SerialName("match_id") val matchId: Int = 0,
    @SerialName("match_date") val matchDate: String? = null,
    @SerialName("match_type") val matchType: String? = null,
    val competition: String? = null,
)

@Serializable
data class FallOfWicketsResponse(
    @SerialName("by_wicket") val byWicket: List<WicketAverage> = emptyList(),
    val collapses: List<CollapseItem> = emptyList(),
    val note: String? = null,
)

@Serializable
data class ChaseSummary(
    val matches: Int = 0,
    @SerialName("bat_first_won") val batFirstWon: Int = 0,
    @SerialName("chasing_won") val chasingWon: Int = 0,
    val tied: Int = 0,
    @SerialName("no_result") val noResult: Int = 0,
    @SerialName("chase_win_pct") val chaseWinPct: Double? = null,
    @SerialName("average_first_innings_total") val averageFirstInningsTotal: Double? = null,
)

@Serializable
data class ChaseTeam(
    @SerialName("team_id") val teamId: Int = 0, val team: String = "",
    @SerialName("bat_first_played") val batFirstPlayed: Int = 0,
    @SerialName("bat_first_won") val batFirstWon: Int = 0,
    @SerialName("chasing_played") val chasingPlayed: Int = 0,
    @SerialName("chasing_won") val chasingWon: Int = 0,
)

@Serializable
data class ChaseResponse(
    val summary: ChaseSummary = ChaseSummary(),
    val teams: List<ChaseTeam> = emptyList(),
    val note: String? = null,
)

@Serializable
data class RunRateOver(
    val over: Int = 0,
    @SerialName("sample_innings") val sampleInnings: Int = 0,
    @SerialName("average_runs") val averageRuns: Double = 0.0,
    @SerialName("average_score_at_end") val averageScoreAtEnd: Double = 0.0,
)

@Serializable
data class RunRateResponse(
    val overs: List<RunRateOver> = emptyList(),
    @SerialName("sample_innings") val sampleInnings: Int = 0,
    val note: String? = null,
)

@Serializable
data class TrendSeason(
    val season: String = "", val matches: Int = 0, val innings: Int = 0,
    val runs: Int = 0, val wickets: Int = 0,
    @SerialName("run_rate") val runRate: Double? = null,
    @SerialName("average_innings_score") val averageInningsScore: Double? = null,
)

@Serializable
data class TrendsResponse(val items: List<TrendSeason> = emptyList(), val note: String? = null)
