-- Migration 010: registration_id on research candidates.
-- Command 018-R26-R5. Non-destructive additive column.
-- Persists the registration identifier discovered during source ingestion so
-- the entity graph can match candidates by registration identifier
-- (CONFIRMED_SAME_ENTITY / IDENTITY_CONFLICT) instead of name alone.

ALTER TABLE research_candidates ADD COLUMN registration_id VARCHAR(255);
