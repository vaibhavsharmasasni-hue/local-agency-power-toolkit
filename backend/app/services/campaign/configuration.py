"""
Campaign Configuration Service — T-03

Service for managing campaign configurations.
All campaigns are SIMULATION_ONLY by default and design.
No live activation permitted.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List
import json

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign import (
    Campaign,
    CampaignStatus,
    CampaignMode,
    CallingPreference,
    PriorityRule,
    EscalationPolicy,
    CampaignSchedule,
)
from app.models.client_company import ClientCompany


@dataclass
class CampaignConfig:
    """Campaign configuration data for creation/update."""
    name: str
    description: Optional[str]
    purpose: str
    client_company_id: str
    approved_opportunity_cohort: Optional[List[str]] = None

    # Mode - always SIMULATION_ONLY
    mode: CampaignMode = CampaignMode.SIMULATION_ONLY

    # Calling preferences
    calling_preference: CallingPreference = CallingPreference.BUSINESS_HOURS
    custom_window_start: Optional[str] = None
    custom_window_end: Optional[str] = None
    timezone: str = "UTC"

    # Language
    primary_language: str = "en"
    supported_languages: Optional[List[str]] = None

    # Priority and scheduling
    priority_rule: PriorityRule = PriorityRule.SCORE_DESC
    max_attempts_per_contact: int = 3
    cooldown_duration_hours: int = 24

    # Escalation
    escalation_policy: EscalationPolicy = EscalationPolicy.QUEUE_FOR_REVIEW
    escalation_contact_ids: Optional[List[str]] = None

    # Budget (simulation only)
    budget_limit: Optional[float] = None
    budget_currency: str = "INR"

    # Approval
    requires_approval: bool = True


@dataclass
class CampaignResult:
    """Result of a campaign operation."""
    success: bool
    campaign: Optional[Campaign] = None
    message: str = ""
    errors: list[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class CampaignConfigurationService:
    """
    Service for managing campaign configurations.

    Key constraints:
    - All campaigns default to SIMULATION_ONLY
    - No activation through frontend flags, caller-controlled headers, or ordinary CRM permissions
    - Requires explicit approval workflow
    - Budget limits are for simulation tracking only
    """

    def __init__(self, session: AsyncSession, tenant_id: str, user_id: str):
        self.session = session
        self.tenant_id = tenant_id
        self.user_id = user_id

    async def create_campaign(self, config: CampaignConfig) -> CampaignResult:
        """Create a new campaign in DRAFT status."""
        # Verify client company belongs to tenant
        client = await self._get_client_company(config.client_company_id)
        if not client:
            return CampaignResult(success=False, message="Client company not found")
        if client.id != self.tenant_id:
            return CampaignResult(success=False, message="Client company not in tenant")

        # Check for duplicate name
        existing = await self._get_campaign_by_name(config.name)
        if existing:
            return CampaignResult(success=False, message="Campaign name already exists", errors=["DUPLICATE_NAME"])

        # Force SIMULATION_ONLY mode
        config.mode = CampaignMode.SIMULATION_ONLY

        campaign = Campaign(
            tenant_id=self.tenant_id,
            name=config.name,
            description=config.description,
            purpose=config.purpose,
            client_company_id=config.client_company_id,
            approved_opportunity_cohort=json.dumps(config.approved_opportunity_cohort) if config.approved_opportunity_cohort else None,
            mode=config.mode,
            status=CampaignStatus.DRAFT,
            calling_preference=config.calling_preference,
            custom_window_start=config.custom_window_start,
            custom_window_end=config.custom_window_end,
            timezone=config.timezone,
            primary_language=config.primary_language,
            supported_languages=json.dumps(config.supported_languages) if config.supported_languages else None,
            priority_rule=config.priority_rule,
            max_attempts_per_contact=config.max_attempts_per_contact,
            cooldown_duration_hours=config.cooldown_duration_hours,
            escalation_policy=config.escalation_policy,
            escalation_contact_ids=json.dumps(config.escalation_contact_ids) if config.escalation_contact_ids else None,
            budget_limit=config.budget_limit,
            budget_currency=config.budget_currency,
            requires_approval=config.requires_approval,
            created_by=self.user_id,
        )

        self.session.add(campaign)
        await self.session.flush()

        return CampaignResult(success=True, campaign=campaign, message="Campaign created in DRAFT status")

    async def update_campaign(self, campaign_id: str, config: CampaignConfig) -> CampaignResult:
        """Update campaign configuration (only in DRAFT or PAUSED status)."""
        campaign = await self._get_campaign(campaign_id)
        if not campaign:
            return CampaignResult(success=False, message="Campaign not found")

        if campaign.status not in {CampaignStatus.DRAFT, CampaignStatus.PAUSED}:
            return CampaignResult(success=False, message=f"Cannot update campaign in {campaign.status.value} status")

        # Force SIMULATION_ONLY mode
        config.mode = CampaignMode.SIMULATION_ONLY

        campaign.name = config.name
        campaign.description = config.description
        campaign.purpose = config.purpose
        campaign.approved_opportunity_cohort = json.dumps(config.approved_opportunity_cohort) if config.approved_opportunity_cohort else None
        campaign.calling_preference = config.calling_preference
        campaign.custom_window_start = config.custom_window_start
        campaign.custom_window_end = config.custom_window_end
        campaign.timezone = config.timezone
        campaign.primary_language = config.primary_language
        campaign.supported_languages = json.dumps(config.supported_languages) if config.supported_languages else None
        campaign.priority_rule = config.priority_rule
        campaign.max_attempts_per_contact = config.max_attempts_per_contact
        campaign.cooldown_duration_hours = config.cooldown_duration_hours
        campaign.escalation_policy = config.escalation_policy
        campaign.escalation_contact_ids = json.dumps(config.escalation_contact_ids) if config.escalation_contact_ids else None
        campaign.budget_limit = config.budget_limit
        campaign.budget_currency = config.budget_currency
        campaign.requires_approval = config.requires_approval
        campaign.updated_by = self.user_id

        await self.session.flush()

        return CampaignResult(success=True, campaign=campaign, message="Campaign updated")

    async def submit_for_approval(self, campaign_id: str) -> CampaignResult:
        """Submit campaign for approval (DRAFT -> PENDING_APPROVAL)."""
        campaign = await self._get_campaign(campaign_id)
        if not campaign:
            return CampaignResult(success=False, message="Campaign not found")

        if campaign.status != CampaignStatus.DRAFT:
            return CampaignResult(success=False, message=f"Cannot submit campaign in {campaign.status.value} status")

        # Validate required fields
        errors = self._validate_campaign_ready(campaign)
        if errors:
            return CampaignResult(success=False, message="Campaign validation failed", errors=errors)

        campaign.status = CampaignStatus.PENDING_APPROVAL
        campaign.updated_by = self.user_id
        await self.session.flush()

        return CampaignResult(success=True, campaign=campaign, message="Campaign submitted for approval")

    async def approve_campaign(self, campaign_id: str, approved_by: str) -> CampaignResult:
        """Approve campaign (PENDING_APPROVAL -> ACTIVE)."""
        campaign = await self._get_campaign(campaign_id)
        if not campaign:
            return CampaignResult(success=False, message="Campaign not found")

        if campaign.status != CampaignStatus.PENDING_APPROVAL:
            return CampaignResult(success=False, message=f"Campaign not in PENDING_APPROVAL status")

        # Double-check SIMULATION_ONLY
        if campaign.mode != CampaignMode.SIMULATION_ONLY:
            return CampaignResult(success=False, message="Only SIMULATION_ONLY campaigns can be approved")

        campaign.status = CampaignStatus.ACTIVE
        campaign.approved_by = approved_by
        campaign.approved_at = datetime.utcnow()
        campaign.updated_by = self.user_id
        await self.session.flush()

        return CampaignResult(success=True, campaign=campaign, message="Campaign approved and activated")

    async def pause_campaign(self, campaign_id: str, reason: str) -> CampaignResult:
        """Pause active campaign."""
        campaign = await self._get_campaign(campaign_id)
        if not campaign:
            return CampaignResult(success=False, message="Campaign not found")

        if campaign.status != CampaignStatus.ACTIVE:
            return CampaignResult(success=False, message=f"Cannot pause campaign in {campaign.status.value} status")

        campaign.status = CampaignStatus.PAUSED
        campaign.pause_reason = reason
        campaign.updated_by = self.user_id
        await self.session.flush()

        return CampaignResult(success=True, campaign=campaign, message="Campaign paused")

    async def resume_campaign(self, campaign_id: str) -> CampaignResult:
        """Resume paused campaign."""
        campaign = await self._get_campaign(campaign_id)
        if not campaign:
            return CampaignResult(success=False, message="Campaign not found")

        if campaign.status != CampaignStatus.PAUSED:
            return CampaignResult(success=False, message=f"Cannot resume campaign in {campaign.status.value} status")

        campaign.status = CampaignStatus.ACTIVE
        campaign.pause_reason = None
        campaign.updated_by = self.user_id
        await self.session.flush()

        return CampaignResult(success=True, campaign=campaign, message="Campaign resumed")

    async def terminate_campaign(self, campaign_id: str, reason: str) -> CampaignResult:
        """Terminate campaign (ACTIVE/PAUSED -> TERMINATED)."""
        campaign = await self._get_campaign(campaign_id)
        if not campaign:
            return CampaignResult(success=False, message="Campaign not found")

        if campaign.status not in {CampaignStatus.ACTIVE, CampaignStatus.PAUSED}:
            return CampaignResult(success=False, message=f"Cannot terminate campaign in {campaign.status.value} status")

        campaign.status = CampaignStatus.TERMINATED
        campaign.termination_reason = reason
        campaign.updated_by = self.user_id
        await self.session.flush()

        return CampaignResult(success=True, campaign=campaign, message="Campaign terminated")

    async def emergency_stop(self, campaign_id: str) -> CampaignResult:
        """Emergency stop - immediate halt of all campaign activity."""
        campaign = await self._get_campaign(campaign_id)
        if not campaign:
            return CampaignResult(success=False, message="Campaign not found")

        if campaign.status == CampaignStatus.EMERGENCY_STOPPED:
            return CampaignResult(success=False, message="Campaign already emergency stopped")

        campaign.status = CampaignStatus.EMERGENCY_STOPPED
        campaign.emergency_stop_at = datetime.utcnow()
        campaign.updated_by = self.user_id
        await self.session.flush()

        # Cancel all pending jobs for this campaign
        from app.services.scheduler.queue import DurableCallScheduler
        scheduler = DurableCallScheduler(self.session, self.tenant_id, self.user_id)
        cancelled_count = await scheduler.cancel_jobs_for_campaign(
            campaign_id=campaign_id,
            reason="Emergency stop",
            initiated_by=self.user_id,
            pause_type="EMERGENCY_STOP",
        )

        return CampaignResult(success=True, campaign=campaign, message=f"Emergency stop activated, {cancelled_count} jobs cancelled")

    async def get_campaign(self, campaign_id: str) -> Optional[Campaign]:
        """Get campaign by ID."""
        return await self._get_campaign(campaign_id)

    async def list_campaigns(
        self,
        status: Optional[CampaignStatus] = None,
        client_company_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Campaign]:
        """List campaigns with optional filters."""
        query = select(Campaign).where(Campaign.tenant_id == self.tenant_id)

        if status:
            query = query.where(Campaign.status == status)
        if client_company_id:
            query = query.where(Campaign.client_company_id == client_company_id)

        query = query.order_by(Campaign.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def create_schedule(self, campaign_id: str, schedule_data: dict) -> CampaignSchedule:
        """Create a recurring schedule for a campaign."""
        campaign = await self._get_campaign(campaign_id)
        if not campaign:
            raise ValueError("Campaign not found")

        schedule = CampaignSchedule(
            campaign_id=campaign_id,
            tenant_id=self.tenant_id,
            name=schedule_data["name"],
            cron_expression=schedule_data["cron_expression"],
            timezone=schedule_data.get("timezone", "UTC"),
            start_date=schedule_data.get("start_date"),
            end_date=schedule_data.get("end_date"),
            max_calls_per_window=schedule_data.get("max_calls_per_window", 50),
            priority_boost=schedule_data.get("priority_boost", 0),
        )
        self.session.add(schedule)
        await self.session.flush()
        return schedule

    async def list_schedules(self, campaign_id: str) -> list[CampaignSchedule]:
        """List schedules for a campaign."""
        query = select(CampaignSchedule).where(
            CampaignSchedule.campaign_id == campaign_id,
            CampaignSchedule.tenant_id == self.tenant_id,
        ).order_by(CampaignSchedule.created_at.desc())
        result = await self.session.execute(query)
        return list(result.scalars().all())

    # Private helpers

    async def _get_campaign(self, campaign_id: str) -> Optional[Campaign]:
        result = await self.session.execute(
            select(Campaign).where(
                Campaign.id == campaign_id,
                Campaign.tenant_id == self.tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def _get_campaign_by_name(self, name: str) -> Optional[Campaign]:
        result = await self.session.execute(
            select(Campaign).where(
                Campaign.tenant_id == self.tenant_id,
                Campaign.name == name,
            )
        )
        return result.scalar_one_or_none()

    async def _get_client_company(self, client_id: str) -> Optional[ClientCompany]:
        result = await self.session.execute(
            select(ClientCompany).where(ClientCompany.id == client_id)
        )
        return result.scalar_one_or_none()

    def _validate_campaign_ready(self, campaign: Campaign) -> list[str]:
        """Validate campaign has all required fields for approval."""
        errors = []
        if not campaign.name:
            errors.append("Name required")
        if not campaign.purpose:
            errors.append("Purpose required")
        if not campaign.client_company_id:
            errors.append("Client company required")
        if campaign.mode != CampaignMode.SIMULATION_ONLY:
            errors.append("Only SIMULATION_ONLY mode allowed")
        if campaign.max_attempts_per_contact < 1:
            errors.append("Max attempts must be at least 1")
        if campaign.cooldown_duration_hours < 1:
            errors.append("Cooldown duration must be at least 1 hour")
        return errors