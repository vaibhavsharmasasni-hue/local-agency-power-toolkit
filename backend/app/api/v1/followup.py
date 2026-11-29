"""Follow-up management API routes — SIMULATION_ONLY."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from typing import Optional, List
import uuid
import re
from datetime import datetime

from app.database_async import get_db_session
from app.api.deps import get_current_user
from app.models.followup import FollowUpTemplate, FollowUpSequence, FollowUpTask, FollowUpTaskStatus, FollowUpStatus, FollowUpChannel, FollowUpTemplateType

router = APIRouter(prefix="/followup", tags=["followup"])


class FollowUpTemplateResponse(BaseModel):
    id: str
    name: str
    template_type: str
    channel: str
    subject_template: Optional[str]
    body_template: str
    variables: Optional[str]
    delay_hours: int
    priority: int
    campaign_id: Optional[str]
    status: str
    version: int
    created_at: Optional[str] = None


class FollowUpSequenceResponse(BaseModel):
    id: str
    name: str
    campaign_id: str
    description: Optional[str]
    trigger_type: str
    trigger_conditions: dict
    max_steps: int
    stop_on_reply: bool
    stop_on_meeting_booked: bool
    status: str
    created_at: Optional[str] = None


class FollowUpTemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    template_type: str = Field(..., pattern="^(INITIAL|NURTURE|CUSTOM|OBJECTION_HANDLING|CLOSING)$")
    channel: str = Field(..., pattern="^(EMAIL|SMS|WHATSAPP|VOICE)$")
    subject_template: Optional[str] = Field(None, max_length=500)
    body_template: str = Field(..., min_length=1, max_length=10000)
    variables: Optional[str] = None
    delay_hours: int = Field(0, ge=0, le=8760)  # Max 1 year
    priority: int = Field(50, ge=1, le=100)
    campaign_id: Optional[str] = None


def sanitize_template_body(body: str) -> str:
    """Sanitize template body to prevent XSS."""
    # Remove script tags
    body = re.sub(r'<script\b[^>]*>.*?</script>', '', body, flags=re.IGNORECASE | re.DOTALL)
    # Remove on* event handlers (onerror, onclick, onload, etc.)
    body = re.sub(r'\s+on\w+\s*=\s*["\'][^"\']*["\']', '', body, flags=re.IGNORECASE)
    body = re.sub(r'\s+on\w+\s*=\s*[^>\s]+', '', body, flags=re.IGNORECASE)
    # Remove javascript: URLs
    body = re.sub(r'javascript:', '', body, flags=re.IGNORECASE)
    # Remove style attributes that could contain expressions
    body = re.sub(r'\s+style\s*=\s*["\'][^"\']*["\']', '', body, flags=re.IGNORECASE)
    return body


@router.post("/templates", response_model=FollowUpTemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_followup_template(
    payload: FollowUpTemplateCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new follow-up template."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    # Sanitize inputs
    sanitized_body = sanitize_template_body(payload.body_template)
    sanitized_subject = sanitize_template_body(payload.subject_template) if payload.subject_template else None

    template = FollowUpTemplate(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        name=payload.name,
        template_type=payload.template_type,
        channel=payload.channel,
        subject_template=sanitized_subject,
        body_template=sanitized_body,
        variables=payload.variables,
        delay_hours=payload.delay_hours,
        priority=payload.priority,
        campaign_id=payload.campaign_id,
        status="DRAFT",
        version=1,
        created_by=user_id,
    )

    db.add(template)
    await db.commit()
    await db.refresh(template)

    return FollowUpTemplateResponse(
        id=str(template.id),
        name=template.name,
        template_type=template.template_type,
        channel=template.channel,
        subject_template=template.subject_template,
        body_template=template.body_template,
        variables=template.variables,
        delay_hours=template.delay_hours,
        priority=template.priority,
        campaign_id=str(template.campaign_id) if template.campaign_id else None,
        status=template.status,
        version=template.version,
        created_at=template.created_at.isoformat() if template.created_at else None,
    )


@router.get("/templates", response_model=List[FollowUpTemplateResponse])
async def list_followup_templates(
    campaign_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List follow-up templates for the current tenant."""
    tenant_id = current_user["tenant_id"]

    query = select(FollowUpTemplate).where(FollowUpTemplate.tenant_id == tenant_id)

    if campaign_id:
        query = query.where(FollowUpTemplate.campaign_id == campaign_id)
    if status_filter:
        query = query.where(FollowUpTemplate.status == status_filter)

    query = query.order_by(FollowUpTemplate.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    templates = result.scalars().all()

    return [
        FollowUpTemplateResponse(
            id=str(t.id),
            name=t.name,
            template_type=t.template_type.value if hasattr(t.template_type, 'value') else t.template_type,
            channel=t.channel.value if hasattr(t.channel, 'value') else t.channel,
            subject_template=t.subject_template,
            body_template=t.body_template,
            variables=t.variables,
            delay_hours=t.delay_hours,
            priority=t.priority,
            campaign_id=str(t.campaign_id) if t.campaign_id else None,
            status=t.status.value if hasattr(t.status, 'value') else t.status,
            version=t.version,
            created_at=t.created_at.isoformat() if t.created_at else None,
        )
        for t in templates
    ]


@router.get("/sequences", response_model=List[FollowUpSequenceResponse])
async def list_followup_sequences(
    campaign_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List follow-up sequences for the current tenant."""
    tenant_id = current_user["tenant_id"]

    query = select(FollowUpSequence).where(FollowUpSequence.tenant_id == tenant_id)

    if campaign_id:
        query = query.where(FollowUpSequence.campaign_id == campaign_id)
    if status_filter:
        query = query.where(FollowUpSequence.status == status_filter)

    query = query.order_by(FollowUpSequence.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    sequences = result.scalars().all()

    return [
        FollowUpSequenceResponse(
            id=str(s.id),
            name=s.name,
            campaign_id=str(s.campaign_id),
            description=s.description,
            trigger_type=s.trigger_type.value if hasattr(s.trigger_type, 'value') else s.trigger_type,
            trigger_conditions=s.trigger_conditions,
            max_steps=s.max_steps,
            stop_on_reply=s.stop_on_reply,
            stop_on_meeting_booked=s.stop_on_meeting_booked,
            status=s.status.value if hasattr(s.status, 'value') else s.status,
            created_at=s.created_at.isoformat() if s.created_at else None,
        )
        for s in sequences
    ]


class SequenceTriggerRequest(BaseModel):
    sequence_id: str
    contact_id: str
    trigger_data: Optional[dict] = None


class SequenceTriggerResponse(BaseModel):
    tasks_created: int
    tasks: List[dict]


@router.post("/sequences/trigger", response_model=SequenceTriggerResponse)
async def trigger_followup_sequence(
    payload: SequenceTriggerRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Trigger a follow-up sequence for a contact (simulation only)."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    # Get sequence
    result = await db.execute(
        select(FollowUpSequence).where(
            FollowUpSequence.id == payload.sequence_id,
            FollowUpSequence.tenant_id == tenant_id,
        )
    )
    sequence = result.scalar_one_or_none()

    if not sequence:
        raise HTTPException(status_code=404, detail="Sequence not found")

    # Check if sequence is DRAFT - DRAFT sequences cannot be triggered
    if sequence.status == FollowUpStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Cannot trigger DRAFT sequence - requires approval")

    # Check if sequence is PAUSED
    if sequence.status == FollowUpStatus.PAUSED:
        raise HTTPException(status_code=400, detail="Cannot trigger PAUSED sequence")

    # Get sequence steps with templates
    from app.models.followup import FollowUpSequenceStep
    steps_result = await db.execute(
        select(FollowUpSequenceStep, FollowUpTemplate)
        .join(FollowUpTemplate, FollowUpSequenceStep.template_id == FollowUpTemplate.id)
        .where(
            FollowUpSequenceStep.sequence_id == payload.sequence_id,
            FollowUpSequenceStep.tenant_id == tenant_id,
        )
        .order_by(FollowUpSequenceStep.step_number)
    )
    steps = steps_result.all()

    tasks_created = 0
    tasks = []

    def render_template(template: str, variables: dict) -> str:
        """Render template with variables using {{variable}} or {variable} syntax."""
        if not template:
            return template
        result = template
        for key, value in variables.items():
            # Try double braces first
            result = result.replace(f"{{{{{key}}}}}", str(value))
            # Also try single braces
            result = result.replace(f"{{{key}}}", str(value))
        return result

    for step, template in steps:
        # Render template with trigger_data variables
        rendered_subject = render_template(template.subject_template, payload.trigger_data or {})
        rendered_body = render_template(template.body_template, payload.trigger_data or {})

        # Create a simulated task
        task = FollowUpTask(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            sequence_id=payload.sequence_id,
            contact_id=payload.contact_id,
            template_id=template.id,
            scheduled_at=datetime.utcnow(),
            status=FollowUpTaskStatus.PENDING,
            channel=template.channel,
            subject=rendered_subject,
            body=rendered_body,
            variables_used=template.variables,
            created_by=user_id,
        )
        db.add(task)
        tasks_created += 1
        tasks.append({
            "id": str(task.id),
            "step_number": step.step_number,
            "subject": rendered_subject,
            "body": rendered_body,
            "channel": template.channel.value if hasattr(template.channel, 'value') else template.channel,
            "delay_hours": template.delay_hours,
        })

    await db.commit()

    return SequenceTriggerResponse(tasks_created=tasks_created, tasks=tasks)


@router.post("/sequences/{sequence_id}/activate")
async def activate_sequence(
    sequence_id: str,
    payload: dict,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Activate a follow-up sequence (requires approval)."""
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]

    result = await db.execute(
        select(FollowUpSequence).where(
            FollowUpSequence.id == sequence_id,
            FollowUpSequence.tenant_id == tenant_id,
        )
    )
    sequence = result.scalar_one_or_none()

    if not sequence:
        raise HTTPException(status_code=404, detail="Sequence not found")

    if sequence.status == FollowUpStatus.DRAFT:
        raise HTTPException(status_code=400, detail="DRAFT sequences require approval before activation")

    sequence.status = FollowUpStatus.ACTIVE
    sequence.updated_by = user_id
    await db.commit()

    return {"message": "Sequence activated", "sequence_id": str(sequence.id)}


class TaskCompleteRequest(BaseModel):
    execution_result: Optional[dict] = None


class FollowUpTaskResponse(BaseModel):
    id: str
    sequence_id: str
    template_id: str
    contact_id: str
    channel: str
    subject: Optional[str]
    body: str
    status: str
    scheduled_at: Optional[str] = None
    completed_at: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    variables_used: Optional[str] = None
    created_at: Optional[str] = None


@router.post("/tasks/{task_id}/complete", response_model=FollowUpTaskResponse)
async def complete_followup_task(
    task_id: str,
    payload: TaskCompleteRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Complete a follow-up task."""
    tenant_id = current_user["tenant_id"]

    result = await db.execute(
        select(FollowUpTask).where(
            FollowUpTask.id == task_id,
            FollowUpTask.tenant_id == tenant_id,
        )
    )
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task.status = FollowUpTaskStatus.COMPLETED
    task.executed_at = datetime.utcnow()
    await db.commit()

    return FollowUpTaskResponse(
        id=str(task.id),
        sequence_id=str(task.sequence_id),
        template_id=str(task.template_id),
        contact_id=task.contact_id,
        channel=task.channel.value if hasattr(task.channel, 'value') else task.channel,
        subject=task.subject,
        body=task.body,
        status=task.status.value if hasattr(task.status, 'value') else task.status,
        scheduled_at=task.scheduled_at.isoformat() if task.scheduled_at else None,
        completed_at=task.executed_at.isoformat() if task.executed_at else None,
        retry_count=task.retry_count,
        max_retries=task.max_retries,
        variables_used=task.variables_used,
        created_at=task.created_at.isoformat() if task.created_at else None,
    )


@router.get("/tasks", response_model=List[FollowUpTaskResponse])
async def list_followup_tasks(
    contact_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db_session),
    current_user: dict = Depends(get_current_user),
):
    """List follow-up tasks for the current tenant."""
    tenant_id = current_user["tenant_id"]

    query = select(FollowUpTask).where(FollowUpTask.tenant_id == tenant_id)

    if contact_id:
        query = query.where(FollowUpTask.contact_id == contact_id)
    if status_filter:
        query = query.where(FollowUpTask.status == status_filter)

    query = query.order_by(FollowUpTask.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    tasks = result.scalars().all()

    return [
        FollowUpTaskResponse(
            id=str(t.id),
            sequence_id=str(t.sequence_id),
            template_id=str(t.template_id),
            contact_id=t.contact_id,
            channel=t.channel.value if hasattr(t.channel, 'value') else t.channel,
            subject=t.subject,
            body=t.body,
            status=t.status.value if hasattr(t.status, 'value') else t.status,
            scheduled_at=t.scheduled_at.isoformat() if t.scheduled_at else None,
            completed_at=t.executed_at.isoformat() if t.executed_at else None,
            retry_count=t.retry_count,
            max_retries=t.max_retries,
            variables_used=t.variables_used,
            created_at=t.created_at.isoformat() if t.created_at else None,
        )
        for t in tasks
    ]