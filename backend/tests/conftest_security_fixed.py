"""
Security and Acceptance Test Fixtures - Phase 08
Provides all fixtures needed for test_security_acceptance.py
"""

import pytest
import pytest_asyncio
import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator, Dict, Any
from unittest.mock import AsyncMock, MagicMock
from httpx import AsyncClient, ASGITransport

# FastAPI app import
from backend.app.main import app
from backend.app.database_async import get_db_session
from backend.app.models.user import User
from backend.app.models.campaign import Campaign
from backend.app.models.consent import ConsentRecord
from backend.app.models.scheduler import ScheduledJob
from backend.app.models.followup import FollowUpTemplate, FollowUpSequence, FollowUpTask
from backend.app.models.webhook import WebhookEndpoint
from backend.app.models.audit import AuditLog
from backend.app.services.auth import create_access_token, create_refresh_token, hash_password
from backend.app.services.cleanup import cleanup_audit_logs, cleanup_recordings, archive_completed_jobs


# ============================================================
# Database & Session Fixtures
# ============================================================

@pytest_asyncio.fixture
async def db_session():
    """Provide a database session for tests."""
    async for session in get_db_session():
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Provide an async HTTP client for API testing."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


# ============================================================
# Authentication Fixtures
# ============================================================

@pytest_asyncio.fixture
async def test_user(db_session) -> User:
    """Create a test user."""
    user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        hashed_password=hash_password("testpassword123"),
        full_name="Test User",
        role="USER",
        tenant_id=uuid.uuid4(),
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    user.plain_password = "testpassword123"
    return user


@pytest_asyncio.fixture
async def admin_user(db_session) -> User:
    """Create an admin user."""
    user = User(
        id=uuid.uuid4(),
        email="admin@example.com",
        hashed_password=hash_password("adminpassword123"),
        full_name="Admin User",
        role="ADMIN",
        tenant_id=uuid.uuid4(),
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def manager_user(db_session) -> User:
    """Create a manager user."""
    user = User(
        id=uuid.uuid4(),
        email="manager@example.com",
        hashed_password=hash_password("managerpassword123"),
        full_name="Manager User",
        role="MANAGER",
        tenant_id=uuid.uuid4(),
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def agent_user(db_session) -> User:
    """Create an agent user."""
    user = User(
        id=uuid.uuid4(),
        email="agent@example.com",
        hashed_password=hash_password("agentpassword123"),
        full_name="Agent User",
        role="AGENT",
        tenant_id=uuid.uuid4(),
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
def auth_headers(test_user) -> Dict[str, str]:
    """Generate auth headers for test user."""
    token = create_access_token(subject=str(test_user.id), role=test_user.role, tenant_id=str(test_user.tenant_id))
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
def admin_headers(admin_user) -> Dict[str, str]:
    """Generate auth headers for admin user."""
    token = create_access_token(subject=str(admin_user.id), role=admin_user.role, tenant_id=str(admin_user.tenant_id))
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
def manager_headers(manager_user) -> Dict[str, str]:
    """Generate auth headers for manager user."""
    token = create_access_token(subject=str(manager_user.id), role=manager_user.role, tenant_id=str(manager_user.tenant_id))
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
def agent_headers(agent_user) -> Dict[str, str]:
    """Generate auth headers for agent user."""
    token = create_access_token(subject=str(agent_user.id), role=agent_user.role, tenant_id=str(agent_user.tenant_id))
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
def expired_auth_headers(test_user) -> Dict[str, str]:
    """Generate expired auth headers."""
    token = create_access_token(
        subject=str(test_user.id),
        role=test_user.role,
        tenant_id=str(test_user.tenant_id),
        expires_delta=timedelta(seconds=-1)  # Already expired
    )
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
def refresh_token(test_user) -> str:
    """Generate a refresh token."""
    return create_refresh_token(subject=str(test_user.id), tenant_id=str(test_user.tenant_id))


@pytest_asyncio.fixture
def auth_headers_factory():
    """Factory to create auth headers for any user ID."""
    def _factory(user_id: int, role: str = "USER", tenant_id: str = None):
        token = create_access_token(
            subject=str(user_id),
            role=role,
            tenant_id=tenant_id or str(uuid.uuid4())
        )
        return {"Authorization": f"Bearer {token}"}
    return _factory


# ============================================================
# Client Fixtures with Auth
# ============================================================

@pytest_asyncio.fixture
async def auth_client(async_client: AsyncClient, auth_headers: Dict[str, str]) -> AsyncClient:
    """Authenticated client for regular user."""
    async_client.headers.update(auth_headers)
    return async_client


@pytest_asyncio.fixture
async def admin_client(async_client: AsyncClient, admin_headers: Dict[str, str]) -> AsyncClient:
    """Authenticated client for admin."""
    async_client.headers.update(admin_headers)
    return async_client


@pytest_asyncio.fixture
async def manager_client(async_client: AsyncClient, manager_headers: Dict[str, str]) -> AsyncClient:
    """Authenticated client for manager."""
    async_client.headers.update(manager_headers)
    return async_client


@pytest_asyncio.fixture
async def agent_client(async_client: AsyncClient, agent_headers: Dict[str, str]) -> AsyncClient:
    """Authenticated client for agent."""
    async_client.headers.update(agent_headers)
    return async_client


@pytest_asyncio.fixture
async def user_client(async_client: AsyncClient, auth_headers: Dict[str, str]) -> AsyncClient:
    """Authenticated client for regular user."""
    async_client.headers.update(auth_headers)
    return async_client


# ============================================================
# Campaign Fixtures
# ============================================================

@pytest_asyncio.fixture
async def test_campaign(db_session, test_user) -> Campaign:
    """Create a test campaign."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Test Campaign",
        description="Test campaign for testing",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
        settings={},
    )
    db_session.add(campaign)
    await db_session.commit()
    await db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def active_campaign(db_session, test_user) -> Campaign:
    """Create an active campaign."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Active Campaign",
        description="Active campaign",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
        settings={},
    )
    db_session.add(campaign)
    await db_session.commit()
    await db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def paused_campaign(db_session, test_user) -> Campaign:
    """Create a paused campaign."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Paused Campaign",
        description="Paused campaign",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="PAUSED",
        settings={},
    )
    db_session.add(campaign)
    await db_session.commit()
    await db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def emergency_stopped_campaign(db_session, test_user) -> Campaign:
    """Create an emergency-stopped campaign."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Emergency Stopped Campaign",
        description="Emergency stopped campaign",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="EMERGENCY_STOPPED",
        settings={},
    )
    db_session.add(campaign)
    await db_session.commit()
    await db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def other_tenant_campaign_id(db_session, admin_user) -> str:
    """Create a campaign in another tenant."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Other Tenant Campaign",
        description="Campaign in different tenant",
        owner_id=admin_user.id,
        tenant_id=uuid.uuid4(),  # Different tenant
        status="ACTIVE",
        settings={},
    )
    db_session.add(campaign)
    await db_session.commit()
    await db_session.refresh(campaign)
    return str(campaign.id)


@pytest_asyncio.fixture
def own_campaign_id(test_campaign) -> str:
    """Get own campaign ID."""
    return str(test_campaign.id)


@pytest_asyncio.fixture
async def other_user_campaign_id(db_session, admin_user) -> str:
    """Create a campaign owned by another user."""
    other_user = User(
        id=uuid.uuid4(),
        email="other@example.com",
        hashed_password=hash_password("password"),
        full_name="Other User",
        role="USER",
        tenant_id=admin_user.tenant_id,
        is_active=True,
    )
    db_session.add(other_user)
    await db_session.commit()

    campaign = Campaign(
        id=uuid.uuid4(),
        name="Other User Campaign",
        description="Campaign owned by another user",
        owner_id=other_user.id,
        tenant_id=admin_user.tenant_id,
        status="ACTIVE",
        settings={},
    )
    db_session.add(campaign)
    await db_session.commit()
    await db_session.refresh(campaign)
    return str(campaign.id)


# ============================================================
# Consent Fixtures
# ============================================================

@pytest_asyncio.fixture
async def consent_record(db_session, test_user) -> ConsentRecord:
    """Create a test consent record."""
    record = ConsentRecord(
        id=uuid.uuid4(),
        contact_id=uuid.uuid4(),
        tenant_id=test_user.tenant_id,
        channel="VOICE",
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        consent_type="EXPLICIT",
        status="GRANTED",
        granted_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(days=365),
    )
    db_session.add(record)
    await db_session.commit()
    await db_session.refresh(record)
    record.raw_contact_value = "+15559876543"
    return record


@pytest_asyncio.fixture
async def campaign_no_consent(db_session, test_user) -> Campaign:
    """Campaign with contact that has no consent."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="No Consent Campaign",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
    )
    db_session.add(campaign)
    await db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_revoked_consent(db_session, test_user) -> Campaign:
    """Campaign with contact that has revoked consent."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Revoked Consent Campaign",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
    )
    db_session.add(campaign)
    await db_session.commit()

    # Add revoked consent record
    record = ConsentRecord(
        id=uuid.uuid4(),
        contact_id=uuid.uuid4(),
        tenant_id=test_user.tenant_id,
        channel="VOICE",
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        consent_type="EXPLICIT",
        status="REVOKED",
        granted_at=datetime.now(timezone.utc) - timedelta(days=30),
        revoked_at=datetime.now(timezone.utc),
    )
    db_session.add(record)
    await db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_expired_consent(db_session, test_user) -> Campaign:
    """Campaign with contact that has expired consent."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Expired Consent Campaign",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
    )
    db_session.add(campaign)
    await db_session.commit()

    record = ConsentRecord(
        id=uuid.uuid4(),
        contact_id=uuid.uuid4(),
        tenant_id=test_user.tenant_id,
        channel="VOICE",
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        consent_type="EXPLICIT",
        status="EXPIRED",
        granted_at=datetime.now(timezone.utc) - timedelta(days=400),
        expires_at=datetime.now(timezone.utc) - timedelta(days=30),
    )
    db_session.add(record)
    await db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_dnc_contact(db_session, test_user) -> Campaign:
    """Campaign with DNC-listed contact."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="DNC Campaign",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
    )
    db_session.add(campaign)
    await db_session.commit()

    record = ConsentRecord(
        id=uuid.uuid4(),
        contact_id=uuid.uuid4(),
        tenant_id=test_user.tenant_id,
        channel="VOICE",
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        consent_type="EXPLICIT",
        status="DNC",
        granted_at=datetime.now(timezone.utc),
    )
    db_session.add(record)
    await db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_valid_consent(db_session, test_user) -> Campaign:
    """Campaign with valid consent."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Valid Consent Campaign",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
    )
    db_session.add(campaign)
    await db_session.commit()

    record = ConsentRecord(
        id=uuid.uuid4(),
        contact_id=uuid.uuid4(),
        tenant_id=test_user.tenant_id,
        channel="VOICE",
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        consent_type="EXPLICIT",
        status="GRANTED",
        granted_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(days=365),
    )
    db_session.add(record)
    await db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_with_pending_jobs(db_session, test_user) -> Campaign:
    """Campaign with pending jobs for a contact."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Campaign With Pending Jobs",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
    )
    db_session.add(campaign)
    await db_session.commit()

    contact_id = uuid.uuid4()

    # Add consent
    record = ConsentRecord(
        id=uuid.uuid4(),
        contact_id=contact_id,
        tenant_id=test_user.tenant_id,
        channel="VOICE",
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        consent_type="EXPLICIT",
        status="GRANTED",
        granted_at=datetime.now(timezone.utc),
    )
    db_session.add(record)

    # Add pending jobs
    for i in range(3):
        job = ScheduledJob(
            id=uuid.uuid4(),
            job_type="OUTBOUND_CALL",
            campaign_id=campaign.id,
            contact_id=str(contact_id),
            payload={"test": True, "index": i},
            priority=100,
            scheduled_at=datetime.now(timezone.utc),
            status="PENDING",
        )
        db_session.add(job)

    await db_session.commit()
    campaign.contact_id = contact_id
    return campaign


# ============================================================
# Scheduler Fixtures
# ============================================================

@pytest_asyncio.fixture
async def active_campaign_with_jobs(db_session, test_user) -> Campaign:
    """Campaign with active jobs."""
    campaign = Campaign(
        id=uuid.uuid4(),
        name="Campaign With Jobs",
        owner_id=test_user.id,
        tenant_id=test_user.tenant_id,
        status="ACTIVE",
    )
    db_session.add(campaign)
    await db_session.commit()

    for i in range(5):
        job = ScheduledJob(
            id=uuid.uuid4(),
            job_type="OUTBOUND_CALL",
            campaign_id=campaign.id,
            contact_id=str(uuid.uuid4()),
            payload={"test": True},
            priority=100,
            scheduled_at=datetime.now(timezone.utc),
            status="PENDING",
        )
        db_session.add(job)

    await db_session.commit()
    return campaign


# ============================================================
# Follow-up Fixtures
# ============================================================

@pytest_asyncio.fixture
async def draft_template(db_session, test_user) -> FollowUpTemplate:
    """Create a DRAFT template."""
    template = FollowUpTemplate(
        id=uuid.uuid4(),
        name="Draft Template",
        template_type="CUSTOM",
        channel="EMAIL",
        subject_template="Hello {{name}}",
        body_template="Hi {{name}}, check out {{product}}",
        variables='{"name": "string", "product": "string"}',
        delay_hours=24,
        priority=50,
        campaign_id=uuid.uuid4(),
        status="DRAFT",
        version=1,
    )
    db_session.add(template)
    await db_session.commit()
    await db_session.refresh(template)
    return template


@pytest_asyncio.fixture
async def draft_sequence(db_session, test_user) -> FollowUpSequence:
    """Create a DRAFT sequence."""
    sequence = FollowUpSequence(
        id=uuid.uuid4(),
        name="Draft Sequence",
        campaign_id=uuid.uuid4(),
        description="Draft sequence",
        trigger_type="MANUAL",
        trigger_conditions={},
        max_steps=3,
        stop_on_reply=True,
        stop_on_meeting_booked=True,
        status="DRAFT",
    )
    db_session.add(sequence)
    await db_session.commit()
    await db_session.refresh(sequence)
    return sequence


@pytest_asyncio.fixture
async def active_sequence(db_session, test_user) -> FollowUpSequence:
    """Create an ACTIVE sequence with steps."""
    sequence = FollowUpSequence(
        id=uuid.uuid4(),
        name="Active Sequence",
        campaign_id=uuid.uuid4(),
        description="Active sequence",
        trigger_type="CALL_COMPLETED",
        trigger_conditions={},
        max_steps=3,
        stop_on_reply=True,
        stop_on_meeting_booked=True,
        status="ACTIVE",
    )
    db_session.add(sequence)
    await db_session.commit()

    # Add steps with templates
    for i in range(3):
        template = FollowUpTemplate(
            id=uuid.uuid4(),
            name=f"Step {i+1} Template",
            template_type="NURTURE" if i > 0 else "INITIAL",
            channel="EMAIL",
            subject_template=f"Step {i+1}: Hello {{name}}",
            body_template=f"Hi {{name}}, this is step {i+1} about {{product}}",
            variables='{"name": "string", "product": "string"}',
            delay_hours=24 * (i + 1),
            priority=50,
            campaign_id=sequence.campaign_id,
            status="ACTIVE",
            version=1,
        )
        db_session.add(template)
        await db_session.flush()

        from backend.app.models.followup import FollowUpSequenceStep
        step = FollowUpSequenceStep(
            id=uuid.uuid4(),
            sequence_id=sequence.id,
            template_id=template.id,
            step_number=i + 1,
            delay_hours_override=None,
            conditions={},
        )
        db_session.add(step)

    await db_session.commit()
    await db_session.refresh(sequence)
    return sequence


@pytest_asyncio.fixture
async def paused_sequence(db_session, test_user) -> FollowUpSequence:
    """Create a PAUSED sequence."""
    sequence = FollowUpSequence(
        id=uuid.uuid4(),
        name="Paused Sequence",
        campaign_id=uuid.uuid4(),
        description="Paused sequence",
        trigger_type="MANUAL",
        trigger_conditions={},
        max_steps=3,
        stop_on_reply=True,
        stop_on_meeting_booked=True,
        status="PAUSED",
    )
    db_session.add(sequence)
    await db_session.commit()
    await db_session.refresh(sequence)
    return sequence


@pytest_asyncio.fixture
async def template_with_variables(db_session, test_user) -> FollowUpTemplate:
    """Create template with variables for testing rendering."""
    template = FollowUpTemplate(
        id=uuid.uuid4(),
        name="Template With Variables",
        template_type="INITIAL",
        channel="EMAIL",
        subject_template="Hello {{name}} - {{product}}",
        body_template="Hi {{name}},\n\nThanks for your interest in {{product}}.\n\nBest,\n{{sender_name}}",
        variables='{"name": "string", "product": "string", "sender_name": "string"}',
        delay_hours=0,
        priority=50,
        campaign_id=uuid.uuid4(),
        status="ACTIVE",
        version=1,
    )
    db_session.add(template)
    await db_session.commit()

    sequence = FollowUpSequence(
        id=uuid.uuid4(),
        name="Variable Test Sequence",
        campaign_id=template.campaign_id,
        description="Sequence for variable testing",
        trigger_type="MANUAL",
        trigger_conditions={},
        max_steps=1,
        stop_on_reply=True,
        stop_on_meeting_booked=True,
        status="ACTIVE",
    )
    db_session.add(sequence)
    await db_session.flush()

    from backend.app.models.followup import FollowUpSequenceStep
    step = FollowUpSequenceStep(
        id=uuid.uuid4(),
        sequence_id=sequence.id,
        template_id=template.id,
        step_number=1,
        delay_hours_override=None,
        conditions={},
    )
    db_session.add(step)
    await db_session.commit()

    template.sequence_id = sequence.id
    return template


# ============================================================
# Webhook Fixtures
# ============================================================

@pytest_asyncio.fixture
async def webhook_endpoint(db_session, test_user) -> WebhookEndpoint:
    """Create a test webhook endpoint."""
    webhook = WebhookEndpoint(
        id=uuid.uuid4(),
        name="Test Webhook",
        url="https://example.com/webhook",
        events=["test.event"],
        secret_encrypted="encrypted_secret",
        active=True,
        retry_policy={"max_attempts": 3, "backoff_seconds": 60},
        tenant_id=test_user.tenant_id,
    )
    db_session.add(webhook)
    await db_session.commit()
    await db_session.refresh(webhook)
    webhook.plain_secret = "test_secret_123"
    return webhook


@pytest_asyncio.fixture
async def webhook_with_secret(db_session, test_user) -> WebhookEndpoint:
    """Create webhook with known secret for signature testing."""
    webhook = WebhookEndpoint(
        id=uuid.uuid4(),
        name="Webhook With Secret",
        url="https://example.com/webhook",
        events=["test.event"],
        secret_encrypted="encrypted_secret",
        active=True,
        retry_policy={"max_attempts": 3, "backoff_seconds": 60},
        tenant_id=test_user.tenant_id,
    )
    db_session.add(webhook)
    await db_session.commit()
    await db_session.refresh(webhook)
    webhook.secret = "test_secret_123"
    return webhook


@pytest_asyncio.fixture
def failing_webhook_url() -> str:
    """URL that will fail for retry testing."""
    return "https://httpstat.us/500"


@pytest_asyncio.fixture
def webhook_url() -> str:
    """Valid webhook URL for testing."""
    return "https://webhook.site/test"


# ============================================================
# Tenant Isolation Fixtures
# ============================================================

@pytest_asyncio.fixture
async def tenant_a_client(async_client, tenant_a_user) -> AsyncClient:
    """Client for tenant A."""
    token = create_access_token(
        subject=str(tenant_a_user.id),
        role=tenant_a_user.role,
        tenant_id=str(tenant_a_user.tenant_id)
    )
    async_client.headers.update({"Authorization": f"Bearer {token}"})
    return async_client


@pytest_asyncio.fixture
async def tenant_a_user(db_session) -> User:
    """Create user for tenant A."""
    user = User(
        id=uuid.uuid4(),
        email="tenant_a@example.com",
        hashed_password=hash_password("password"),
        full_name="Tenant A User",
        role="USER",
        tenant_id=uuid.uuid4(),  # Tenant A
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def tenant_b_campaign(db_session) -> Campaign:
    """Campaign in tenant B."""
    tenant_b_id = uuid.uuid4()
    user = User(
        id=uuid.uuid4(),
        email="tenant_b@example.com",
        hashed_password=hash_password("password"),
        full_name="Tenant B User",
        role="USER",
        tenant_id=tenant_b_id,
        is_active=True,
    )
    db_session.add(user)

    campaign = Campaign(
        id=uuid.uuid4(),
        name="Tenant B Campaign",
        owner_id=user.id,
        tenant_id=tenant_b_id,
        status="ACTIVE",
    )
    db_session.add(campaign)
    await db_session.commit()
    await db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def tenant_b_consent(db_session) -> ConsentRecord:
    """Consent record in tenant B."""
    tenant_b_id = uuid.uuid4()
    record = ConsentRecord(
        id=uuid.uuid4(),
        contact_id=uuid.uuid4(),
        tenant_id=tenant_b_id,
        channel="VOICE",
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        consent_type="EXPLICIT",
        status="GRANTED",
        granted_at=datetime.now(timezone.utc),
    )
    db_session.add(record)
    await db_session.commit()
    await db_session.refresh(record)
    return record


@pytest_asyncio.fixture
async def tenant_b_webhook(db_session) -> WebhookEndpoint:
    """Webhook in tenant B."""
    tenant_b_id = uuid.uuid4()
    webhook = WebhookEndpoint(
        id=uuid.uuid4(),
        name="Tenant B Webhook",
        url="https://example.com/webhook",
        events=["test.event"],
        secret_encrypted="encrypted",
        active=True,
        tenant_id=tenant_b_id,
    )
    db_session.add(webhook)
    await db_session.commit()
    await db_session.refresh(webhook)
    return webhook


# ============================================================
# Other Fixtures
# ============================================================

@pytest_asyncio.fixture
async def old_audit_logs(db_session):
    """Create old audit logs for retention testing."""
    from backend.app.models.audit import AuditLog
    logs = []
    for i in range(10):
        log = AuditLog(
            id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            action="CREATE",
            resource_type="campaign",
            resource_id=uuid.uuid4(),
            changes={"test": "data"},
            ip_address="127.0.0.1",
            timestamp=datetime.now(timezone.utc) - timedelta(days=60),
        )
        db_session.add(log)
        logs.append(log)
    await db_session.commit()
    return logs


@pytest_asyncio.fixture
async def old_recordings(db_session, tmp_path):
    """Create old recording files for retention testing."""
    from backend.app.models.call import CallRecording
    recordings = []
    for i in range(5):
        file_path = tmp_path / f"recording_{i}.wav"
        file_path.write_bytes(b"fake audio data")

        recording = CallRecording(
            id=uuid.uuid4(),
            call_id=uuid.uuid4(),
            format="wav",
            duration_seconds=60,
            size_bytes=1024,
            storage_path=str(file_path),
            created_at=datetime.now(timezone.utc) - timedelta(days=120),
        )
        db_session.add(recording)
        recordings.append(recording)
    await db_session.commit()
    return recordings


@pytest_asyncio.fixture
async def old_completed_jobs(db_session):
    """Create old completed jobs for archival testing."""
    from backend.app.models.scheduler import ScheduledJob
    jobs = []
    for i in range(10):
        job = ScheduledJob(
            id=uuid.uuid4(),
            job_type="TEST",
            campaign_id=uuid.uuid4(),
            payload={"test": True},
            priority=100,
            scheduled_at=datetime.now(timezone.utc) - timedelta(days=60),
            status="COMPLETED",
            completed_at=datetime.now(timezone.utc) - timedelta(days=60),
            started_at=datetime.now(timezone.utc) - timedelta(days=60),
        )
        db_session.add(job)
        jobs.append(job)
    await db_session.commit()
    return jobs


@pytest_asyncio.fixture
async def test_recording(db_session, tmp_path):
    """Create a test recording file."""
    from backend.app.models.call import CallRecording
    file_path = tmp_path / "test_recording.wav"
    file_path.write_bytes(b"encrypted_audio_data")

    recording = CallRecording(
        id=uuid.uuid4(),
        call_id=uuid.uuid4(),
        format="wav",
        duration_seconds=60,
        size_bytes=1024,
        storage_path=str(file_path),
    )
    db_session.add(recording)
    await db_session.commit()
    await db_session.refresh(recording)
    return recording


@pytest_asyncio.fixture
async def test_audit_log(db_session):
    """Create a test audit log."""
    from backend.app.models.audit import AuditLog
    log = AuditLog(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        action="UPDATE",
        resource_type="campaign",
        resource_id=uuid.uuid4(),
        changes={"name": "updated"},
        ip_address="127.0.0.1",
        integrity_hash="test_hash",
    )
    db_session.add(log)
    await db_session.commit()
    await db_session.refresh(log)
    return log


@pytest_asyncio.fixture
async def test_webhook(db_session, test_user):
    """Create a test webhook."""
    webhook = WebhookEndpoint(
        id=uuid.uuid4(),
        name="Test Webhook",
        url="https://example.com/webhook",
        events=["test.event"],
        secret_encrypted="encrypted",
        active=True,
        tenant_id=test_user.tenant_id,
    )
    db_session.add(webhook)
    await db_session.commit()
    await db_session.refresh(webhook)
    webhook.plain_secret = "test_secret"
    return webhook


@pytest_asyncio.fixture
async def tenant_with_business_hours(db_session, test_user):
    """Tenant with business hours configured."""
    # Update user's tenant settings
    # This would normally be in a tenant settings table
    class TenantSettings:
        campaign_id = test_user.id  # placeholder
        timezone = "America/New_York"
        business_hours_start = "09:00"
        business_hours_end = "17:00"
    return TenantSettings()


@pytest_asyncio.fixture
async def contact_with_followups(db_session, test_user):
    """Contact with pending follow-up tasks."""
    from backend.app.models.followup import FollowUpTask, FollowUpTaskStatus
    contact_id = uuid.uuid4()

    for i in range(3):
        task = FollowUpTask(
            id=uuid.uuid4(),
            sequence_id=uuid.uuid4(),
            template_id=uuid.uuid4(),
            contact_id=contact_id,
            channel="EMAIL",
            subject=f"Follow-up {i+1}",
            body=f"Body {i+1}",
            scheduled_at=datetime.now(timezone.utc) + timedelta(hours=24 * i),
            status=FollowUpTaskStatus.PENDING,
            retry_count=0,
            max_retries=3,
        )
        db_session.add(task)

    await db_session.commit()

    class Contact:
        id = contact_id
    return Contact()


@pytest_asyncio.fixture
async def failing_job_handler():
    """Mock failing job handler for retry testing."""
    # This would be a mock service that fails
    return MagicMock()


# ============================================================
# Test Configuration
# ============================================================

def pytest_configure(config):
    """Configure pytest for async tests."""
    config.addinivalue_line(
        "markers", "asyncio: mark test as async"
    )


# Ensure asyncio mode
@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()