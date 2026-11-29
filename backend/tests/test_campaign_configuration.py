"""
Tests for T-03: Campaign Configuration
"""

import pytest
from datetime import datetime, timedelta
import json

from app.models.campaign import (
    Campaign,
    CampaignSchedule,
    CampaignStatus,
    CampaignMode,
    CallingPreference,
    PriorityRule,
    EscalationPolicy,
)
from app.services.campaign.configuration import (
    CampaignConfigurationService,
    CampaignConfig,
    CampaignResult,
)


class TestCampaignModel:
    """Tests for Campaign model."""

    def test_default_simulation_only(self):
        """Campaign should default to SIMULATION_ONLY mode."""
        campaign = Campaign(
            id="test-1",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="sales_outreach",
            client_company_id="client-1",
        )
        assert campaign.mode == CampaignMode.SIMULATION_ONLY
        assert campaign.is_simulation_only() is True

    def test_draft_status_default(self):
        """Campaign should default to DRAFT status."""
        campaign = Campaign(
            id="test-2",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="sales_outreach",
            client_company_id="client-1",
        )
        assert campaign.status == CampaignStatus.DRAFT

    def test_can_activate_draft(self):
        """DRAFT campaign with no approval required can activate."""
        campaign = Campaign(
            id="test-3",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="sales_outreach",
            client_company_id="client-1",
            status=CampaignStatus.DRAFT,
            requires_approval=False,
        )
        assert campaign.can_activate() is True

    def test_cannot_activate_with_approval_required(self):
        """Campaign requiring approval cannot activate directly."""
        campaign = Campaign(
            id="test-4",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="sales_outreach",
            client_company_id="client-1",
            status=CampaignStatus.DRAFT,
            requires_approval=True,
        )
        assert campaign.can_activate() is False

    def test_cannot_activate_non_simulation(self):
        """Non-simulation campaign cannot activate (not possible but defensive)."""
        campaign = Campaign(
            id="test-5",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="sales_outreach",
            client_company_id="client-1",
            status=CampaignStatus.DRAFT,
            requires_approval=False,
            mode=CampaignMode.SIMULATION_ONLY,
        )
        # Force to non-simulation for test
        campaign.mode = "LIVE"  # type: ignore
        assert campaign.is_simulation_only() is False


class TestCampaignScheduleModel:
    """Tests for CampaignSchedule model."""

    def test_schedule_creation(self):
        """Schedule should be created with required fields."""
        schedule = CampaignSchedule(
            id="sched-1",
            campaign_id="camp-1",
            tenant_id="tenant-1",
            name="Daily Schedule",
            cron_expression="0 9 * * 1-5",  # 9 AM weekdays
            timezone="America/New_York",
        )
        assert schedule.cron_expression == "0 9 * * 1-5"
        assert schedule.timezone == "America/New_York"
        assert schedule.is_active is True


class TestCampaignConfigurationService:
    """Tests for CampaignConfigurationService."""

    @pytest.fixture
    def mock_session(self):
        from unittest.mock import AsyncMock
        return AsyncMock()

    @pytest.fixture
    def service(self, mock_session):
        return CampaignConfigurationService(mock_session, "tenant-1", "user-1")

    @pytest.mark.asyncio
    async def test_create_campaign_simulation_only(self, service):
        """Created campaign should be SIMULATION_ONLY."""
        from unittest.mock import AsyncMock
        from app.models.client_company import ClientCompany

        client = ClientCompany(id="tenant-1", name="Test Client")
        service._get_client_company = AsyncMock(return_value=client)
        service._get_campaign_by_name = AsyncMock(return_value=None)
        service.session.add = lambda x: None
        service.session.flush = AsyncMock()

        config = CampaignConfig(
            name="Test Campaign",
            description="Test",
            purpose="sales_outreach",
            client_company_id="tenant-1",
        )

        result = await service.create_campaign(config)

        assert result.success is True
        assert result.campaign.mode == CampaignMode.SIMULATION_ONLY
        assert result.campaign.status == CampaignStatus.DRAFT

    @pytest.mark.asyncio
    async def test_create_campaign_duplicate_name_rejected(self, service):
        """Duplicate campaign name should be rejected."""
        from unittest.mock import AsyncMock
        from app.models.client_company import ClientCompany

        client = ClientCompany(id="tenant-1", name="Test Client")
        existing_campaign = Campaign(id="existing", tenant_id="tenant-1", name="Test Campaign")

        service._get_client_company = AsyncMock(return_value=client)
        service._get_campaign_by_name = AsyncMock(return_value=existing_campaign)

        config = CampaignConfig(
            name="Test Campaign",
            description="Test",
            purpose="sales_outreach",
            client_company_id="tenant-1",
        )

        result = await service.create_campaign(config)

        assert result.success is False
        assert "already exists" in result.message
        assert "DUPLICATE_NAME" in result.errors

    @pytest.mark.asyncio
    async def test_create_campaign_cross_tenant_rejected(self, service):
        """Client company from different tenant should be rejected."""
        from unittest.mock import AsyncMock
        from app.models.client_company import ClientCompany

        client = ClientCompany(id="other-tenant", name="Other Client")
        service._get_client_company = AsyncMock(return_value=client)

        config = CampaignConfig(
            name="Test Campaign",
            description="Test",
            purpose="sales_outreach",
            client_company_id="other-tenant",
        )

        result = await service.create_campaign(config)

        assert result.success is False
        assert "not in tenant" in result.message

    @pytest.mark.asyncio
    async def test_submit_for_approval_validates(self, service):
        """Submit for approval should validate required fields."""
        from unittest.mock import AsyncMock

        campaign = Campaign(
            id="camp-1",
            tenant_id="tenant-1",
            name="Test",
            purpose="",  # Missing purpose
            client_company_id="client-1",
            status=CampaignStatus.DRAFT,
        )
        service._get_campaign = AsyncMock(return_value=campaign)
        service.session.flush = AsyncMock()

        result = await service.submit_for_approval("camp-1")

        assert result.success is False
        assert "validation failed" in result.message.lower()
        assert any("Purpose required" in e for e in result.errors)

    @pytest.mark.asyncio
    async def test_approve_campaign_activates(self, service):
        """Approved campaign should become ACTIVE."""
        from unittest.mock import AsyncMock

        campaign = Campaign(
            id="camp-1",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="sales_outreach",
            client_company_id="client-1",
            status=CampaignStatus.PENDING_APPROVAL,
            mode=CampaignMode.SIMULATION_ONLY,
        )
        service._get_campaign = AsyncMock(return_value=campaign)
        service.session.flush = AsyncMock()

        result = await service.approve_campaign("camp-1", "approver-1")

        assert result.success is True
        assert result.campaign.status == CampaignStatus.ACTIVE
        assert result.campaign.approved_by == "approver-1"
        assert result.campaign.approved_at is not None

    @pytest.mark.asyncio
    async def test_approve_non_simulation_rejected(self, service):
        """Non-simulation campaign approval should be rejected."""
        from unittest.mock import AsyncMock

        campaign = Campaign(
            id="camp-1",
            tenant_id="tenant-1",
            name="Test Campaign",
            purpose="sales_outreach",
            client_company_id="client-1",
            status=CampaignStatus.PENDING_APPROVAL,
            mode=CampaignMode.SIMULATION_ONLY,
        )
        # Force non-simulation for test
        campaign.mode = "LIVE"  # type: ignore

        service._get_campaign = AsyncMock(return_value=campaign)

        result = await service.approve_campaign("camp-1", "approver-1")

        assert result.success is False
        assert "SIMULATION_ONLY" in result.message

    @pytest.mark.asyncio
    async def test_pause_campaign(self, service):
        """Active campaign can be paused."""
        from unittest.mock import AsyncMock

        campaign = Campaign(
            id="camp-1",
            tenant_id="tenant-1",
            status=CampaignStatus.ACTIVE,
        )
        service._get_campaign = AsyncMock(return_value=campaign)
        service.session.flush = AsyncMock()

        result = await service.pause_campaign("camp-1", "Budget review")

        assert result.success is True
        assert result.campaign.status == CampaignStatus.PAUSED
        assert result.campaign.pause_reason == "Budget review"

    @pytest.mark.asyncio
    async def test_resume_campaign(self, service):
        """Paused campaign can be resumed."""
        from unittest.mock import AsyncMock

        campaign = Campaign(
            id="camp-1",
            tenant_id="tenant-1",
            status=CampaignStatus.PAUSED,
            pause_reason="Budget review",
        )
        service._get_campaign = AsyncMock(return_value=campaign)
        service.session.flush = AsyncMock()

        result = await service.resume_campaign("camp-1")

        assert result.success is True
        assert result.campaign.status == CampaignStatus.ACTIVE
        assert result.campaign.pause_reason is None

    @pytest.mark.asyncio
    async def test_terminate_campaign(self, service):
        """Active/PAUSED campaign can be terminated."""
        from unittest.mock import AsyncMock

        campaign = Campaign(
            id="camp-1",
            tenant_id="tenant-1",
            status=CampaignStatus.ACTIVE,
        )
        service._get_campaign = AsyncMock(return_value=campaign)
        service.session.flush = AsyncMock()

        result = await service.terminate_campaign("camp-1", "Campaign completed")

        assert result.success is True
        assert result.campaign.status == CampaignStatus.TERMINATED
        assert result.campaign.termination_reason == "Campaign completed"

    @pytest.mark.asyncio
    async def test_emergency_stop(self, service):
        """Emergency stop should immediately halt campaign."""
        from unittest.mock import AsyncMock, MagicMock

        campaign = Campaign(
            id="camp-1",
            tenant_id="tenant-1",
            status=CampaignStatus.ACTIVE,
        )
        service._get_campaign = AsyncMock(return_value=campaign)
        service.session.flush = AsyncMock()

        # Mock session.execute to return empty result for cancel_jobs_for_campaign
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        service.session.execute = AsyncMock(return_value=mock_result)

        result = await service.emergency_stop("camp-1")

        assert result.success is True
        assert result.campaign.status == CampaignStatus.EMERGENCY_STOPPED
        assert result.campaign.emergency_stop_at is not None

    @pytest.mark.asyncio
    async def test_emergency_stop_idempotent(self, service):
        """Emergency stop on already stopped campaign should fail gracefully."""
        from unittest.mock import AsyncMock

        campaign = Campaign(
            id="camp-1",
            tenant_id="tenant-1",
            status=CampaignStatus.EMERGENCY_STOPPED,
        )
        service._get_campaign = AsyncMock(return_value=campaign)

        result = await service.emergency_stop("camp-1")

        assert result.success is False
        assert "already" in result.message.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])