-- Migration 007: configurable ICP required-criteria + exclusion clearance.
-- Command 018-R14-R3. Non-destructive additive column.

ALTER TABLE ideal_customer_profiles ADD COLUMN required_criteria TEXT NOT NULL DEFAULT '[]';