"""API router assembly for version 1."""

from fastapi import APIRouter

from app.api.v1 import (
    client_companies,
    contacts,
    crm_activities,
    dashboard,
    deals,
    leads,
    prospect_companies,
    audit_events,
)

api_router = APIRouter()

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
