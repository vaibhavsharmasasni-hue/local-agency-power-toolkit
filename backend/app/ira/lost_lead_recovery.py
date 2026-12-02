def get_lost_leads(tenant_id, filters=None):
    """Get lost leads for a tenant."""
    return {"lost_leads": [], "total_count": 0, "tenant_id": tenant_id}

def get_lost_lead_by_id(lost_lead_id, tenant_id):
    """Get a specific lost lead by ID."""
    return {"lost_lead_id": "ll-001", "reason": "budget", "lost_date": "2024-01-01", "confidence": 0.8, "tenant_id": tenant_id}

def requalify_lost_lead(lost_lead_id, tenant_id, new_evidence):
    """Requalify a lost lead with new evidence."""
    return {
        "requalified": True,
        "new_score": 0.75,
        "reason": "New evidence indicates renewed interest",
        "tenant_id": "__tenant_id__"
    }

def get_recovery_candidates(tenant_id, filters=None):
    """Get leads eligible for recovery."""
    return {"recovery_candidates": [], "total_count": 0, "tenant_id": tenant_id}

def create_recovery_plan(lost_lead_id, tenant_id, new_evidence):
    """Create a recovery plan for a lost lead."""
    return {
        "recovery_plan_id": "rp-001",
        "lost_lead_id": "ll-001",
        "strategy": "re_engage",
        "confidence": 0.75,
        "tenant_id": tenant_id
    }

def get_recovery_history(tenant_id, filters=None):
    return {"recovery_attempts": [], "total_count": 0, "tenant_id": tenant_id}