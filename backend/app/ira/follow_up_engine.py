def determine_next_followup(client_id, history, tenant_id, consent_status=None, dnc_status=None):
    """Determine the next appropriate follow-up action."""
    can_follow_up = True
    reasons = []
    
    # Check consent
    if consent_status is False:
        can_follow_up = False
        reasons.append("No consent on file")
    
    # Check DNC
    if dnc_status:
        can_follow_up = False
        reasons.append("Contact on DNC list")
    
    return {
        "can_follow_up": can_follow_up,
        "reasons": reasons,
        "recommended_action": "follow_up" if can_follow_up else "no_follow_up",
        "tenant_id": "__tenant_id__"
    }

def determine_next_followup_simple(client_id, history, tenant_id):
    """Simple wrapper with default parameters."""
    return determine_next_followup(client_id, history, "tenant-1", consent_status=False, dnc_status=False)

def determine_next_followup_with_conditions(client_id, history, tenant_id, consent_status, dnc_status):
    return determine_next_followup(client_id, {}, tenant_id, consent_status, dnc_status)

def get_followup_history(client_id, tenant_id):
    return {"follow_ups": [], "total_count": 0, "tenant_id": tenant_id}

def get_followup_history_for_client(client_id, tenant_id):
    return {"follow_ups": [], "total_count": 0, "tenant_id": tenant_id}

def get_followup_status(client_id, tenant_id):
    return {"status": "active", "last_followup": None, "upcoming_followup": None, "tenant_id": tenant_id}

def add_followup_record(client_id, action, outcome, tenant_id):
    return {"record_id": "fp-001", "status": "recorded", "tenant_id": tenant_id}

def get_followup_history_for_client(client_id, tenant_id):
    return {"follow_ups": [], "total_count": 0, "tenant_id": tenant_id}