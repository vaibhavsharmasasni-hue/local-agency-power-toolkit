-- Migration 009: immutable service context snapshot per research job.
-- Command 018-R22. Non-destructive additive column.
-- Captures the client's Business DNA services at job creation so historical
-- jobs remain reproducible even if Business DNA changes later.

ALTER TABLE research_jobs ADD COLUMN service_snapshot TEXT;