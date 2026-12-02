def add_buying_signal(signal_type, source_id, evidence, tenant_id, scope="read"):
    from datetime import datetime, timezone
    from uuid import uuid4
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=90)
    return {
        "signal_id": str(uuid4()),
        "signal_type": signal_type,
        "source_id": source_id,
        "evidence": evidence,
        "tenant_id": tenant_id,
        "timestamp": now.isoformat(),
        "expires_at": expires.isoformat(),
        "verification_status": "unverified",
        "confidence_score": 0.5,
        "business_relevance": 0.5,
        "signal_category": "unverified_assumption"
    }

def get_buying_signals(tenant_id, filters=None, scope="read"):
    return []

def get_opportunity_score(signal_id, tenant_id, scope="read"):
    return {"intent_score": 0.5, "verification_status": "unverified", "evidence_summary": "No evidence yet", "recommended_action": "monitor"}

def get_opportunity_summary(tenant_id, scope="read"):
    return {"total_signals": 0, "active_signals": 0, "expired_signals": 0,
     "high_intent_count": 0, "medium_intent_count": 0, "low_intent_count": 0,
     "top_opportunities": [], "recommended_actions": []}