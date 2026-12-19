-- KRIKORA initial schema (PostgreSQL). Generated from backend/app/models/__init__.py.
-- Apply with: psql -U postgres -d krikora -f database/migrations/0001_initial.sql
-- Idempotent for fresh databases only (no DROP statements are issued).

CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	entity_type VARCHAR(60) NOT NULL, 
	entity_id VARCHAR(60) NOT NULL, 
	action VARCHAR(60) NOT NULL, 
	actor VARCHAR(120) NOT NULL, 
	before JSON NOT NULL, 
	after JSON NOT NULL, 
	reason VARCHAR(300) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_audit_entity ON audit_logs (entity_type, entity_id);

CREATE TABLE community_matches (
	id SERIAL NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	venue_text VARCHAR(200) NOT NULL, 
	team1_name VARCHAR(120) NOT NULL, 
	team2_name VARCHAR(120) NOT NULL, 
	team1_players JSON NOT NULL, 
	team2_players JSON NOT NULL, 
	overs_limit INTEGER NOT NULL, 
	balls_per_over INTEGER NOT NULL, 
	scorer_name VARCHAR(120) NOT NULL, 
	scorer_key_hash VARCHAR(128) NOT NULL, 
	record_type VARCHAR(30) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	published BOOLEAN NOT NULL, 
	result_text VARCHAR(250) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE competitions (
	id SERIAL NOT NULL, 
	name VARCHAR(250) NOT NULL, 
	normalized_name VARCHAR(250) NOT NULL, 
	competition_type VARCHAR(40) NOT NULL, 
	gender VARCHAR(20) NOT NULL, 
	match_types JSON NOT NULL, 
	country VARCHAR(120), 
	source_name VARCHAR(250) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);
CREATE INDEX ix_competitions_normalized_name ON competitions (normalized_name);

CREATE TABLE coverage_snapshots (
	id SERIAL NOT NULL, 
	snapshot_group VARCHAR(40) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	scope_type VARCHAR(30) NOT NULL, 
	scope_key VARCHAR(250) NOT NULL, 
	scope_label VARCHAR(300) NOT NULL, 
	earliest_match_date DATE, 
	latest_match_date DATE, 
	total_matches INTEGER NOT NULL, 
	matches_with_scorecard INTEGER NOT NULL, 
	matches_with_ball_by_ball INTEGER NOT NULL, 
	matches_partial INTEGER NOT NULL, 
	matches_verified INTEGER NOT NULL, 
	new_matches_recent INTEGER NOT NULL, 
	gap_count INTEGER NOT NULL, 
	coverage_status VARCHAR(50) NOT NULL, 
	source_slug VARCHAR(80) NOT NULL, 
	last_sync_at TIMESTAMP WITH TIME ZONE, 
	last_audit_at TIMESTAMP WITH TIME ZONE, 
	details JSON NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_coverage_scope ON coverage_snapshots (snapshot_group, scope_type, scope_key);

CREATE TABLE data_sources (
	id SERIAL NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	official_url VARCHAR(500) NOT NULL, 
	data_types JSON NOT NULL, 
	formats JSON NOT NULL, 
	competitions JSON NOT NULL, 
	countries JSON NOT NULL, 
	women_coverage TEXT NOT NULL, 
	youth_coverage TEXT NOT NULL, 
	earliest_known_date DATE, 
	latest_verified_date DATE, 
	update_frequency TEXT NOT NULL, 
	access_method TEXT NOT NULL, 
	auth_required BOOLEAN NOT NULL, 
	rate_limits TEXT NOT NULL, 
	license_name VARCHAR(200) NOT NULL, 
	license_url VARCHAR(500) NOT NULL, 
	terms_url VARCHAR(500) NOT NULL, 
	attribution_text TEXT NOT NULL, 
	bulk_download_permitted TEXT NOT NULL, 
	caching_permitted TEXT NOT NULL, 
	redistribution_permitted TEXT NOT NULL, 
	commercial_use_permitted TEXT NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	reliability TEXT NOT NULL, 
	known_gaps TEXT NOT NULL, 
	notes TEXT NOT NULL, 
	last_checked_at TIMESTAMP WITH TIME ZONE, 
	last_successful_import_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (slug)
);

CREATE TABLE players (
	id SERIAL NOT NULL, 
	cricsheet_id VARCHAR(32), 
	unique_name VARCHAR(200) NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	normalized_name VARCHAR(200) NOT NULL, 
	country VARCHAR(120), 
	batting_style VARCHAR(60), 
	bowling_style VARCHAR(60), 
	playing_role VARCHAR(80), 
	date_of_birth DATE, 
	bio TEXT, 
	identifier_sources JSON NOT NULL, 
	data_sources JSON NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_players_normalized_name ON players (normalized_name);
CREATE UNIQUE INDEX ix_players_cricsheet_id ON players (cricsheet_id);
CREATE INDEX ix_players_name ON players (name);

CREATE TABLE teams (
	id SERIAL NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	normalized_name VARCHAR(200) NOT NULL, 
	country VARCHAR(120), 
	team_type VARCHAR(40) NOT NULL, 
	identifier_sources JSON NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_teams_name ON teams (name);
CREATE UNIQUE INDEX ix_teams_normalized_name ON teams (normalized_name);

CREATE TABLE venues (
	id SERIAL NOT NULL, 
	name VARCHAR(250) NOT NULL, 
	normalized_name VARCHAR(250) NOT NULL, 
	city VARCHAR(120), 
	country VARCHAR(120), 
	identifier_sources JSON NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_venues_normalized_name ON venues (normalized_name);

CREATE TABLE community_score_events (
	id SERIAL NOT NULL, 
	community_match_id INTEGER NOT NULL, 
	client_event_id VARCHAR(64) NOT NULL, 
	innings_number INTEGER NOT NULL, 
	over_number INTEGER NOT NULL, 
	ball_in_over INTEGER NOT NULL, 
	batter_name VARCHAR(120) NOT NULL, 
	bowler_name VARCHAR(120) NOT NULL, 
	non_striker_name VARCHAR(120) NOT NULL, 
	batter_runs INTEGER NOT NULL, 
	extra_runs INTEGER NOT NULL, 
	extra_type VARCHAR(20) NOT NULL, 
	wicket_kind VARCHAR(40) NOT NULL, 
	player_out VARCHAR(120) NOT NULL, 
	voided BOOLEAN NOT NULL, 
	revision INTEGER NOT NULL, 
	created_by VARCHAR(120) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_community_event_client UNIQUE (community_match_id, client_event_id), 
	FOREIGN KEY(community_match_id) REFERENCES community_matches (id)
);
CREATE INDEX ix_community_events_match ON community_score_events (community_match_id);

CREATE TABLE competition_seasons (
	id SERIAL NOT NULL, 
	competition_id INTEGER NOT NULL, 
	season VARCHAR(40) NOT NULL, 
	start_date DATE, 
	end_date DATE, 
	matches_count INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_comp_season UNIQUE (competition_id, season), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id)
);
CREATE INDEX ix_competition_seasons_competition_id ON competition_seasons (competition_id);

CREATE TABLE coverage_gaps (
	id SERIAL NOT NULL, 
	source_slug VARCHAR(80) NOT NULL, 
	competition_id INTEGER, 
	competition_name VARCHAR(250) NOT NULL, 
	season VARCHAR(40) NOT NULL, 
	gap_type VARCHAR(50) NOT NULL, 
	description TEXT NOT NULL, 
	missing_count INTEGER NOT NULL, 
	details JSON NOT NULL, 
	detected_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	resolved BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id)
);
CREATE INDEX ix_gap_comp ON coverage_gaps (competition_id, season);

CREATE TABLE player_aliases (
	id SERIAL NOT NULL, 
	player_id INTEGER NOT NULL, 
	alias VARCHAR(200) NOT NULL, 
	normalized_alias VARCHAR(200) NOT NULL, 
	source VARCHAR(60) NOT NULL, 
	verified BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_player_alias UNIQUE (player_id, normalized_alias, source), 
	FOREIGN KEY(player_id) REFERENCES players (id)
);
CREATE INDEX ix_player_aliases_player_id ON player_aliases (player_id);
CREATE INDEX ix_player_aliases_normalized_alias ON player_aliases (normalized_alias);

CREATE TABLE source_import_runs (
	id SERIAL NOT NULL, 
	source_id INTEGER NOT NULL, 
	run_type VARCHAR(30) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	dry_run BOOLEAN NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	files_processed INTEGER NOT NULL, 
	matches_inserted INTEGER NOT NULL, 
	matches_updated INTEGER NOT NULL, 
	matches_skipped INTEGER NOT NULL, 
	matches_rejected INTEGER NOT NULL, 
	deliveries_inserted INTEGER NOT NULL, 
	warnings_count INTEGER NOT NULL, 
	errors_count INTEGER NOT NULL, 
	parameters JSON NOT NULL, 
	error_summary TEXT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(source_id) REFERENCES data_sources (id)
);

CREATE TABLE source_licenses (
	id SERIAL NOT NULL, 
	source_id INTEGER NOT NULL, 
	license_name VARCHAR(200) NOT NULL, 
	license_url VARCHAR(500) NOT NULL, 
	terms_url VARCHAR(500) NOT NULL, 
	attribution_required BOOLEAN NOT NULL, 
	attribution_text TEXT NOT NULL, 
	review_notes TEXT NOT NULL, 
	reviewed_by VARCHAR(120) NOT NULL, 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	decision VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(source_id) REFERENCES data_sources (id)
);

CREATE TABLE team_aliases (
	id SERIAL NOT NULL, 
	team_id INTEGER NOT NULL, 
	alias VARCHAR(200) NOT NULL, 
	normalized_alias VARCHAR(200) NOT NULL, 
	source VARCHAR(60) NOT NULL, 
	verified BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_team_alias UNIQUE (team_id, normalized_alias), 
	FOREIGN KEY(team_id) REFERENCES teams (id)
);
CREATE INDEX ix_team_aliases_normalized_alias ON team_aliases (normalized_alias);
CREATE INDEX ix_team_aliases_team_id ON team_aliases (team_id);

CREATE TABLE matches (
	id SERIAL NOT NULL, 
	source_id INTEGER NOT NULL, 
	source_match_id VARCHAR(80) NOT NULL, 
	source_file VARCHAR(255) NOT NULL, 
	source_url VARCHAR(500) NOT NULL, 
	license_ref VARCHAR(120) NOT NULL, 
	checksum VARCHAR(64) NOT NULL, 
	match_type VARCHAR(30) NOT NULL, 
	match_type_number INTEGER, 
	gender VARCHAR(20) NOT NULL, 
	team_type VARCHAR(30) NOT NULL, 
	season VARCHAR(40) NOT NULL, 
	competition_id INTEGER, 
	competition_season_id INTEGER, 
	event_name VARCHAR(250) NOT NULL, 
	event_match_number INTEGER, 
	event_stage VARCHAR(120) NOT NULL, 
	venue_id INTEGER, 
	venue_raw VARCHAR(250) NOT NULL, 
	city VARCHAR(120) NOT NULL, 
	match_date DATE NOT NULL, 
	dates JSON NOT NULL, 
	overs_limit INTEGER, 
	balls_per_over INTEGER NOT NULL, 
	team1_id INTEGER NOT NULL, 
	team2_id INTEGER NOT NULL, 
	toss_winner_team_id INTEGER, 
	toss_decision VARCHAR(20) NOT NULL, 
	toss_uncontested BOOLEAN NOT NULL, 
	outcome_result VARCHAR(30) NOT NULL, 
	winner_team_id INTEGER, 
	outcome_by_runs INTEGER, 
	outcome_by_wickets INTEGER, 
	outcome_by_innings INTEGER, 
	outcome_method VARCHAR(60) NOT NULL, 
	outcome_text VARCHAR(300) NOT NULL, 
	player_of_match_ids JSON NOT NULL, 
	officials JSON NOT NULL, 
	has_ball_by_ball BOOLEAN NOT NULL, 
	data_completeness VARCHAR(30) NOT NULL, 
	verification_status VARCHAR(30) NOT NULL, 
	imported_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	source_updated_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_match_source UNIQUE (source_id, source_match_id), 
	FOREIGN KEY(source_id) REFERENCES data_sources (id), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id), 
	FOREIGN KEY(competition_season_id) REFERENCES competition_seasons (id), 
	FOREIGN KEY(venue_id) REFERENCES venues (id), 
	FOREIGN KEY(team1_id) REFERENCES teams (id), 
	FOREIGN KEY(team2_id) REFERENCES teams (id), 
	FOREIGN KEY(toss_winner_team_id) REFERENCES teams (id), 
	FOREIGN KEY(winner_team_id) REFERENCES teams (id)
);
CREATE INDEX ix_matches_comp ON matches (competition_id, season);
CREATE INDEX ix_matches_competition_id ON matches (competition_id);
CREATE INDEX ix_matches_match_type ON matches (match_type);
CREATE INDEX ix_matches_date ON matches (match_date);
CREATE INDEX ix_matches_format ON matches (match_type);
CREATE INDEX ix_matches_winner_team_id ON matches (winner_team_id);
CREATE INDEX ix_matches_match_date ON matches (match_date);
CREATE INDEX ix_matches_venue_id ON matches (venue_id);

CREATE TABLE source_files (
	id SERIAL NOT NULL, 
	source_id INTEGER NOT NULL, 
	import_run_id INTEGER, 
	filename VARCHAR(255) NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	size_bytes INTEGER NOT NULL, 
	source_url VARCHAR(500) NOT NULL, 
	archive_name VARCHAR(255) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	matches_count INTEGER NOT NULL, 
	error TEXT NOT NULL, 
	downloaded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_source_file_sha UNIQUE (source_id, sha256), 
	FOREIGN KEY(source_id) REFERENCES data_sources (id), 
	FOREIGN KEY(import_run_id) REFERENCES source_import_runs (id)
);

CREATE TABLE innings (
	id SERIAL NOT NULL, 
	match_id INTEGER NOT NULL, 
	innings_number INTEGER NOT NULL, 
	batting_team_id INTEGER NOT NULL, 
	bowling_team_id INTEGER NOT NULL, 
	total_runs INTEGER NOT NULL, 
	total_wickets INTEGER NOT NULL, 
	legal_balls INTEGER NOT NULL, 
	extras JSON NOT NULL, 
	target INTEGER, 
	is_super_over BOOLEAN NOT NULL, 
	declared BOOLEAN NOT NULL, 
	forfeited BOOLEAN NOT NULL, 
	penalty_runs_pre INTEGER NOT NULL, 
	penalty_runs_post INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_innings_match_number UNIQUE (match_id, innings_number), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(batting_team_id) REFERENCES teams (id), 
	FOREIGN KEY(bowling_team_id) REFERENCES teams (id)
);
CREATE INDEX ix_innings_match_id ON innings (match_id);

CREATE TABLE match_results (
	id SERIAL NOT NULL, 
	match_id INTEGER NOT NULL, 
	result VARCHAR(30) NOT NULL, 
	winner_team_id INTEGER, 
	by_runs INTEGER, 
	by_wickets INTEGER, 
	by_innings INTEGER, 
	method VARCHAR(60) NOT NULL, 
	text VARCHAR(300) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (match_id), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(winner_team_id) REFERENCES teams (id)
);

CREATE TABLE batting_innings (
	id SERIAL NOT NULL, 
	match_id INTEGER NOT NULL, 
	innings_id INTEGER NOT NULL, 
	innings_number INTEGER NOT NULL, 
	player_id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	opponent_team_id INTEGER NOT NULL, 
	match_type VARCHAR(30) NOT NULL, 
	gender VARCHAR(20) NOT NULL, 
	competition_id INTEGER, 
	venue_id INTEGER, 
	match_date DATE NOT NULL, 
	position INTEGER NOT NULL, 
	runs INTEGER NOT NULL, 
	balls INTEGER NOT NULL, 
	fours INTEGER NOT NULL, 
	sixes INTEGER NOT NULL, 
	dots INTEGER NOT NULL, 
	not_out BOOLEAN NOT NULL, 
	dismissal_kind VARCHAR(40) NOT NULL, 
	bowler_id INTEGER, 
	fielder_ids JSON NOT NULL, 
	batted BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_batting_innings_player UNIQUE (innings_id, player_id), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(innings_id) REFERENCES innings (id), 
	FOREIGN KEY(player_id) REFERENCES players (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	FOREIGN KEY(opponent_team_id) REFERENCES teams (id)
);
CREATE INDEX ix_batting_player ON batting_innings (player_id);
CREATE INDEX ix_batting_match ON batting_innings (match_id);

CREATE TABLE bowling_innings (
	id SERIAL NOT NULL, 
	match_id INTEGER NOT NULL, 
	innings_id INTEGER NOT NULL, 
	innings_number INTEGER NOT NULL, 
	player_id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	opponent_team_id INTEGER NOT NULL, 
	match_type VARCHAR(30) NOT NULL, 
	gender VARCHAR(20) NOT NULL, 
	competition_id INTEGER, 
	venue_id INTEGER, 
	match_date DATE NOT NULL, 
	balls INTEGER NOT NULL, 
	runs_conceded INTEGER NOT NULL, 
	wickets INTEGER NOT NULL, 
	maidens INTEGER NOT NULL, 
	dots INTEGER NOT NULL, 
	wides INTEGER NOT NULL, 
	noballs INTEGER NOT NULL, 
	fours_conceded INTEGER NOT NULL, 
	sixes_conceded INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_bowling_innings_player UNIQUE (innings_id, player_id), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(innings_id) REFERENCES innings (id), 
	FOREIGN KEY(player_id) REFERENCES players (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	FOREIGN KEY(opponent_team_id) REFERENCES teams (id)
);
CREATE INDEX ix_bowling_player ON bowling_innings (player_id);
CREATE INDEX ix_bowling_match ON bowling_innings (match_id);

CREATE TABLE deliveries (
	id SERIAL NOT NULL, 
	match_id INTEGER NOT NULL, 
	innings_id INTEGER NOT NULL, 
	innings_number INTEGER NOT NULL, 
	over_number INTEGER NOT NULL, 
	ball_in_over INTEGER NOT NULL, 
	actual_delivery INTEGER, 
	batter_id INTEGER NOT NULL, 
	non_striker_id INTEGER NOT NULL, 
	bowler_id INTEGER NOT NULL, 
	batter_runs INTEGER NOT NULL, 
	extra_runs INTEGER NOT NULL, 
	total_runs INTEGER NOT NULL, 
	extras JSON NOT NULL, 
	is_wide BOOLEAN NOT NULL, 
	is_noball BOOLEAN NOT NULL, 
	is_bye BOOLEAN NOT NULL, 
	is_legbye BOOLEAN NOT NULL, 
	is_penalty BOOLEAN NOT NULL, 
	is_legal BOOLEAN NOT NULL, 
	fielder_ids JSON NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(innings_id) REFERENCES innings (id), 
	FOREIGN KEY(batter_id) REFERENCES players (id), 
	FOREIGN KEY(non_striker_id) REFERENCES players (id), 
	FOREIGN KEY(bowler_id) REFERENCES players (id)
);
CREATE INDEX ix_deliveries_innings ON deliveries (innings_id, over_number, ball_in_over);
CREATE INDEX ix_deliveries_batter_bowler ON deliveries (batter_id, bowler_id);
CREATE INDEX ix_deliveries_match ON deliveries (match_id);

CREATE TABLE partnerships (
	id SERIAL NOT NULL, 
	match_id INTEGER NOT NULL, 
	innings_id INTEGER NOT NULL, 
	innings_number INTEGER NOT NULL, 
	wicket_number INTEGER NOT NULL, 
	batter1_id INTEGER NOT NULL, 
	batter2_id INTEGER NOT NULL, 
	runs INTEGER NOT NULL, 
	balls INTEGER NOT NULL, 
	start_over FLOAT NOT NULL, 
	end_over FLOAT NOT NULL, 
	unbroken BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(innings_id) REFERENCES innings (id), 
	FOREIGN KEY(batter1_id) REFERENCES players (id), 
	FOREIGN KEY(batter2_id) REFERENCES players (id)
);
CREATE INDEX ix_partnership_match ON partnerships (match_id);

CREATE TABLE wickets (
	id SERIAL NOT NULL, 
	match_id INTEGER NOT NULL, 
	innings_id INTEGER NOT NULL, 
	innings_number INTEGER NOT NULL, 
	delivery_id INTEGER, 
	over_number INTEGER NOT NULL, 
	ball_in_over INTEGER NOT NULL, 
	player_out_id INTEGER NOT NULL, 
	kind VARCHAR(40) NOT NULL, 
	bowler_id INTEGER, 
	fielder_ids JSON NOT NULL, 
	batter_credited BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(innings_id) REFERENCES innings (id), 
	FOREIGN KEY(delivery_id) REFERENCES deliveries (id), 
	FOREIGN KEY(player_out_id) REFERENCES players (id), 
	FOREIGN KEY(bowler_id) REFERENCES players (id)
);
CREATE INDEX ix_wickets_match ON wickets (match_id);
CREATE INDEX ix_wickets_player ON wickets (player_out_id);
CREATE INDEX ix_wickets_innings_id ON wickets (innings_id);
