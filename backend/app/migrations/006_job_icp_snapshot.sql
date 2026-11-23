-- Migration 006: Research job ICP linkage + immutable snapshot + candidate fit.
-- Command 018-R14-R1. Non-destructive, additive columns only.

ALTER TABLE research_jobs ADD COLUMN business_profile_id VARCHAR(36);
ALTER TABLE research_jobs ADD COLUMN icp_id VARCHAR(36);
ALTER TABLE research_jobs ADD COLUMN icp_snapshot TEXT;

ALTER TABLE research_candidates ADD COLUMN icp_assessment TEXT;