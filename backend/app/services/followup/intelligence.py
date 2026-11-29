"""
Follow-up Intelligence Service — T-09

Draft-only follow-up template management, sequence orchestration,
and task generation for sales workflow automation.
All operations enforce DRAFT mode - no live execution.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.models.contact import Contact


@dataclass
class CreateTemplateRequest:
    """Request to create a follow-up template."""
    name: str
    template_type: FollowUpTemplateType = FollowUpTemplateType.CUSTOM
    channel: FollowUpChannel = FollowUpChannel.EMAIL
    subject_template: Optional[str] = None
    body_template: str = ""
    variables: Optional[Dict[str, Any]] = None
    delay_hours: int = 24
    priority: int = 50
    conditions: Optional[Dict[str, Any]] = None
    campaign_id: Optional[str] = None
    created_by: str = "system"


@dataclass
class CreateSequenceRequest:
    """Request to create a follow-up sequence."""
    name: str
    campaign_id: str
    description: Optional[str] = None
    trigger_type: str = "MANUAL"
    trigger_conditions: Optional[Dict[str, Any]] = None
    max_steps: int = 5
    stop_on_reply: bool = True
    stop_on_meeting_booked: bool = True
    created_by: str = "system"


@dataclass
class AddSequenceStepRequest:
    """Request to add a step to a sequence."""
    template_id: str
    step_number: int
    delay_hours_override: Optional[int] = None
    conditions: Optional[Dict[str, Any]] = None


@dataclass
class TriggerSequenceRequest:
    """Request to trigger a sequence for a contact."""
    sequence_id: str
    contact_id: str
    opportunity_id: Optional[str] = None
    trigger_data: Optional[Dict[str, Any]] = None
    timezone: str = "UTC"
    created_by: str = "system"


@dataclass
class TemplateResult:
    """Result of template operation."""
    success: bool
    template: Optional[FollowUpTemplate] = None
    message: str = ""
    errors: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


@dataclass
class SequenceResult:
    """Result of sequence operation."""
    success: bool
    sequence: Optional[FollowUpSequence] = None
    message: str = ""
    errors: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


@dataclass
class TriggerResult:
    """Result of sequence trigger."""
    success: bool
    tasks_created: int = 0
    task_ids: List[str] = None
    message: str = ""
    errors: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.task_ids is None:
            self.task_ids = []


class FollowUpIntelligenceService:
    """
    Follow-up intelligence service for draft-only operations.
    Enforces DRAFT mode - no live execution of follow-ups.
    """

    def __init__(self, session: AsyncSession, tenant_id: str):
        self.session = session
        self.tenant_id = tenant_id

    # Template Management

    async def create_template(self, request: CreateTemplateRequest) -> TemplateResult:
        """Create a new follow-up template (always DRAFT)."""
        # Check for duplicate name
        existing = await self._get_template_by_name(request.name)
        if existing:
            return TemplateResult(
                success=False,
                message="Template name already exists",
                errors=["DUPLICATE_TEMPLATE_NAME"],
            )

        # Validate campaign if provided
        if request.campaign_id:
            campaign = await self._get_campaign(request.campaign_id)
            if not campaign:
                return TemplateResult(success=False, message="Campaign not found", errors=["CAMPAIGN_NOT_FOUND"])
            if campaign.tenant_id != self.tenant_id:
                return TemplateResult(success=False, message="Cross-tenant campaign", errors=["CROSS_TENANT"])

        template = FollowUpTemplate(
            tenant_id=self.tenant_id,
            campaign_id=request.campaign_id,
            name=request.name,
            template_type=request.template_type,
            channel=request.channel,
            subject_template=request.subject_template,
            body_template=request.body_template,
            variables=json.dumps(request.variables) if request.variables else None,
            delay_hours=request.delay_hours,
            priority=request.priority,
            conditions=json.dumps(request.conditions) if request.conditions else None,
            created_by=request.created_by,
        )

        self.session.add(template)
        await self.session.flush()

        return TemplateResult(success=True, template=template, message="Template created (DRAFT)")

    async def get_template(self, template_id: str) -> Optional[FollowUpTemplate]:
        """Get template by ID."""
        return await self._get_template(template_id)

    async def list_templates(
        self,
        campaign_id: Optional[str] = None,
        template_type: Optional[FollowUpTemplateType] = None,
        channel: Optional[FollowUpChannel] = None,
        status: Optional[FollowUpStatus] = None,
    ) -> List[FollowUpTemplate]:
        """List templates with filters."""
        query = select(FollowUpTemplate).where(FollowUpTemplate.tenant_id == self.tenant_id)

        if campaign_id:
            query = query.where(FollowUpTemplate.campaign_id == campaign_id)
        if template_type:
            query = query.where(FollowUpTemplate.template_type == template_type)
        if channel:
            query = query.where(FollowUpTemplate.channel == channel)
        if status:
            query = query.where(FollowUpTemplate.status == status)

        query = query.order_by(FollowUpTemplate.template_type, FollowUpTemplate.name)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update_template(
        self,
        template_id: str,
        updates: Dict[str, Any],
        updated_by: str,
    ) -> TemplateResult:
        """Update template (only if DRAFT)."""
        template = await self._get_template(template_id)
        if not template:
            return TemplateResult(success=False, message="Template not found", errors=["TEMPLATE_NOT_FOUND"])

        if template.status != FollowUpStatus.DRAFT:
            return TemplateResult(
                success=False,
                message="Cannot update non-DRAFT template",
                errors=["TEMPLATE_NOT_DRAFT"],
            )

        # Apply updates
        allowed_fields = {
            "name", "template_type", "channel", "subject_template",
            "body_template", "variables", "delay_hours", "priority",
            "conditions", "status"
        }
        for key, value in updates.items():
            if key in allowed_fields and hasattr(template, key):
                if key in ("variables", "conditions") and value is not None:
                    setattr(template, key, json.dumps(value))
                else:
                    setattr(template, key, value)

        template.updated_by = updated_by
        template.version += 1
        await self.session.flush()

        return TemplateResult(success=True, template=template, message="Template updated")

    async def delete_template(self, template_id: str) -> TemplateResult:
        """Delete template (only if DRAFT and not used in sequences)."""
        template = await self._get_template(template_id)
        if not template:
            return TemplateResult(success=False, message="Template not found", errors=["TEMPLATE_NOT_FOUND"])

        if template.status != FollowUpStatus.DRAFT:
            return TemplateResult(
                success=False,
                message="Cannot delete non-DRAFT template",
                errors=["TEMPLATE_NOT_DRAFT"],
            )

        # Check if used in sequences
        steps_query = select(FollowUpSequenceStep).where(
            FollowUpSequenceStep.template_id == template_id,
            FollowUpSequenceStep.tenant_id == self.tenant_id,
        )
        result = await self.session.execute(steps_query)
        if result.scalar_one_or_none():
            return TemplateResult(
                success=False,
                message="Template used in sequences",
                errors=["TEMPLATE_IN_USE"],
            )

        await self.session.delete(template)
        await self.session.flush()

        return TemplateResult(success=True, message="Template deleted")

    # Sequence Management

    async def create_sequence(self, request: CreateSequenceRequest) -> SequenceResult:
        """Create a new follow-up sequence (always DRAFT)."""
        # Validate campaign
        campaign = await self._get_campaign(request.campaign_id)
        if not campaign:
            return SequenceResult(success=False, message="Campaign not found", errors=["CAMPAIGN_NOT_FOUND"])
        if campaign.tenant_id != self.tenant_id:
            return SequenceResult(success=False, message="Cross-tenant campaign", errors=["CROSS_TENANT"])

        # Check for duplicate name within campaign
        existing = await self._get_sequence_by_name(request.campaign_id, request.name)
        if existing:
            return SequenceResult(
                success=False,
                message="Sequence name already exists in campaign",
                errors=["DUPLICATE_SEQUENCE_NAME"],
            )

        sequence = FollowUpSequence(
            tenant_id=self.tenant_id,
            campaign_id=request.campaign_id,
            name=request.name,
            description=request.description,
            trigger_type=request.trigger_type,
            trigger_conditions=json.dumps(request.trigger_conditions) if request.trigger_conditions else None,
            max_steps=request.max_steps,
            stop_on_reply=request.stop_on_reply,
            stop_on_meeting_booked=request.stop_on_meeting_booked,
            created_by=request.created_by,
        )

        self.session.add(sequence)
        await self.session.flush()

        return SequenceResult(success=True, sequence=sequence, message="Sequence created (DRAFT)")

    async def get_sequence(self, sequence_id: str) -> Optional[FollowUpSequence]:
        """Get sequence with steps."""
        query = select(FollowUpSequence).where(
            FollowUpSequence.id == sequence_id,
            FollowUpSequence.tenant_id == self.tenant_id,
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def list_sequences(
        self,
        campaign_id: Optional[str] = None,
        status: Optional[FollowUpStatus] = None,
    ) -> List[FollowUpSequence]:
        """List sequences with filters."""
        query = select(FollowUpSequence).where(FollowUpSequence.tenant_id == self.tenant_id)

        if campaign_id:
            query = query.where(FollowUpSequence.campaign_id == campaign_id)
        if status:
            query = query.where(FollowUpSequence.status == status)

        query = query.order_by(FollowUpSequence.created_at.desc())
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def add_step(self, sequence_id: str, request: AddSequenceStepRequest) -> SequenceResult:
        """Add a step to a sequence (only if DRAFT)."""
        sequence = await self.get_sequence(sequence_id)
        if not sequence:
            return SequenceResult(success=False, message="Sequence not found", errors=["SEQUENCE_NOT_FOUND"])

        if sequence.status != FollowUpStatus.DRAFT:
            return SequenceResult(
                success=False,
                message="Cannot modify non-DRAFT sequence",
                errors=["SEQUENCE_NOT_DRAFT"],
            )

        # Validate template
        template = await self._get_template(request.template_id)
        if not template:
            return SequenceResult(success=False, message="Template not found", errors=["TEMPLATE_NOT_FOUND"])
        if template.tenant_id != self.tenant_id:
            return SequenceResult(success=False, message="Cross-tenant template", errors=["CROSS_TENANT"])

        # Check step number not taken
        existing_step = await self._get_step(sequence_id, request.step_number)
        if existing_step:
            return SequenceResult(
                success=False,
                message=f"Step {request.step_number} already exists",
                errors=["DUPLICATE_STEP_NUMBER"],
            )

        step = FollowUpSequenceStep(
            tenant_id=self.tenant_id,
            sequence_id=sequence_id,
            template_id=request.template_id,
            step_number=request.step_number,
            delay_hours_override=request.delay_hours_override,
            conditions=json.dumps(request.conditions) if request.conditions else None,
        )

        self.session.add(step)
        await self.session.flush()

        return SequenceResult(success=True, sequence=sequence, message=f"Step {request.step_number} added")

    async def remove_step(self, sequence_id: str, step_number: int) -> SequenceResult:
        """Remove a step from sequence (only if DRAFT)."""
        sequence = await self.get_sequence(sequence_id)
        if not sequence:
            return SequenceResult(success=False, message="Sequence not found", errors=["SEQUENCE_NOT_FOUND"])

        if sequence.status != FollowUpStatus.DRAFT:
            return SequenceResult(
                success=False,
                message="Cannot modify non-DRAFT sequence",
                errors=["SEQUENCE_NOT_DRAFT"],
            )

        step = await self._get_step(sequence_id, step_number)
        if not step:
            return SequenceResult(success=False, message="Step not found", errors=["STEP_NOT_FOUND"])

        await self.session.delete(step)
        await self.session.flush()

        return SequenceResult(success=True, sequence=sequence, message=f"Step {step_number} removed")

    async def activate_sequence(self, sequence_id: str, approved_by: str) -> SequenceResult:
        """Activate a DRAFT sequence for execution."""
        sequence = await self.get_sequence(sequence_id)
        if not sequence:
            return SequenceResult(success=False, message="Sequence not found", errors=["SEQUENCE_NOT_FOUND"])

        if sequence.status != FollowUpStatus.DRAFT:
            return SequenceResult(
                success=False,
                message=f"Sequence is {sequence.status.value}, not DRAFT",
                errors=["SEQUENCE_NOT_DRAFT"],
            )

        # Validate sequence has steps
        steps = await self._get_sequence_steps(sequence_id)
        if not steps:
            return SequenceResult(success=False, message="Sequence has no steps", errors=["EMPTY_SEQUENCE"])

        sequence.status = FollowUpStatus.ACTIVE
        sequence.updated_by = approved_by
        await self.session.flush()

        return SequenceResult(success=True, sequence=sequence, message="Sequence activated")

    async def pause_sequence(self, sequence_id: str, paused_by: str) -> SequenceResult:
        """Pause an active sequence."""
        sequence = await self.get_sequence(sequence_id)
        if not sequence:
            return SequenceResult(success=False, message="Sequence not found", errors=["SEQUENCE_NOT_FOUND"])

        if sequence.status != FollowUpStatus.ACTIVE:
            return SequenceResult(
                success=False,
                message=f"Sequence is {sequence.status.value}, not ACTIVE",
                errors=["SEQUENCE_NOT_ACTIVE"],
            )

        sequence.status = FollowUpStatus.PAUSED
        sequence.updated_by = paused_by
        await self.session.flush()

        return SequenceResult(success=True, sequence=sequence, message="Sequence paused")

    # Sequence Triggering & Task Generation

    async def trigger_sequence(self, request: TriggerSequenceRequest) -> TriggerResult:
        """
        Trigger a sequence for a contact, creating follow-up tasks.
        All tasks are created in PENDING status (DRAFT mode).
        """
        sequence = await self.get_sequence(request.sequence_id)
        if not sequence:
            return TriggerResult(success=False, message="Sequence not found", errors=["SEQUENCE_NOT_FOUND"])

        if sequence.status != FollowUpStatus.ACTIVE:
            return TriggerResult(
                success=False,
                message=f"Sequence is {sequence.status.value}, not ACTIVE",
                errors=["SEQUENCE_NOT_ACTIVE"],
            )

        # Validate contact
        contact = await self._get_contact(request.contact_id)
        if not contact:
            return TriggerResult(success=False, message="Contact not found", errors=["CONTACT_NOT_FOUND"])
        if contact.client_company_id != self.tenant_id:
            return TriggerResult(success=False, message="Cross-tenant contact", errors=["CROSS_TENANT"])

        # Validate campaign
        campaign = await self._get_campaign(sequence.campaign_id)
        if not campaign or campaign.status != CampaignStatus.ACTIVE:
            return TriggerResult(
                success=False,
                message="Campaign not active",
                errors=["CAMPAIGN_NOT_ACTIVE"],
            )

        # Get sequence steps
        steps = await self._get_sequence_steps(request.sequence_id)
        if not steps:
            return TriggerResult(success=False, message="Sequence has no steps", errors=["EMPTY_SEQUENCE"])

        # Create tasks for each step
        now = datetime.utcnow()
        base_time = now
        task_ids = []

        for step in steps:
            # Get template
            template = await self._get_template(step.template_id)
            if not template:
                continue

            # Calculate scheduled time
            delay_hours = step.delay_hours_override or template.delay_hours
            scheduled_at = base_time + timedelta(hours=delay_hours)

            # Convert to UTC if timezone provided
            if request.timezone != "UTC":
                try:
                    tz = ZoneInfo(request.timezone)
                    local_dt = scheduled_at.replace(tzinfo=tz)
                    scheduled_at = local_dt.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
                except Exception:
                    pass  # Use UTC

            # Render template content
            subject, body, variables_used = self._render_template(
                template, request.trigger_data or {}
            )

            task = FollowUpTask(
                tenant_id=self.tenant_id,
                campaign_id=sequence.campaign_id,
                sequence_id=sequence.id,
                template_id=template.id,
                contact_id=request.contact_id,
                opportunity_id=request.opportunity_id,
                channel=template.channel,
                subject=subject,
                body=body,
                variables_used=json.dumps(variables_used) if variables_used else None,
                scheduled_at=scheduled_at,
                timezone=request.timezone,
                created_by=request.created_by,
            )

            self.session.add(task)
            task_ids.append(task.id)

            # Next step uses this step's scheduled time as base
            base_time = scheduled_at

        await self.session.flush()

        return TriggerResult(
            success=True,
            tasks_created=len(task_ids),
            task_ids=task_ids,
            message=f"Created {len(task_ids)} follow-up tasks (DRAFT)",
        )

    async def list_pending_tasks(
        self,
        contact_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        status: Optional[FollowUpTaskStatus] = None,
    ) -> List[FollowUpTask]:
        """List pending follow-up tasks."""
        query = select(FollowUpTask).where(FollowUpTask.tenant_id == self.tenant_id)

        if contact_id:
            query = query.where(FollowUpTask.contact_id == contact_id)
        if campaign_id:
            query = query.where(FollowUpTask.campaign_id == campaign_id)
        if status:
            query = query.where(FollowUpTask.status == status)

        query = query.order_by(FollowUpTask.scheduled_at.asc())
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_task(self, task_id: str) -> Optional[FollowUpTask]:
        """Get task by ID."""
        query = select(FollowUpTask).where(
            FollowUpTask.id == task_id,
            FollowUpTask.tenant_id == self.tenant_id,
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def mark_task_completed(
        self, task_id: str, execution_result: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Mark task as completed."""
        task = await self.get_task(task_id)
        if not task:
            return False

        task.status = FollowUpTaskStatus.COMPLETED
        task.executed_at = datetime.utcnow()
        if execution_result:
            task.execution_result = json.dumps(execution_result)
        await self.session.flush()
        return True

    async def mark_task_failed(self, task_id: str, error: str) -> bool:
        """Mark task as failed, handle retry."""
        task = await self.get_task(task_id)
        if not task:
            return False

        task.retry_count += 1
        task.error_message = error

        if task.retry_count < task.max_retries:
            task.status = FollowUpTaskStatus.PENDING
            # Reschedule with exponential backoff
            task.scheduled_at = datetime.utcnow() + timedelta(hours=2 ** task.retry_count)
        else:
            task.status = FollowUpTaskStatus.FAILED

        await self.session.flush()
        return True

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a pending task."""
        task = await self.get_task(task_id)
        if not task:
            return False

        if task.status in {FollowUpTaskStatus.COMPLETED, FollowUpTaskStatus.CANCELLED, FollowUpTaskStatus.FAILED}:
            return False

        task.status = FollowUpTaskStatus.CANCELLED
        await self.session.flush()
        return True

    # Private Helpers

    async def _get_template(self, template_id: str) -> Optional[FollowUpTemplate]:
        query = select(FollowUpTemplate).where(
            FollowUpTemplate.id == template_id,
            FollowUpTemplate.tenant_id == self.tenant_id,
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def _get_template_by_name(self, name: str) -> Optional[FollowUpTemplate]:
        query = select(FollowUpTemplate).where(
            FollowUpTemplate.tenant_id == self.tenant_id,
            FollowUpTemplate.name == name,
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def _get_sequence(self, sequence_id: str) -> Optional[FollowUpSequence]:
        query = select(FollowUpSequence).where(
            FollowUpSequence.id == sequence_id,
            FollowUpSequence.tenant_id == self.tenant_id,
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def _get_sequence_by_name(self, campaign_id: str, name: str) -> Optional[FollowUpSequence]:
        query = select(FollowUpSequence).where(
            FollowUpSequence.tenant_id == self.tenant_id,
            FollowUpSequence.campaign_id == campaign_id,
            FollowUpSequence.name == name,
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def _get_step(self, sequence_id: str, step_number: int) -> Optional[FollowUpSequenceStep]:
        query = select(FollowUpSequenceStep).where(
            FollowUpSequenceStep.sequence_id == sequence_id,
            FollowUpSequenceStep.step_number == step_number,
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def _get_sequence_steps(self, sequence_id: str) -> List[FollowUpSequenceStep]:
        query = select(FollowUpSequenceStep).where(
            FollowUpSequenceStep.sequence_id == sequence_id,
        ).order_by(FollowUpSequenceStep.step_number.asc())
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def _get_campaign(self, campaign_id: str):
        from app.models.campaign import Campaign
        query = select(Campaign).where(Campaign.id == campaign_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def _get_contact(self, contact_id: str):
        from app.models.contact import Contact
        query = select(Contact).where(Contact.id == contact_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    def _render_template(
        self, template: FollowUpTemplate, data: Dict[str, Any]
    ) -> tuple[Optional[str], str, Dict[str, Any]]:
        """Render template with provided data."""
        variables = json.loads(template.variables) if template.variables else {}
        subject = template.subject_template
        body = template.body_template
        variables_used = {}

        # Simple variable substitution: {{variable_name}}
        import re

        def substitute(text: str) -> tuple[str, Dict[str, Any]]:
            used = {}
            def replace(match):
                var_name = match.group(1).strip()
                value = data.get(var_name, "")
                used[var_name] = value
                return str(value)

            result = re.sub(r"\{\{(\w+)\}\}", replace, text)
            return result, used

        if subject:
            subject, subj_vars = substitute(subject)
            variables_used.update(subj_vars)
        body, body_vars = substitute(body)
        variables_used.update(body_vars)

        return subject, body, variables_used