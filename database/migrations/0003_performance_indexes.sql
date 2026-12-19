-- Performance indexes for scorecard-only historical imports and player cleanup.
CREATE INDEX IF NOT EXISTS ix_deliveries_non_striker ON deliveries (non_striker_id);
CREATE INDEX IF NOT EXISTS ix_deliveries_bowler ON deliveries (bowler_id);
CREATE INDEX IF NOT EXISTS ix_wickets_bowler ON wickets (bowler_id);
CREATE INDEX IF NOT EXISTS ix_batting_bowler ON batting_innings (bowler_id);
CREATE INDEX IF NOT EXISTS ix_partnerships_batter1 ON partnerships (batter1_id);
CREATE INDEX IF NOT EXISTS ix_partnerships_batter2 ON partnerships (batter2_id);
