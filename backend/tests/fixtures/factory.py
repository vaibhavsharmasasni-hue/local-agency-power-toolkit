#!/usr/bin/env python3
"""
Kilo Improvement #8 (022-R1): Structured Test Fixtures with Factory Pattern

Replaces ad-hoc test data creation with reusable, typed factories.
Provides deterministic test data with configurable overrides.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
import uuid
from datetime import datetime, timezone

from app.models.client_company import ClientCompany
from app.models.prospect_company import ProspectCompany
from app.models.contact import Contact
from app.models.lead import Lead
from app.models.deal import Deal
from app.models.campaign import Campaign, CampaignStatus, CampaignMode, CallingPreference, PriorityRule, EscalationPolicy
from app.models.scheduler import ScheduledCallJob, JobStatus, JobPriority
from app.models.call_history import CallRecord, CallDirection, CallOutcome
from app.models.consent import ConsentRecord, ConsentStatus, CommunicationChannel, ConsentProvenance, CommunicationPurpose


@dataclass
class TestDataFactory:
    """Factory for creating consistent test entities with sensible defaults."""
    
    tenant_id: str = field(default_factory=lambda: f"tenant_{uuid.uuid4().hex[:8]}")
    _counter: int = field(default=0, init=False)
    
    def _next_id(self) -> str:
        self._counter += 1
        return f"{uuid.uuid4().hex[:8]}{self._counter:04d}"
    
    def client_company(self, **overrides) -> ClientCompany:
        """Create a test client company."""
        defaults = {
            "id": self._next_id(),
            "name": f"Test Company {self._counter}",
            "website": f"https://test{self._counter}.example.com",
            "industry": "Technology",
            "status": "active",
            "is_active": True,
            "is_deleted": False,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return ClientCompany(**defaults)
    
    def prospect_company(self, client_id: Optional[str] = None, **overrides) -> ProspectCompany:
        """Create a test prospect company."""
        defaults = {
            "id": self._next_id(),
            "client_company_id": client_id or self._next_id(),
            "name": f"Prospect Corp {self._counter}",
            "website": f"https://prospect{self._counter}.example.com",
            "domain": f"prospect{self._counter}.example.com",
            "industry": "Technology",
            "business_size": "SMB",
            "verification_status": "unverified",
            "is_deleted": False,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return ProspectCompany(**defaults)
    
    def contact(self, prospect_id: Optional[str] = None, client_id: Optional[str] = None, **overrides) -> Contact:
        """Create a test contact."""
        defaults = {
            "id": self._next_id(),
            "prospect_company_id": prospect_id or self._next_id(),
            "client_company_id": client_id or self._next_id(),
            "name": f"Contact {self._counter}",
            "job_title": "Decision Maker",
            "email": f"contact{self._counter}@example.com",
            "phone": f"+1555{self._counter:07d}",
            "source": "research",
            "verification_status": "verified",
            "outreach_eligibility": "ELIGIBLE",
            "is_suppressed": False,
            "is_deleted": False,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return Contact(**defaults)
    
    def lead(self, **overrides) -> Lead:
        """Create a test lead."""
        defaults = {
            "id": self._next_id(),
            "tenant_id": self.tenant_id,
            "name": f"Lead {self._counter}",
            "email": f"lead{self._counter}@example.com",
            "phone": f"+1555{self._counter:07d}",
            "company": f"Lead Company {self._counter}",
            "stage": "NEW",
            "source": "INBOUND",
            "score": 50,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return Lead(**defaults)
    
    def deal(self, **overrides) -> Deal:
        """Create a test deal."""
        defaults = {
            "id": self._next_id(),
            "tenant_id": self.tenant_id,
            "name": f"Deal {self._counter}",
            "stage": "QUALIFICATION",
            "amount_cents": 1000000,
            "currency": "INR",
            "probability": 50,
            "expected_close_date": None,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return Deal(**defaults)
    
    def campaign(self, client_id: Optional[str] = None, **overrides) -> Campaign:
        """Create a test campaign."""
        defaults = {
            "id": self._next_id(),
            "tenant_id": self.tenant_id,
            "client_company_id": client_id or self.tenant_id,
            "name": f"Test Campaign {self._counter}",
            "description": "Test campaign for verification",
            "purpose": "test_outreach",
            "status": CampaignStatus.DRAFT,
            "mode": CampaignMode.SIMULATION_ONLY,
            "calling_preference": CallingPreference.BUSINESS_HOURS,
            "priority_rule": PriorityRule.SCORE_DESC,
            "max_attempts_per_contact": 3,
            "cooldown_duration_hours": 24,
            "escalation_policy": EscalationPolicy.QUEUE_FOR_REVIEW,
            "budget_limit": 100000.0,
            "budget_spent": 0.0,
            "budget_currency": "INR",
            "primary_language": "en",
            "timezone": "UTC",
            "requires_approval": False,
            "created_by": "test_user",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return Campaign(**defaults)
    
    def scheduler_job(self, campaign_id: Optional[str] = None, contact_id: Optional[str] = None, **overrides) -> ScheduledCallJob:
        """Create a test scheduler job."""
        defaults = {
            "id": self._next_id(),
            "tenant_id": self.tenant_id,
            "campaign_id": campaign_id or self._next_id(),
            "contact_id": contact_id or self._next_id(),
            "status": JobStatus.SCHEDULED,
            "priority": JobPriority.NORMAL,
            "scheduled_at": datetime.now(timezone.utc),
            "timezone": "UTC",
            "job_type": "OUTBOUND_CALL",
            "direction": "outbound",
            "phone_number": "+15551234567",
            "language": "en",
            "max_attempts": 3,
            "attempt_count": 0,
            "cooldown_duration_hours": 24,
            "sequence_number": 0,
            "idempotency_key": f"idemp_{self._counter}",
            "created_by": "test_user",
            "job_metadata": "{}",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return ScheduledCallJob(**defaults)
    
    def call_record(self, **overrides) -> CallRecord:
        """Create a test call record."""
        defaults = {
            "id": self._next_id(),
            "tenant_id": self.tenant_id,
            "call_id": f"call_{self._next_id()}",
            "direction": CallDirection.OUTBOUND,
            "outcome": CallOutcome.COMPLETED,
            "duration_seconds": 120,
            "initiated_at": datetime.now(timezone.utc),
            "connected_at": datetime.now(timezone.utc),
            "ended_at": datetime.now(timezone.utc),
            "created_by": "test",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return CallRecord(**defaults)
    
    def consent_record(self, contact_id: Optional[str] = None, tenant_id: Optional[str] = None, **overrides) -> ConsentRecord:
        """Create a test consent record."""
        defaults = {
            "id": self._next_id(),
            "tenant_id": tenant_id or self.tenant_id,
            "contact_id": contact_id or self._next_id(),
            "status": ConsentStatus.GRANTED,
            "channel": CommunicationChannel.VOICE,
            "provenance": ConsentProvenance.EXPLICIT_OPT_IN,
            "purpose": CommunicationPurpose.SALES_OUTREACH,
            "contact_value": "test@example.com",
            "contact_value_hash": "test_hash",
            "verified_at": datetime.now(timezone.utc),
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return ConsentRecord(**defaults)


# Singleton factory instance
factory = TestDataFactory()


def create_full_workflow_fixture(factory: TestDataFactory = None) -> dict:
    """Create a complete connected workflow fixture for integration tests."""
    f = factory or TestDataFactory()
    
    # Create entities in dependency order
    client = f.client_company()
    prospect = f.prospect_company()
    contact = f.contact(prospect_id=prospect.id)
    consent = f.consent_record(contact_id=contact.id)
    campaign = f.campaign()
    job = f.scheduler_job(campaign_id=campaign.id, contact_id=contact.id)
    call = f.call_record()
    
    return {
        "client_company": client,
        "prospect_company": prospect,
        "contact": contact,
        "consent_record": consent,
        "campaign": campaign,
        "scheduler_job": job,
        "call_record": call,
        "correlation_id": f"corr_test_{uuid.uuid4().hex[:12]}",
    }


if __name__ == "__main__":
    # Demo usage
    f = TestDataFactory()
    
    print("=== Test Data Factory Demo ===")
    print()
    
    # Single entity
    client = f.client_company(name="Acme Corp")
    print(f"Client: {client.name} ({client.id})")
    
    # Related entities
    prospect = f.prospect_company()
    contact = f.contact(prospect_id=prospect.id)
    print(f"Prospect: {prospect.name}")
    print(f"Contact: {contact.name} -> {prospect.name}")
    
    # Full workflow
    workflow = create_full_workflow_fixture(f)
    print(f"\nFull workflow created with {len(workflow)} entities")
    print(f"Correlation ID: {workflow['correlation_id']}")