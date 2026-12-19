-- KRIKORA 0002: player enrichment fields from Wikidata.
-- Apply with: psql -U postgres -d krikora -f database/migrations/0002_player_wikidata_fields.sql

ALTER TABLE players ADD COLUMN IF NOT EXISTS full_name VARCHAR(250);
ALTER TABLE players ADD COLUMN IF NOT EXISTS photo_url VARCHAR(500);
ALTER TABLE players ADD COLUMN IF NOT EXISTS photo_credit VARCHAR(400);
