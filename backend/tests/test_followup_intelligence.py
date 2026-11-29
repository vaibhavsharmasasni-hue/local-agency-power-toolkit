"""
Tests for T-09: Follow-up Intelligence Foundation
"""

import pytest
from datetime import datetime, timedelta

from app.models.followup import (
    FollowUpTemplate,
    FollowUpSequence,
    FollowUpSequenceStep,
    FollowUpTask,
    FollowUpChannel,
    FollowUpTemplateType,
    FollowUpStatus,
    FollowUpTaskStatus,
)
from app.models.campaign import Campaign, CampaignStatus
from app.services.followup.intelligence import (
    FollowUpIntelligenceService,
    CreateTemplateRequest,
    CreateSequenceRequest,
    AddSequenceStepRequest,
    TriggerSequenceRequest,
    TemplateResult,
    SequenceResult,
    TriggerResult,
)


class TestFollowUpTemplateModel:
    """Tests for FollowUpTemplate model."""

    def test_default_values(self):
        """Template should have sensible defaults."""
        template = FollowUpTemplate(
            id="tmpl-1",
            tenant_id="tenant-1",
            name="Test Template",
            body_template="Hello {{name}}",
        )
        assert template.status == FollowUpStatus.DRAFT
        assert template.version == 1
        assert template.template_type == FollowUpTemplateType.CUSTOM
        assert template.channel == FollowUpChannel.EMAIL
        assert template.delay_hours == 24
        assert template.priority == 50

    def test_draft_only_enforcement(self):
        """Templates default to DRAFT and should stay DRAFT."""
        template = FollowUpTemplate(
            id="tmpl-1",
            tenant_id="tenant-1",
            name="Test Template",
            body_template="Hello",
        )
        # Default is DRAFT
        assert template.status == FollowUpStatus.DRAFT


class TestFollowUpSequenceModel:
    """Tests for FollowUpSequence model."""

    def test_default_values(self):
        """Sequence should have sensible defaults."""
        seq = FollowUpSequence(
            id="seq-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            name="Test Sequence",
        )
        assert seq.status == FollowUpStatus.DRAFT
        assert seq.max_steps == 5
        assert seq.stop_on_reply is True
        assert seq.stop_on_meeting_booked is True

    def test_draft_only_enforcement(self):
        """Sequences default to DRAFT."""
        seq = FollowUpSequence(
            id="seq-1",
            tenant_id="tenant-1",
            campaign_id="camp-1",
            name="Test Sequence",
        )
        assert seq.status == FollowUpStatus.DRAFT


class TestFollowUpSequenceStepModel:
    """Tests for FollowUpSequenceStep model."""

    def test_creation(self):
        """Step should be created correctly."""
        step = FollowUpSequenceStep(
            id="step-1",
            tenant_id="tenant-1",
            sequence_id="seq-1",
            template_id="tmpl-1",
            step_number=1,
        )
        assert step.step_number == 1
        assert step.delay_hours_override is None


class TestFollowUpTaskModel:
    """Tests for FollowUpTask model."""

    def test_default_values(self):
        """Task should have sensible defaults."""
        task = FollowUpTask(
            id="task-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            channel=FollowUpChannel.EMAIL,
            body="Test body",
            scheduled_at=datetime.utcnow(),
        )
        assert task.status == FollowUpTaskStatus.PENDING
        assert task.retry_count == 0
        assert task.max_retries == 3
        assert task.timezone == "UTC"


class TestFollowUpIntelligenceService:
    """Tests for FollowUpIntelligenceService."""

    @pytest.fixture
    def mock_session(self):
        from unittest.mock import AsyncMock
        return AsyncMock()

    @pytest.fixture
    def service(self, mock_session):
        return FollowUpIntelligenceService(mock_session, "tenant-1")

    @pytest.mark.asyncio
    async def test_create_template_draft_only(self, service):
        """Template creation should enforce DRAFT mode."""
        from unittest.mock import AsyncMock

        template = FollowUpTemplate(
            id="tmpl-1", tenant_id="tenant-1", name="Test", body_template="Hello"
        )
        service._get_template_by_name = AsyncMock(return_value=None)
        service.session.add = lambda x: None
        service.session.flush = AsyncMock()

        request = CreateTemplateRequest(
            name="Test",
            body_template="Hello {{name}}",
            channel=FollowUpChannel.EMAIL,
            created_by="user-1",
        )

        result = await service.create_template(request)

        assert result.success is True
        assert result.template.status == FollowUpStatus.DRAFT
        assert "DRAFT" in result.message

    @pytest.mark.asyncio
    async def test_create_template_duplicate_name_rejected(self, service):
        """Duplicate template name should be rejected."""
        from unittest.mock import AsyncMock

        existing = FollowUpTemplate(id="tmpl-1", tenant_id="tenant-1", name="Test", body_template="Hello")
        service._get_template_by_name = AsyncMock(return_value=existing)

        request = CreateTemplateRequest(name="Test", body_template="Hello")

        result = await service.create_template(request)

        assert result.success is False
        assert "DUPLICATE_TEMPLATE_NAME" in result.errors

    @pytest.mark.asyncio
    async def test_create_template_cross_tenant_rejected(self, service):
        """Cross-tenant campaign should be rejected."""
        from unittest.mock import AsyncMock
        from app.models.campaign import Campaign

        campaign = Campaign(id="camp-1", tenant_id="other-tenant", status=CampaignStatus.ACTIVE)
        service._get_template_by_name = AsyncMock(return_value=None)
        service._get_campaign = AsyncMock(return_value=campaign)

        request = CreateTemplateRequest(
            name="Test",
            body_template="Hello",
            campaign_id="camp-1",
        )

        result = await service.create_template(request)

        assert result.success is False
        assert "CROSS_TENANT" in result.errors

    @pytest.mark.asyncio
    async def test_create_sequence_draft_only(self, service):
        """Sequence creation should enforce DRAFT mode."""
        from unittest.mock import AsyncMock
        from app.models.campaign import Campaign

        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.ACTIVE)
        service._get_campaign = AsyncMock(return_value=campaign)
        service._get_sequence_by_name = AsyncMock(return_value=None)
        service.session.add = lambda x: None
        service.session.flush = AsyncMock()

        request = CreateSequenceRequest(
            name="Test Sequence",
            campaign_id="camp-1",
            created_by="user-1",
        )

        result = await service.create_sequence(request)

        assert result.success is True
        assert result.sequence.status == FollowUpStatus.DRAFT
        assert "DRAFT" in result.message

    @pytest.mark.asyncio
    async def test_add_step_to_draft_sequence(self, service):
        """Can add step to DRAFT sequence."""
        from unittest.mock import AsyncMock

        sequence = FollowUpSequence(id="seq-1", tenant_id="tenant-1", campaign_id="camp-1", name="Test", status=FollowUpStatus.DRAFT)
        template = FollowUpTemplate(id="tmpl-1", tenant_id="tenant-1", name="Test", body_template="Hello")

        service.get_sequence = AsyncMock(return_value=sequence)
        service._get_template = AsyncMock(return_value=template)
        service._get_step = AsyncMock(return_value=None)
        service.session.add = lambda x: None
        service.session.flush = AsyncMock()

        request = AddSequenceStepRequest(template_id="tmpl-1", step_number=1)

        result = await service.add_step("seq-1", request)

        assert result.success is True

    @pytest.mark.asyncio
    async def test_cannot_add_step_to_active_sequence(self, service):
        """Cannot modify ACTIVE sequence."""
        from unittest.mock import AsyncMock

        sequence = FollowUpSequence(id="seq-1", tenant_id="tenant-1", campaign_id="camp-1", name="Test", status=FollowUpStatus.ACTIVE)
        service.get_sequence = AsyncMock(return_value=sequence)

        request = AddSequenceStepRequest(template_id="tmpl-1", step_number=1)

        result = await service.add_step("seq-1", request)

        assert result.success is False
        assert "SEQUENCE_NOT_DRAFT" in result.errors

    @pytest.mark.asyncio
    async def test_activate_sequence_requires_steps(self, service):
        """Activating empty sequence should fail."""
        from unittest.mock import AsyncMock

        sequence = FollowUpSequence(id="seq-1", tenant_id="tenant-1", campaign_id="camp-1", name="Test", status=FollowUpStatus.DRAFT)
        service.get_sequence = AsyncMock(return_value=sequence)
        service._get_sequence_steps = AsyncMock(return_value=[])

        result = await service.activate_sequence("seq-1", "user-1")

        assert result.success is False
        assert "EMPTY_SEQUENCE" in result.errors

    @pytest.mark.asyncio
    async def test_activate_draft_sequence(self, service):
        """DRAFT sequence with steps can be activated."""
        from unittest.mock import AsyncMock

        sequence = FollowUpSequence(id="seq-1", tenant_id="tenant-1", campaign_id="camp-1", name="Test", status=FollowUpStatus.DRAFT)
        step = FollowUpSequenceStep(id="step-1", sequence_id="seq-1", template_id="tmpl-1", step_number=1)

        service.get_sequence = AsyncMock(return_value=sequence)
        service._get_sequence_steps = AsyncMock(return_value=[step])
        service.session.flush = AsyncMock()

        result = await service.activate_sequence("seq-1", "user-1")

        assert result.success is True
        assert result.sequence.status == FollowUpStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_trigger_sequence_creates_tasks(self, service):
        """Triggering sequence creates follow-up tasks."""
        from unittest.mock import AsyncMock
        from app.models.campaign import Campaign

        sequence = FollowUpSequence(
            id="seq-1", tenant_id="tenant-1", campaign_id="camp-1", name="Test", status=FollowUpStatus.ACTIVE
        )
        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.ACTIVE)
        contact = type('Contact', (), {'id': 'contact-1', 'client_company_id': 'tenant-1'})()

        step = FollowUpSequenceStep(id="step-1", sequence_id="seq-1", template_id="tmpl-1", step_number=1)
        template = FollowUpTemplate(id="tmpl-1", tenant_id="tenant-1", name="Test", body_template="Hello {{name}}", channel=FollowUpChannel.EMAIL, delay_hours=24)

        service.get_sequence = AsyncMock(return_value=sequence)
        service._get_campaign = AsyncMock(return_value=campaign)
        service._get_contact = AsyncMock(return_value=contact)
        service._get_sequence_steps = AsyncMock(return_value=[step])
        service._get_template = AsyncMock(return_value=template)
        service.session.add = lambda x: None
        service.session.flush = AsyncMock()

        request = TriggerSequenceRequest(
            sequence_id="seq-1",
            contact_id="contact-1",
            trigger_data={"name": "John"},
            created_by="user-1",
        )

        result = await service.trigger_sequence(request)

        assert result.success is True
        assert result.tasks_created == 1
        assert len(result.task_ids) == 1

    @pytest.mark.asyncio
    async def test_trigger_inactive_sequence_rejected(self, service):
        """Cannot trigger non-ACTIVE sequence."""
        from unittest.mock import AsyncMock

        sequence = FollowUpSequence(id="seq-1", tenant_id="tenant-1", campaign_id="camp-1", name="Test", status=FollowUpStatus.DRAFT)
        service.get_sequence = AsyncMock(return_value=sequence)

        request = TriggerSequenceRequest(sequence_id="seq-1", contact_id="contact-1")

        result = await service.trigger_sequence(request)

        assert result.success is False
        assert "SEQUENCE_NOT_ACTIVE" in result.errors

    @pytest.mark.asyncio
    async def test_trigger_cross_tenant_contact_rejected(self, service):
        """Cross-tenant contact should be rejected."""
        from unittest.mock import AsyncMock
        from app.models.campaign import Campaign

        sequence = FollowUpSequence(id="seq-1", tenant_id="tenant-1", campaign_id="camp-1", name="Test", status=FollowUpStatus.ACTIVE)
        campaign = Campaign(id="camp-1", tenant_id="tenant-1", status=CampaignStatus.ACTIVE)
        contact = type('Contact', (), {'id': 'contact-1', 'client_company_id': 'other-tenant'})()

        service.get_sequence = AsyncMock(return_value=sequence)
        service._get_campaign = AsyncMock(return_value=campaign)
        service._get_contact = AsyncMock(return_value=contact)

        request = TriggerSequenceRequest(sequence_id="seq-1", contact_id="contact-1")

        result = await service.trigger_sequence(request)

        assert result.success is False
        assert "CROSS_TENANT" in result.errors

    @pytest.mark.asyncio
    async def test_mark_task_completed(self, service):
        """Task can be marked completed."""
        from unittest.mock import AsyncMock

        task = FollowUpTask(id="task-1", tenant_id="tenant-1", contact_id="contact-1", channel=FollowUpChannel.EMAIL, body="Test", scheduled_at=datetime.utcnow())
        service.get_task = AsyncMock(return_value=task)
        service.session.flush = AsyncMock()

        result = await service.mark_task_completed("task-1", {"message_id": "msg-1"})

        assert result is True
        assert task.status == FollowUpTaskStatus.COMPLETED
        assert task.executed_at is not None

    @pytest.mark.asyncio
    async def test_mark_task_failed_schedules_retry(self, service):
        """Failed task should schedule retry."""
        from unittest.mock import AsyncMock

        task = FollowUpTask(id="task-1", tenant_id="tenant-1", contact_id="contact-1", channel=FollowUpChannel.EMAIL, body="Test", scheduled_at=datetime.utcnow(), retry_count=0, max_retries=3)
        service.get_task = AsyncMock(return_value=task)
        service.session.flush = AsyncMock()

        result = await service.mark_task_failed("task-1", "Timeout")

        assert result is True
        assert task.retry_count == 1
        assert task.status == FollowUpTaskStatus.PENDING
        assert task.scheduled_at > datetime.utcnow()

    @pytest.mark.asyncio
    async def test_mark_task_failed_max_retries_exhausted(self, service):
        """Failed task at max retries should be FAILED."""
        from unittest.mock import AsyncMock

        task = FollowUpTask(id="task-1", tenant_id="tenant-1", contact_id="contact-1", channel=FollowUpChannel.EMAIL, body="Test", scheduled_at=datetime.utcnow(), retry_count=2, max_retries=3)
        service.get_task = AsyncMock(return_value=task)
        service.session.flush = AsyncMock()

        result = await service.mark_task_failed("task-1", "Final failure")

        assert result is True
        assert task.retry_count == 3
        assert task.status == FollowUpTaskStatus.FAILED

    @pytest.mark.asyncio
    async def test_cancel_task(self, service):
        """Pending task can be cancelled."""
        from unittest.mock import AsyncMock

        task = FollowUpTask(id="task-1", tenant_id="tenant-1", contact_id="contact-1", channel=FollowUpChannel.EMAIL, body="Test", scheduled_at=datetime.utcnow(), status=FollowUpTaskStatus.PENDING)
        service.get_task = AsyncMock(return_value=task)
        service.session.flush = AsyncMock()

        result = await service.cancel_task("task-1")

        assert result is True
        assert task.status == FollowUpTaskStatus.CANCELLED

    @pytest.mark.asyncio
    async def test_cannot_cancel_completed_task(self, service):
        """Completed task cannot be cancelled."""
        from unittest.mock import AsyncMock

        task = FollowUpTask(id="task-1", tenant_id="tenant-1", contact_id="contact-1", channel=FollowUpChannel.EMAIL, body="Test", scheduled_at=datetime.utcnow(), status=FollowUpTaskStatus.COMPLETED)
        service.get_task = AsyncMock(return_value=task)

        result = await service.cancel_task("task-1")

        assert result is False

    @pytest.mark.asyncio
    async def test_template_variable_rendering(self, service):
        """Template rendering should substitute variables."""
        template = FollowUpTemplate(
            id="tmpl-1",
            tenant_id="tenant-1",
            name="Test",
            subject_template="Hello {{name}}",
            body_template="Hi {{name}}, your company {{company}} is great!",
            variables=json.dumps({"name": "string", "company": "string"}),
        )

        subject, body, vars_used = service._render_template(template, {"name": "John", "company": "Acme"})

        assert subject == "Hello John"
        assert body == "Hi John, your company Acme is great!"
        assert vars_used == {"name": "John", "company": "Acme"}


import json

if __name__ == "__main__":
    pytest.main([__file__, "-v"])