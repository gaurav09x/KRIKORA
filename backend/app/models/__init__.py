"""SQLAlchemy ORM models for KRIKORA.

Raw source metadata, normalized match data, derived/intermediate records and
community records are kept in separate tables.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


# --------------------------------------------------------------------------
# Source / provenance
# --------------------------------------------------------------------------
class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    official_url: Mapped[str] = mapped_column(String(500), nullable=False)
    data_types: Mapped[list] = mapped_column(JSON, default=list)
    formats: Mapped[list] = mapped_column(JSON, default=list)
    competitions: Mapped[list] = mapped_column(JSON, default=list)
    countries: Mapped[list] = mapped_column(JSON, default=list)
    women_coverage: Mapped[str] = mapped_column(Text, default="unknown")
    youth_coverage: Mapped[str] = mapped_column(Text, default="unknown")
    earliest_known_date: Mapped[date | None] = mapped_column(Date)
    latest_verified_date: Mapped[date | None] = mapped_column(Date)
    update_frequency: Mapped[str] = mapped_column(Text, default="unknown")
    access_method: Mapped[str] = mapped_column(Text, default="unknown")
    auth_required: Mapped[bool] = mapped_column(Boolean, default=False)
    rate_limits: Mapped[str] = mapped_column(Text, default="")
    license_name: Mapped[str] = mapped_column(String(200), default="unknown")
    license_url: Mapped[str] = mapped_column(String(500), default="")
    terms_url: Mapped[str] = mapped_column(String(500), default="")
    attribution_text: Mapped[str] = mapped_column(Text, default="")
    bulk_download_permitted: Mapped[str] = mapped_column(Text, default="unknown")
    caching_permitted: Mapped[str] = mapped_column(Text, default="unknown")
    redistribution_permitted: Mapped[str] = mapped_column(Text, default="unknown")
    commercial_use_permitted: Mapped[str] = mapped_column(Text, default="unknown")
    status: Mapped[str] = mapped_column(String(30), default="REVIEW_REQUIRED")
    reliability: Mapped[str] = mapped_column(Text, default="unknown")
    known_gaps: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_successful_import_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SourceLicense(Base):
    __tablename__ = "source_licenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    license_name: Mapped[str] = mapped_column(String(200), nullable=False)
    license_url: Mapped[str] = mapped_column(String(500), nullable=False)
    terms_url: Mapped[str] = mapped_column(String(500), default="")
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=True)
    attribution_text: Mapped[str] = mapped_column(Text, default="")
    review_notes: Mapped[str] = mapped_column(Text, default="")
    reviewed_by: Mapped[str] = mapped_column(String(120), default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision: Mapped[str] = mapped_column(String(30), default="REVIEW_REQUIRED")


class SourceImportRun(Base):
    __tablename__ = "source_import_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    run_type: Mapped[str] = mapped_column(String(30), default="FULL")
    status: Mapped[str] = mapped_column(String(30), default="RUNNING")
    dry_run: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    files_processed: Mapped[int] = mapped_column(Integer, default=0)
    matches_inserted: Mapped[int] = mapped_column(Integer, default=0)
    matches_updated: Mapped[int] = mapped_column(Integer, default=0)
    matches_skipped: Mapped[int] = mapped_column(Integer, default=0)
    matches_rejected: Mapped[int] = mapped_column(Integer, default=0)
    deliveries_inserted: Mapped[int] = mapped_column(Integer, default=0)
    warnings_count: Mapped[int] = mapped_column(Integer, default=0)
    errors_count: Mapped[int] = mapped_column(Integer, default=0)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict)
    error_summary: Mapped[str] = mapped_column(Text, default="")


class SourceFile(Base):
    __tablename__ = "source_files"
    __table_args__ = (UniqueConstraint("source_id", "sha256", name="uq_source_file_sha"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    import_run_id: Mapped[int | None] = mapped_column(ForeignKey("source_import_runs.id"))
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    source_url: Mapped[str] = mapped_column(String(500), default="")
    archive_name: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(30), default="IMPORTED")
    matches_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    downloaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# --------------------------------------------------------------------------
# Entities
# --------------------------------------------------------------------------
class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cricsheet_id: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    unique_name: Mapped[str] = mapped_column(String(200), default="")
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    country: Mapped[str | None] = mapped_column(String(120))
    full_name: Mapped[str | None] = mapped_column(String(250))
    photo_url: Mapped[str | None] = mapped_column(String(500))
    photo_credit: Mapped[str | None] = mapped_column(String(400))
    batting_style: Mapped[str | None] = mapped_column(String(60))
    bowling_style: Mapped[str | None] = mapped_column(String(60))
    playing_role: Mapped[str | None] = mapped_column(String(80))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    bio: Mapped[str | None] = mapped_column(Text)
    identifier_sources: Mapped[dict] = mapped_column(JSON, default=dict)
    data_sources: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    aliases: Mapped[list["PlayerAlias"]] = relationship(back_populates="player", cascade="all, delete-orphan")


class PlayerAlias(Base):
    __tablename__ = "player_aliases"
    __table_args__ = (UniqueConstraint("player_id", "normalized_alias", "source", name="uq_player_alias"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False, index=True)
    alias: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_alias: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(60), default="cricsheet")
    verified: Mapped[bool] = mapped_column(Boolean, default=True)

    player: Mapped[Player] = relationship(back_populates="aliases")


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True, index=True)
    country: Mapped[str | None] = mapped_column(String(120))
    team_type: Mapped[str] = mapped_column(String(40), default="international")
    identifier_sources: Mapped[dict] = mapped_column(JSON, default=dict)


class TeamAlias(Base):
    __tablename__ = "team_aliases"
    __table_args__ = (UniqueConstraint("team_id", "normalized_alias", name="uq_team_alias"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False, index=True)
    alias: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_alias: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(60), default="cricsheet")
    verified: Mapped[bool] = mapped_column(Boolean, default=True)


class Venue(Base):
    __tablename__ = "venues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(250), nullable=False, unique=True, index=True)
    city: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(120))
    identifier_sources: Mapped[dict] = mapped_column(JSON, default=dict)


class Competition(Base):
    __tablename__ = "competitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False, unique=True)
    normalized_name: Mapped[str] = mapped_column(String(250), nullable=False, index=True)
    competition_type: Mapped[str] = mapped_column(String(40), default="international")
    gender: Mapped[str] = mapped_column(String(20), default="unknown")
    match_types: Mapped[list] = mapped_column(JSON, default=list)
    country: Mapped[str | None] = mapped_column(String(120))
    source_name: Mapped[str] = mapped_column(String(250), default="cricsheet")

    seasons: Mapped[list["CompetitionSeason"]] = relationship(back_populates="competition", cascade="all, delete-orphan")


class CompetitionSeason(Base):
    __tablename__ = "competition_seasons"
    __table_args__ = (UniqueConstraint("competition_id", "season", name="uq_comp_season"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    competition_id: Mapped[int] = mapped_column(ForeignKey("competitions.id"), nullable=False, index=True)
    season: Mapped[str] = mapped_column(String(40), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    matches_count: Mapped[int] = mapped_column(Integer, default=0)

    competition: Mapped[Competition] = relationship(back_populates="seasons")


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("source_id", "source_match_id", name="uq_match_source"),
        Index("ix_matches_date", "match_date"),
        Index("ix_matches_format", "match_type"),
        Index("ix_matches_comp", "competition_id", "season"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    source_match_id: Mapped[str] = mapped_column(String(80), nullable=False)
    source_file: Mapped[str] = mapped_column(String(255), default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")
    license_ref: Mapped[str] = mapped_column(String(120), default="")
    checksum: Mapped[str] = mapped_column(String(64), default="")

    match_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    match_type_number: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(String(20), default="unknown")
    team_type: Mapped[str] = mapped_column(String(30), default="international")
    season: Mapped[str] = mapped_column(String(40), default="")
    competition_id: Mapped[int | None] = mapped_column(ForeignKey("competitions.id"), index=True)
    competition_season_id: Mapped[int | None] = mapped_column(ForeignKey("competition_seasons.id"))
    event_name: Mapped[str] = mapped_column(String(250), default="")
    event_match_number: Mapped[int | None] = mapped_column(Integer)
    event_stage: Mapped[str] = mapped_column(String(120), default="")
    venue_id: Mapped[int | None] = mapped_column(ForeignKey("venues.id"), index=True)
    venue_raw: Mapped[str] = mapped_column(String(250), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    match_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    dates: Mapped[list] = mapped_column(JSON, default=list)
    overs_limit: Mapped[int | None] = mapped_column(Integer)
    balls_per_over: Mapped[int] = mapped_column(Integer, default=6)

    team1_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    team2_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    toss_winner_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"))
    toss_decision: Mapped[str] = mapped_column(String(20), default="")
    toss_uncontested: Mapped[bool] = mapped_column(Boolean, default=False)

    outcome_result: Mapped[str] = mapped_column(String(30), default="unknown")
    winner_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), index=True)
    outcome_by_runs: Mapped[int | None] = mapped_column(Integer)
    outcome_by_wickets: Mapped[int | None] = mapped_column(Integer)
    outcome_by_innings: Mapped[int | None] = mapped_column(Integer)
    outcome_method: Mapped[str] = mapped_column(String(60), default="")
    outcome_text: Mapped[str] = mapped_column(String(300), default="")
    player_of_match_ids: Mapped[list] = mapped_column(JSON, default=list)
    officials: Mapped[dict] = mapped_column(JSON, default=dict)

    has_ball_by_ball: Mapped[bool] = mapped_column(Boolean, default=False)
    data_completeness: Mapped[str] = mapped_column(String(30), default="FULL_SCORECARD")
    verification_status: Mapped[str] = mapped_column(String(30), default="SOURCE_VERIFIED")
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MatchResult(Base):
    __tablename__ = "match_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"), nullable=False, unique=True)
    result: Mapped[str] = mapped_column(String(30), default="unknown")
    winner_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"))
    by_runs: Mapped[int | None] = mapped_column(Integer)
    by_wickets: Mapped[int | None] = mapped_column(Integer)
    by_innings: Mapped[int | None] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(60), default="")
    text: Mapped[str] = mapped_column(String(300), default="")


class Innings(Base):
    __tablename__ = "innings"
    __table_args__ = (UniqueConstraint("match_id", "innings_number", name="uq_innings_match_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"), nullable=False, index=True)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batting_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    bowling_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, default=0)
    total_wickets: Mapped[int] = mapped_column(Integer, default=0)
    legal_balls: Mapped[int] = mapped_column(Integer, default=0)
    extras: Mapped[dict] = mapped_column(JSON, default=dict)
    target: Mapped[int | None] = mapped_column(Integer)
    is_super_over: Mapped[bool] = mapped_column(Boolean, default=False)
    declared: Mapped[bool] = mapped_column(Boolean, default=False)
    forfeited: Mapped[bool] = mapped_column(Boolean, default=False)
    penalty_runs_pre: Mapped[int] = mapped_column(Integer, default=0)
    penalty_runs_post: Mapped[int] = mapped_column(Integer, default=0)


class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        Index("ix_deliveries_innings", "innings_id", "over_number", "ball_in_over"),
        Index("ix_deliveries_batter_bowler", "batter_id", "bowler_id"),
        Index("ix_deliveries_match", "match_id"),
        Index("ix_deliveries_non_striker", "non_striker_id"),
        Index("ix_deliveries_bowler", "bowler_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"), nullable=False)
    innings_id: Mapped[int] = mapped_column(ForeignKey("innings.id"), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_in_over: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_delivery: Mapped[int | None] = mapped_column(Integer)
    batter_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    non_striker_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    bowler_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    batter_runs: Mapped[int] = mapped_column(Integer, default=0)
    extra_runs: Mapped[int] = mapped_column(Integer, default=0)
    total_runs: Mapped[int] = mapped_column(Integer, default=0)
    extras: Mapped[dict] = mapped_column(JSON, default=dict)
    is_wide: Mapped[bool] = mapped_column(Boolean, default=False)
    is_noball: Mapped[bool] = mapped_column(Boolean, default=False)
    is_bye: Mapped[bool] = mapped_column(Boolean, default=False)
    is_legbye: Mapped[bool] = mapped_column(Boolean, default=False)
    is_penalty: Mapped[bool] = mapped_column(Boolean, default=False)
    is_legal: Mapped[bool] = mapped_column(Boolean, default=True)
    fielder_ids: Mapped[list] = mapped_column(JSON, default=list)


class Wicket(Base):
    __tablename__ = "wickets"
    __table_args__ = (Index("ix_wickets_match", "match_id"), Index("ix_wickets_player", "player_out_id"),
                      Index("ix_wickets_bowler", "bowler_id"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"), nullable=False)
    innings_id: Mapped[int] = mapped_column(ForeignKey("innings.id"), nullable=False, index=True)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_id: Mapped[int | None] = mapped_column(ForeignKey("deliveries.id"))
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_in_over: Mapped[int] = mapped_column(Integer, nullable=False)
    player_out_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    bowler_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"))
    fielder_ids: Mapped[list] = mapped_column(JSON, default=list)
    batter_credited: Mapped[bool] = mapped_column(Boolean, default=False)


class BattingInnings(Base):
    __tablename__ = "batting_innings"
    __table_args__ = (
        Index("ix_batting_player", "player_id"),
        Index("ix_batting_match", "match_id"),
        Index("ix_batting_bowler", "bowler_id"),
        UniqueConstraint("innings_id", "player_id", name="uq_batting_innings_player"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"), nullable=False)
    innings_id: Mapped[int] = mapped_column(ForeignKey("innings.id"), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    opponent_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    match_type: Mapped[str] = mapped_column(String(30), nullable=False)
    gender: Mapped[str] = mapped_column(String(20), default="unknown")
    competition_id: Mapped[int | None] = mapped_column(Integer)
    venue_id: Mapped[int | None] = mapped_column(Integer)
    match_date: Mapped[date] = mapped_column(Date, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0)
    runs: Mapped[int] = mapped_column(Integer, default=0)
    balls: Mapped[int] = mapped_column(Integer, default=0)
    fours: Mapped[int] = mapped_column(Integer, default=0)
    sixes: Mapped[int] = mapped_column(Integer, default=0)
    dots: Mapped[int] = mapped_column(Integer, default=0)
    not_out: Mapped[bool] = mapped_column(Boolean, default=False)
    dismissal_kind: Mapped[str] = mapped_column(String(40), default="")
    bowler_id: Mapped[int | None] = mapped_column(Integer)
    fielder_ids: Mapped[list] = mapped_column(JSON, default=list)
    batted: Mapped[bool] = mapped_column(Boolean, default=True)


class BowlingInnings(Base):
    __tablename__ = "bowling_innings"
    __table_args__ = (
        Index("ix_bowling_player", "player_id"),
        Index("ix_bowling_match", "match_id"),
        UniqueConstraint("innings_id", "player_id", name="uq_bowling_innings_player"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"), nullable=False)
    innings_id: Mapped[int] = mapped_column(ForeignKey("innings.id"), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    opponent_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    match_type: Mapped[str] = mapped_column(String(30), nullable=False)
    gender: Mapped[str] = mapped_column(String(20), default="unknown")
    competition_id: Mapped[int | None] = mapped_column(Integer)
    venue_id: Mapped[int | None] = mapped_column(Integer)
    match_date: Mapped[date] = mapped_column(Date, nullable=False)
    balls: Mapped[int] = mapped_column(Integer, default=0)
    runs_conceded: Mapped[int] = mapped_column(Integer, default=0)
    wickets: Mapped[int] = mapped_column(Integer, default=0)
    maidens: Mapped[int] = mapped_column(Integer, default=0)
    dots: Mapped[int] = mapped_column(Integer, default=0)
    wides: Mapped[int] = mapped_column(Integer, default=0)
    noballs: Mapped[int] = mapped_column(Integer, default=0)
    fours_conceded: Mapped[int] = mapped_column(Integer, default=0)
    sixes_conceded: Mapped[int] = mapped_column(Integer, default=0)


class Partnership(Base):
    __tablename__ = "partnerships"
    __table_args__ = (Index("ix_partnership_match", "match_id"), Index("ix_partnerships_batter1", "batter1_id"),
                      Index("ix_partnerships_batter2", "batter2_id"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"), nullable=False)
    innings_id: Mapped[int] = mapped_column(ForeignKey("innings.id"), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    wicket_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batter1_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    batter2_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    runs: Mapped[int] = mapped_column(Integer, default=0)
    balls: Mapped[int] = mapped_column(Integer, default=0)
    start_over: Mapped[float] = mapped_column(Float, default=0.0)
    end_over: Mapped[float] = mapped_column(Float, default=0.0)
    unbroken: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------------------------
# Coverage
# --------------------------------------------------------------------------
class CoverageSnapshot(Base):
    __tablename__ = "coverage_snapshots"
    __table_args__ = (Index("ix_coverage_scope", "snapshot_group", "scope_type", "scope_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_group: Mapped[str] = mapped_column(String(40), nullable=False, default="latest")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    scope_type: Mapped[str] = mapped_column(String(30), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(250), nullable=False, default="all")
    scope_label: Mapped[str] = mapped_column(String(300), default="")
    earliest_match_date: Mapped[date | None] = mapped_column(Date)
    latest_match_date: Mapped[date | None] = mapped_column(Date)
    total_matches: Mapped[int] = mapped_column(Integer, default=0)
    matches_with_scorecard: Mapped[int] = mapped_column(Integer, default=0)
    matches_with_ball_by_ball: Mapped[int] = mapped_column(Integer, default=0)
    matches_partial: Mapped[int] = mapped_column(Integer, default=0)
    matches_verified: Mapped[int] = mapped_column(Integer, default=0)
    new_matches_recent: Mapped[int] = mapped_column(Integer, default=0)
    gap_count: Mapped[int] = mapped_column(Integer, default=0)
    coverage_status: Mapped[str] = mapped_column(String(50), default="NOT_VERIFIED")
    source_slug: Mapped[str] = mapped_column(String(80), default="")
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_audit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class CoverageGap(Base):
    __tablename__ = "coverage_gaps"
    __table_args__ = (Index("ix_gap_comp", "competition_id", "season"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_slug: Mapped[str] = mapped_column(String(80), default="cricsheet")
    competition_id: Mapped[int | None] = mapped_column(ForeignKey("competitions.id"))
    competition_name: Mapped[str] = mapped_column(String(250), default="")
    season: Mapped[str] = mapped_column(String(40), default="")
    gap_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    missing_count: Mapped[int] = mapped_column(Integer, default=0)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------------------------
# Community scoring (kept strictly separate from official data)
# --------------------------------------------------------------------------
class CommunityMatch(Base):
    __tablename__ = "community_matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    venue_text: Mapped[str] = mapped_column(String(200), default="")
    team1_name: Mapped[str] = mapped_column(String(120), nullable=False)
    team2_name: Mapped[str] = mapped_column(String(120), nullable=False)
    team1_players: Mapped[list] = mapped_column(JSON, default=list)
    team2_players: Mapped[list] = mapped_column(JSON, default=list)
    overs_limit: Mapped[int] = mapped_column(Integer, default=20)
    balls_per_over: Mapped[int] = mapped_column(Integer, default=6)
    scorer_name: Mapped[str] = mapped_column(String(120), default="")
    scorer_key_hash: Mapped[str] = mapped_column(String(128), default="")
    record_type: Mapped[str] = mapped_column(String(30), default="COMMUNITY_UNVERIFIED")
    status: Mapped[str] = mapped_column(String(20), default="IN_PROGRESS")
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    result_text: Mapped[str] = mapped_column(String(250), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CommunityScoreEvent(Base):
    __tablename__ = "community_score_events"
    __table_args__ = (
        UniqueConstraint("community_match_id", "client_event_id", name="uq_community_event_client"),
        Index("ix_community_events_match", "community_match_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    community_match_id: Mapped[int] = mapped_column(ForeignKey("community_matches.id"), nullable=False)
    client_event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, default=1)
    over_number: Mapped[int] = mapped_column(Integer, default=0)
    ball_in_over: Mapped[int] = mapped_column(Integer, default=1)
    batter_name: Mapped[str] = mapped_column(String(120), nullable=False)
    bowler_name: Mapped[str] = mapped_column(String(120), nullable=False)
    non_striker_name: Mapped[str] = mapped_column(String(120), default="")
    batter_runs: Mapped[int] = mapped_column(Integer, default=0)
    extra_runs: Mapped[int] = mapped_column(Integer, default=0)
    extra_type: Mapped[str] = mapped_column(String(20), default="")
    wicket_kind: Mapped[str] = mapped_column(String(40), default="")
    player_out: Mapped[str] = mapped_column(String(120), default="")
    voided: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(60), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    actor: Mapped[str] = mapped_column(String(120), default="")
    before: Mapped[dict] = mapped_column(JSON, default=dict)
    after: Mapped[dict] = mapped_column(JSON, default=dict)
    reason: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# --------------------------------------------------------------------------
# Expansion features: user-owned content and interactive records
# --------------------------------------------------------------------------
class DreamTeam(Base):
    """User-built Dream XI (hypothetical content; separate from match data)."""
    __tablename__ = "dream_teams"
    __table_args__ = (Index("ix_dream_teams_owner", "owner_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    owner_key: Mapped[str] = mapped_column(String(80), default="local", nullable=False)
    format: Mapped[str | None] = mapped_column(String(20))
    era_from: Mapped[int | None] = mapped_column(Integer)
    era_to: Mapped[int | None] = mapped_column(Integer)
    country_filter: Mapped[str | None] = mapped_column(String(60))
    captain_player_id: Mapped[int | None] = mapped_column(Integer)
    vice_captain_player_id: Mapped[int | None] = mapped_column(Integer)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DreamTeamPlayer(Base):
    __tablename__ = "dream_team_players"
    __table_args__ = (
        Index("ix_dream_team_players_team", "team_id"),
        UniqueConstraint("team_id", "player_id", name="uq_dream_team_player"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("dream_teams.id"), nullable=False)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(30), default="batter")
    bowling_type: Mapped[str] = mapped_column(String(20), default="unknown")
    slot: Mapped[int] = mapped_column(Integer, default=0)


class UserFavorite(Base):
    """Saved favourites for the personal cricket universe (client identifies by owner_key)."""
    __tablename__ = "user_favorites"
    __table_args__ = (
        Index("ix_user_favorites_owner", "owner_key"),
        UniqueConstraint("owner_key", "entity_type", "entity_id", name="uq_user_favorite"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_key: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserChallengeAttempt(Base):
    __tablename__ = "user_challenge_attempts"
    __table_args__ = (Index("ix_challenge_attempts_owner", "owner_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_key: Mapped[str] = mapped_column(String(80), nullable=False)
    challenge_date: Mapped[date] = mapped_column(Date, nullable=False)
    challenge_key: Mapped[str] = mapped_column(String(40), nullable=False)
    challenge_id: Mapped[str] = mapped_column(String(80), nullable=False)
    correct: Mapped[bool] = mapped_column(Boolean, default=False)
    answer_given: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
