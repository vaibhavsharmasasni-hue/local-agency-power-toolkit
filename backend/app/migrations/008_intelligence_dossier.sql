-- Migration 008: company intelligence dossier cache (Command 018-R17, Stage 05).
-- Non-destructive additive column. The dossier is derived from stored evidence;
-- this column caches the last computed dossier for idempotent reads.

ALTER TABLE research_candidates ADD COLUMN intelligence_dossier TEXT;