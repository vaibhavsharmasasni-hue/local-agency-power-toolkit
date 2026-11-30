"""API router assembly for version 1."""

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    business_profile,
    call_history,
    client_companies,
    contacts,
    crm_activities,
    dashboard,
    deals,
    leads,
    prospect_companies,
    research_candidates,
    research_evidence,
    research_import,
    research_jobs,
    research_reviews,
    telephony,
    audit_events,
    research_monitoring,
    sales_expert,
    voice,
    product_service_intelligence,
    customer_discovery,
    solution_matching,
    conversation_intelligence,
    objection_handling,
    negotiation_intelligence,
    proposal_intelligence,
    customer_memory,
    sales_progression,
    escalation,
    campaigns,
    consent,
    scheduler,
    followup,
    simulation,
    settings,
    webhooks,
    payments,
    revenue,
    subscriptions,
    commissions,
    refunds,
    analytics,
    coaching,
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])

api_router.include_router(
    client_companies.router, prefix="/client-companies", tags=["client-companies"]
)
api_router.include_router(
    prospect_companies.router, prefix="/prospect-companies", tags=["prospect-companies"]
)
api_router.include_router(
    contacts.router, prefix="/contacts", tags=["contacts"]
)
api_router.include_router(
    leads.router, prefix="/leads", tags=["leads"]
)
api_router.include_router(
    deals.router, prefix="/deals", tags=["deals"]
)
api_router.include_router(
    crm_activities.router, prefix="/crm-activities", tags=["crm-activities"]
)
api_router.include_router(
    audit_events.router, prefix="/audit-events", tags=["audit-events"]
)
api_router.include_router(
    dashboard.router, prefix="/dashboard", tags=["dashboard"]
)
api_router.include_router(
    research_jobs.router, prefix="/research-jobs", tags=["research-jobs"]
)
api_router.include_router(
    research_candidates.router,
    prefix="/research-candidates",
    tags=["research-candidates"],
)
api_router.include_router(
    research_evidence.router,
    prefix="/research-candidates",
    tags=["research-evidence"],
)
api_router.include_router(
    research_reviews.router,
    prefix="/research-candidates",
    tags=["research-reviews"],
)
api_router.include_router(
    research_import.router,
    prefix="/research-candidates",
    tags=["research-import"],
)
api_router.include_router(
    business_profile.router,
    tags=["business-profile"],
)
api_router.include_router(
    research_monitoring.router,
    tags=["research-monitoring"],
)
api_router.include_router(
    sales_expert.router,
    prefix="/sales-expert",
    tags=["sales-expert"],
)
api_router.include_router(
    product_service_intelligence.router,
    prefix="/product-service",
    tags=["product-service"],
)
api_router.include_router(
    customer_discovery.router,
    prefix="/customer-discovery",
    tags=["customer-discovery"],
)
api_router.include_router(
    solution_matching.router,
    prefix="/solution-matching",
    tags=["solution-matching"],
)
api_router.include_router(
    conversation_intelligence.router,
    prefix="/conversation-intelligence",
    tags=["conversation-intelligence"],
)
api_router.include_router(
    objection_handling.router,
    prefix="/objection-handling",
    tags=["objection-handling"],
)
api_router.include_router(
    negotiation_intelligence.router,
    prefix="/negotiation-intelligence",
    tags=["negotiation-intelligence"],
)
api_router.include_router(
    proposal_intelligence.router,
    prefix="/proposal-intelligence",
    tags=["proposal-intelligence"],
)
api_router.include_router(
    customer_memory.router,
    tags=["customer-memory"],
)
api_router.include_router(
    sales_progression.router,
    tags=["sales-progression"],
)
api_router.include_router(
    escalation.router,
    tags=["escalations"],
)
api_router.include_router(
    voice.router, prefix="/voice", tags=["voice"]
)
api_router.include_router(
    campaigns.router, tags=["campaigns"]
)

api_router.include_router(
    consent.router, tags=["consent"]
)

api_router.include_router(
    scheduler.router, tags=["scheduler"]
)

api_router.include_router(
    followup.router, tags=["followup"]
)

api_router.include_router(
    simulation.router, tags=["simulation"]
)

api_router.include_router(
    settings.router, tags=["settings"]
)

api_router.include_router(
    webhooks.router, tags=["webhooks"]
)

api_router.include_router(
    payments.router, prefix="/payments", tags=["payments"]
)

api_router.include_router(
    revenue.router, prefix="/revenue", tags=["revenue"]
)

api_router.include_router(
    subscriptions.router, tags=["subscriptions"]
)

api_router.include_router(
    commissions.router, tags=["commissions"]
)

api_router.include_router(
    refunds.router, prefix="/refunds", tags=["refunds"]
)

api_router.include_router(
    analytics.router, prefix="/analytics", tags=["analytics"]
)

api_router.include_router(
    coaching.router, prefix="/coaching", tags=["coaching"]
)

api_router.include_router(
    telephony.router, prefix="/telephony", tags=["telephony"]
)

api_router.include_router(
    call_history.router, tags=["call-history"]
)
