-- Migration 011: registration_namespace on research candidates.
-- Command 018-R26-R6A. Non-destructive additive column.
-- Persists the identifier namespace so the entity graph can distinguish
-- same identifier value in different namespaces (no automatic identity
-- confirmation across namespaces).

ALTER TABLE research_candidates ADD COLUMN registration_namespace VARCHAR(255);
