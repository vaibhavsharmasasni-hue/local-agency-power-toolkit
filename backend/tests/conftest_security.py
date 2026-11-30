"""
Security and Acceptance Test Fixtures - Phase 08
Provides all fixtures needed for test_security_acceptance.py
"""

import os
import sys
import tempfile
import pytest
import pytest_asyncio
import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator, Dict, Any
from unittest.mock import AsyncMock, MagicMock
from httpx import AsyncClient, ASGITransport
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from fastapi import Header, HTTPException, status

# CRITICAL: Set testing environment variables BEFORE importing app
# This MUST be done before app.main is imported to enable test-mode rate limits
# SLOWAPI_DISABLE_RATELIMIT is NOT set here - rate limits are configured with
# test-appropriate thresholds in main.py (50/min in TESTING mode)
os.environ['TESTING'] = 'true'
os.environ['TESTING_RATE_LIMIT'] = '100000'

# FastAPI app import - must come after env vars are set
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.main import app
from app.migrations.manager import run_migrations
from app.models.user import User
from app.models.campaign import Campaign, CampaignStatus
from app.models.consent import ConsentRecord, ConsentStatus, ConsentProvenance, CommunicationChannel
from app.models.scheduler import ScheduledCallJob as ScheduledJob, JobStatus
from app.models.followup import FollowUpTemplate, FollowUpSequence, FollowUpTask
from app.models.webhook import WebhookEndpoint
from app.models.audit import AuditLog
from app.models.client_company import ClientCompany
from app.models.refresh_token import RefreshToken  # noqa: F401 - register table for create_all
from app.models.base import Base
from app.services.auth import create_access_token, create_refresh_token, hash_password
from app.services.cleanup import cleanup_audit_logs, cleanup_recordings, archive_completed_jobs


# ============================================================
# Database & Session Fixtures
# ============================================================

@pytest_asyncio.fixture
async def async_db_session():
    """Provide an isolated async database session for each test."""
    # Use a temporary file to avoid permission issues
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        temp_db_path = tmp.name

    try:
        # Remove any leftover test db
        if os.path.exists(temp_db_path):
            try:
                os.remove(temp_db_path)
            except PermissionError:
                pass  # Ignore permission errors

        # Create async engine with temporary database
        async_database_url = f"sqlite+aiosqlite:///{temp_db_path}"
        async_engine = create_async_engine(
            async_database_url,
            echo=False,
            future=True,
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(async_engine.sync_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        # Create all tables from models (migrations don't cover new models)
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        # Create session factory
        AsyncSessionLocal = async_sessionmaker(
            bind=async_engine,
            class_=AsyncSession,
            autoflush=False,
            expire_on_commit=False,
        )

        async with AsyncSessionLocal() as session:
            yield session
            await session.rollback()

        await async_engine.dispose()

    finally:
        if os.path.exists(temp_db_path):
            try:
                os.remove(temp_db_path)
            except PermissionError:
                pass


@pytest_asyncio.fixture
async def async_client(async_db_session) -> AsyncGenerator[AsyncClient, None]:
    """Provide an async HTTP client for API testing with test database override."""
    from app.database_async import get_db_session
    from app.database import get_db
    from app.api.deps import get_current_client_id, get_current_user

    # Override the async database dependency
    async def override_get_db():
        yield async_db_session

    # Override the sync database dependency for login endpoint
    def override_get_sync_db():
        # Create a sync session using the same database file
        import sqlite3
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session
        # Get the database URL from the async session
        db_url = str(async_db_session.bind.url).replace("+aiosqlite", "")
        sync_engine = create_engine(db_url)
        SessionLocal = sessionmaker(bind=sync_engine, class_=Session, autoflush=False, expire_on_commit=False)
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    # Override the tenant/client ID dependency to use test tenant
    def override_get_current_client_id():
        return "dev-client-00000000-0000-0000-0000-000000000001"

    # Override the current user dependency to extract from auth header
    def override_get_current_user(authorization: str = Header(None)):
        if not authorization:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authorization header required",
            )
        if not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authorization header format",
            )
        token = authorization[7:]
        from app.services.auth import decode_access_token
        payload = decode_access_token(token)
        if not payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
            )
        return {
            "user_id": payload.get("sub"),
            "role": payload.get("role", "USER"),
            "tenant_id": payload.get("tenant_id"),
        }

    app.dependency_overrides[get_db_session] = override_get_db
    app.dependency_overrides[get_db] = override_get_sync_db
    app.dependency_overrides[get_current_client_id] = override_get_current_client_id
    app.dependency_overrides[get_current_user] = override_get_current_user

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()


# ============================================================
# Authentication Fixtures
# ============================================================

@pytest_asyncio.fixture
async def test_client_company(async_db_session) -> ClientCompany:
    """Create a test client company."""
    company = ClientCompany(
        id=str(uuid.uuid4()),
        name="Test Company",
        website="https://test.com",
        is_active=True,
    )
    async_db_session.add(company)
    await async_db_session.commit()
    await async_db_session.refresh(company)
    return company


@pytest_asyncio.fixture
async def test_user(async_db_session, test_client_company) -> User:
    """Create a test user."""
    user = User(
        id=str(uuid.uuid4()),
        email="test@example.com",
        hashed_password=hash_password("testpassword123"),
        full_name="Test User",
        role="USER",
        client_company_id=test_client_company.id,
        is_active=True,
    )
    async_db_session.add(user)
    await async_db_session.commit()
    await async_db_session.refresh(user)
    user.plain_password = "testpassword123"
    return user


@pytest_asyncio.fixture
async def admin_user(async_db_session, test_client_company) -> User:
    """Create an admin user."""
    user = User(
        id=str(uuid.uuid4()),
        email="admin@example.com",
        hashed_password=hash_password("adminpassword123"),
        full_name="Admin User",
        role="ADMIN",
        client_company_id=test_client_company.id,
        is_active=True,
    )
    async_db_session.add(user)
    await async_db_session.commit()
    await async_db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def manager_user(async_db_session, test_client_company) -> User:
    """Create a manager user."""
    user = User(
        id=str(uuid.uuid4()),
        email="manager@example.com",
        hashed_password=hash_password("managerpassword123"),
        full_name="Manager User",
        role="MANAGER",
        client_company_id=test_client_company.id,
        is_active=True,
    )
    async_db_session.add(user)
    await async_db_session.commit()
    await async_db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def agent_user(async_db_session, test_client_company) -> User:
    """Create an agent user."""
    user = User(
        id=str(uuid.uuid4()),
        email="agent@example.com",
        hashed_password=hash_password("agentpassword123"),
        full_name="Agent User",
        role="AGENT",
        client_company_id=test_client_company.id,
        is_active=True,
    )
    async_db_session.add(user)
    await async_db_session.commit()
    await async_db_session.refresh(user)
    return user


@pytest_asyncio.fixture
def auth_headers(test_user) -> Dict[str, str]:
    """Generate auth headers for test user."""
    token = create_access_token(subject=str(test_user.id), role=test_user.role, tenant_id=str(test_user.client_company_id))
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
        tenant_id=str(test_user.client_company_id),
        expires_delta=timedelta(seconds=-1)  # Already expired
    )
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
def refresh_token(test_user) -> str:
    """Generate a refresh token."""
    return create_refresh_token(subject=str(test_user.id), tenant_id=str(test_user.client_company_id))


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
async def test_campaign(async_db_session, test_user, test_client_company) -> Campaign:
    """Create a test campaign."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Test Campaign",
        description="Test campaign for testing",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status="DRAFT",  # Use DRAFT so it can be updated
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    await async_db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def active_campaign(async_db_session, test_user, test_client_company) -> Campaign:
    """Create an active campaign."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Active Campaign",
        description="Active campaign",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status=CampaignStatus.ACTIVE,
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    await async_db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def paused_campaign(async_db_session, test_user, test_client_company) -> Campaign:
    """Create a paused campaign."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Paused Campaign",
        description="Paused campaign",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status=CampaignStatus.PAUSED,
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    await async_db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def emergency_stopped_campaign(async_db_session, test_user, test_client_company) -> Campaign:
    """Create an emergency-stopped campaign."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Emergency Stopped Campaign",
        description="Emergency stopped campaign",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status=CampaignStatus.EMERGENCY_STOPPED,
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    await async_db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def other_tenant_campaign_id(async_db_session, admin_user) -> str:
    """Create a campaign in another tenant (different client company)."""
    # Create a different client company for the other tenant
    other_company = ClientCompany(
        id=str(uuid.uuid4()),
        name="Other Tenant Company",
        website="https://other-tenant.com",
        is_active=True,
    )
    async_db_session.add(other_company)
    await async_db_session.commit()

    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Other Tenant Campaign",
        description="Campaign in different tenant",
        purpose="test",
        created_by=admin_user.id,
        tenant_id=other_company.id,
        client_company_id=other_company.id,  # Different tenant
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    await async_db_session.refresh(campaign)
    return str(campaign.id)


@pytest_asyncio.fixture
def own_campaign_id(test_campaign) -> str:
    """Get own campaign ID."""
    return str(test_campaign.id)


@pytest_asyncio.fixture
async def other_user_campaign_id(async_db_session, admin_user) -> str:
    """Create a campaign owned by another user."""
    other_user = User(
        id=str(uuid.uuid4()),
        email="other@example.com",
        hashed_password=hash_password("password"),
        full_name="Other User",
        role="USER",
        client_company_id=admin_user.client_company_id,
        is_active=True,
    )
    async_db_session.add(other_user)
    await async_db_session.commit()

    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Other User Campaign",
        description="Campaign owned by another user",
        purpose="test",
        created_by=other_user.id,
        tenant_id=admin_user.client_company_id,
        client_company_id=admin_user.client_company_id,
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    await async_db_session.refresh(campaign)
    return str(campaign.id)


# ============================================================
# Consent Fixtures
# ============================================================

@pytest_asyncio.fixture
async def consent_record(async_db_session, test_user, test_contact) -> ConsentRecord:
    """Create a test consent record."""
    record = ConsentRecord(
        id=str(uuid.uuid4()),
        contact_id=test_contact.id,
        tenant_id=test_user.tenant_id,
        channel=CommunicationChannel.VOICE,
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        provenance=ConsentProvenance.EXPLICIT_OPT_IN,
        status=ConsentStatus.GRANTED,
        expires_at=datetime.now(timezone.utc) + timedelta(days=365),
    )
    async_db_session.add(record)
    await async_db_session.commit()
    await async_db_session.refresh(record)
    record.raw_contact_value = "+15559876543"
    return record


@pytest_asyncio.fixture
async def campaign_no_consent(async_db_session, test_user, test_client_company) -> Campaign:
    """Campaign with contact that has no consent."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="No Consent Campaign",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_revoked_consent(async_db_session, test_user, test_client_company, test_contact) -> Campaign:
    """Campaign with contact that has revoked consent."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Revoked Consent Campaign",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()

    # Add revoked consent record
    record = ConsentRecord(
        id=str(uuid.uuid4()),
        contact_id=test_contact.id,
        tenant_id=test_client_company.id,
        channel=CommunicationChannel.VOICE,
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        provenance=ConsentProvenance.EXPLICIT_OPT_IN,
        status=ConsentStatus.REVOKED,
        revoked_at=datetime.now(timezone.utc),
    )
    async_db_session.add(record)
    await async_db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_expired_consent(async_db_session, test_user, test_client_company, test_contact) -> Campaign:
    """Campaign with contact that has expired consent."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Expired Consent Campaign",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()

    record = ConsentRecord(
        id=str(uuid.uuid4()),
        contact_id=test_contact.id,
        tenant_id=test_client_company.id,
        channel=CommunicationChannel.VOICE,
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        provenance=ConsentProvenance.EXPLICIT_OPT_IN,
        status=ConsentStatus.EXPIRED,
        expires_at=datetime.now(timezone.utc) - timedelta(days=30),
    )
    async_db_session.add(record)
    await async_db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_dnc_contact(async_db_session, test_user, test_client_company, test_contact) -> Campaign:
    """Campaign with DNC-listed contact."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="DNC Campaign",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()

    # For DNC, we should use DoNotContactRecord, not ConsentRecord
    from app.models.consent import DoNotContactRecord
    dnc_record = DoNotContactRecord(
        id=str(uuid.uuid4()),
        contact_id=test_contact.id,
        tenant_id=test_client_company.id,
        applies_to_all_channels=True,
        applies_to_all_purposes=True,
        reason="Customer requested DNC",
        source="customer_request",
    )
    async_db_session.add(dnc_record)
    await async_db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_valid_consent(async_db_session, test_user, test_client_company, test_contact) -> Campaign:
    """Campaign with valid consent."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Valid Consent Campaign",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()

    record = ConsentRecord(
        id=str(uuid.uuid4()),
        contact_id=test_contact.id,
        tenant_id=test_client_company.id,
        channel=CommunicationChannel.VOICE,
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        provenance=ConsentProvenance.EXPLICIT_OPT_IN,
        status=ConsentStatus.GRANTED,
        expires_at=datetime.now(timezone.utc) + timedelta(days=365),
    )
    async_db_session.add(record)
    await async_db_session.commit()
    return campaign


@pytest_asyncio.fixture
async def campaign_with_pending_jobs(async_db_session, test_user, test_client_company, test_contact) -> Campaign:
    """Campaign with pending jobs for a contact."""
    import json
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Campaign With Pending Jobs",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()

    # Add consent
    record = ConsentRecord(
        id=str(uuid.uuid4()),
        contact_id=test_contact.id,
        tenant_id=test_client_company.id,
        channel=CommunicationChannel.VOICE,
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        provenance=ConsentProvenance.EXPLICIT_OPT_IN,
        status=ConsentStatus.GRANTED,
    )
    async_db_session.add(record)

    # Add pending jobs
    for i in range(3):
        job = ScheduledJob(
            id=str(uuid.uuid4()),
            tenant_id=test_client_company.id,
            job_type="OUTBOUND_CALL",
            campaign_id=campaign.id,
            contact_id=test_contact.id,
            job_metadata=json.dumps({"test": True, "index": i}),
            priority=100,
            scheduled_at=datetime.now(timezone.utc),
            status=JobStatus.SCHEDULED,
            phone_number="+15551234567",
            direction="outbound",
            language="en",
            timezone="UTC",
            created_by=test_user.id,
            idempotency_key=f"test-idempotency-key-{i}-{str(uuid.uuid4())[:8]}",
        )
        async_db_session.add(job)

    await async_db_session.commit()
    campaign.contact_id = test_contact.id
    return campaign


# ============================================================
# Scheduler Fixtures
# ============================================================

@pytest_asyncio.fixture
async def active_campaign_with_jobs(async_db_session, test_user, test_client_company, test_contact) -> Campaign:
    """Campaign with active jobs."""
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Campaign With Jobs",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status=CampaignStatus.ACTIVE,
    )
    async_db_session.add(campaign)
    await async_db_session.commit()

    for i in range(5):
        job = ScheduledJob(
            id=str(uuid.uuid4()),
            tenant_id=test_client_company.id,
            job_type="OUTBOUND_CALL",
            campaign_id=campaign.id,
            contact_id=test_contact.id,
            job_metadata='{"test": true}',
            priority=100,
            scheduled_at=datetime.now(timezone.utc),
            status=JobStatus.SCHEDULED,
            phone_number="+15551234567",
            direction="outbound",
            language="en",
            timezone="UTC",
            created_by=test_user.id,
            idempotency_key=f"test-idempotency-key-{i}-{str(uuid.uuid4())[:8]}",
        )
        async_db_session.add(job)

    await async_db_session.commit()
    return campaign


# ============================================================
# Follow-up Fixtures
# ============================================================

@pytest_asyncio.fixture
async def draft_template(async_db_session, test_user, test_client_company, test_campaign) -> FollowUpTemplate:
    """Create a DRAFT template."""
    template = FollowUpTemplate(
        id=str(uuid.uuid4()),
        tenant_id=test_client_company.id,
        campaign_id=test_campaign.id,
        name="Draft Template",
        template_type="CUSTOM",
        channel="EMAIL",
        subject_template="Hello {{name}}",
        body_template="Hi {{name}}, check out {{product}}",
        variables='{"name": "string", "product": "string"}',
        delay_hours=24,
        priority=50,
        status="DRAFT",
        version=1,
        created_by=test_user.id,
    )
    async_db_session.add(template)
    await async_db_session.commit()
    await async_db_session.refresh(template)
    return template


@pytest_asyncio.fixture
async def draft_sequence(async_db_session, test_user, test_client_company, test_campaign) -> FollowUpSequence:
    """Create a DRAFT sequence."""
    import json
    sequence = FollowUpSequence(
        id=str(uuid.uuid4()),
        tenant_id=test_client_company.id,
        campaign_id=test_campaign.id,
        name="Draft Sequence",
        description="Draft sequence",
        trigger_type="MANUAL",
        trigger_conditions=json.dumps({}),
        max_steps=3,
        stop_on_reply=True,
        stop_on_meeting_booked=True,
        status="DRAFT",
        created_by=test_user.id,
    )
    async_db_session.add(sequence)
    await async_db_session.commit()
    await async_db_session.refresh(sequence)
    return sequence


@pytest_asyncio.fixture
async def active_sequence(async_db_session, test_user, test_client_company, test_campaign) -> FollowUpSequence:
    """Create an ACTIVE sequence with steps."""
    import json
    sequence = FollowUpSequence(
        id=str(uuid.uuid4()),
        tenant_id=test_client_company.id,
        campaign_id=test_campaign.id,
        name="Active Sequence",
        description="Active sequence",
        trigger_type="CALL_COMPLETED",
        trigger_conditions=json.dumps({}),
        max_steps=3,
        stop_on_reply=True,
        stop_on_meeting_booked=True,
        status="ACTIVE",
        created_by=test_user.id,
    )
    async_db_session.add(sequence)
    await async_db_session.commit()

    # Add steps with templates
    for i in range(3):
        template = FollowUpTemplate(
            id=str(uuid.uuid4()),
            tenant_id=test_client_company.id,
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
            created_by=test_user.id,
        )
        async_db_session.add(template)
        await async_db_session.flush()

        from app.models.followup import FollowUpSequenceStep
        step = FollowUpSequenceStep(
            id=str(uuid.uuid4()),
            tenant_id=test_client_company.id,
            sequence_id=sequence.id,
            template_id=template.id,
            step_number=i + 1,
            delay_hours_override=None,
            conditions=json.dumps({}),
        )
        async_db_session.add(step)

    await async_db_session.commit()
    await async_db_session.refresh(sequence)
    return sequence


@pytest_asyncio.fixture
async def paused_sequence(async_db_session, test_user, test_client_company, test_campaign) -> FollowUpSequence:
    """Create a PAUSED sequence."""
    import json
    sequence = FollowUpSequence(
        id=str(uuid.uuid4()),
        tenant_id=test_client_company.id,
        campaign_id=test_campaign.id,
        name="Paused Sequence",
        description="Paused sequence",
        trigger_type="MANUAL",
        trigger_conditions=json.dumps({}),
        max_steps=3,
        stop_on_reply=True,
        stop_on_meeting_booked=True,
        status="PAUSED",
        created_by=test_user.id,
    )
    async_db_session.add(sequence)
    await async_db_session.commit()
    await async_db_session.refresh(sequence)
    return sequence


@pytest_asyncio.fixture
async def template_with_variables(async_db_session, test_user) -> FollowUpTemplate:
    """Create template with variables for testing rendering."""
    template = FollowUpTemplate(
        id=str(uuid.uuid4()),
        name="Template With Variables",
        template_type="INITIAL",
        channel="EMAIL",
        subject_template="Hello {{name}} - {{product}}",
        body_template="Hi {{name}},\n\nThanks for your interest in {{product}}.\n\nBest,\n{{sender_name}}",
        variables='{"name": "string", "product": "string", "sender_name": "string"}',
        delay_hours=0,
        priority=50,
        campaign_id=str(uuid.uuid4()),
        status="ACTIVE",
        version=1,
    )
    async_db_session.add(template)
    await async_db_session.commit()

    sequence = FollowUpSequence(
        id=str(uuid.uuid4()),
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
    async_db_session.add(sequence)
    await async_db_session.flush()

    from app.models.followup import FollowUpSequenceStep
    step = FollowUpSequenceStep(
        id=str(uuid.uuid4()),
        sequence_id=sequence.id,
        template_id=template.id,
        step_number=1,
        delay_hours_override=None,
        conditions={},
    )
    async_db_session.add(step)
    await async_db_session.commit()

    template.sequence_id = sequence.id
    return template


# ============================================================
# Webhook Fixtures
# ============================================================

@pytest_asyncio.fixture
async def webhook_endpoint(async_db_session, test_user) -> WebhookEndpoint:
    """Create a test webhook endpoint."""
    import json
    webhook = WebhookEndpoint(
        id=str(uuid.uuid4()),
        name="Test Webhook",
        url="https://example.com/webhook",
        events=["test.event"],
        secret_encrypted="encrypted_secret",
        active=True,
        retry_policy=json.dumps({"max_attempts": 3, "backoff_seconds": 60}),
        tenant_id=test_user.tenant_id,
        created_by=test_user.id,
    )
    async_db_session.add(webhook)
    await async_db_session.commit()
    await async_db_session.refresh(webhook)
    webhook.plain_secret = "test_secret_123"
    return webhook


@pytest_asyncio.fixture
async def webhook_with_secret(async_db_session, test_user) -> WebhookEndpoint:
    """Create webhook with known secret for signature testing."""
    import json
    import base64
    # Encrypt the secret (base64 for testing)
    secret = "test_secret_123"
    encrypted_secret = base64.b64encode(secret.encode()).decode()
    webhook = WebhookEndpoint(
        id=str(uuid.uuid4()),
        name="Webhook With Secret",
        url="https://example.com/webhook",
        events=["test.event"],
        secret_encrypted=encrypted_secret,
        active=True,
        retry_policy=json.dumps({"max_attempts": 3, "backoff_seconds": 60}),
        tenant_id=test_user.tenant_id,
        created_by=test_user.id,
    )
    async_db_session.add(webhook)
    await async_db_session.commit()
    await async_db_session.refresh(webhook)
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
async def tenant_a_user(async_db_session, test_client_company) -> User:
    """Create user for tenant A."""
    user = User(
        id=str(uuid.uuid4()),
        email="tenant_a@example.com",
        hashed_password=hash_password("password"),
        full_name="Tenant A User",
        role="USER",
        client_company_id=test_client_company.id,  # Tenant A
        is_active=True,
    )
    async_db_session.add(user)
    await async_db_session.commit()
    await async_db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def tenant_b_campaign(async_db_session) -> Campaign:
    """Campaign in tenant B."""
    tenant_b_id = str(uuid.uuid4())
    # Create client company for tenant B
    tenant_b_company = ClientCompany(
        id=tenant_b_id,
        name="Tenant B Company",
        website="https://tenantb.com",
        is_active=True,
    )
    async_db_session.add(tenant_b_company)
    await async_db_session.commit()
    await async_db_session.refresh(tenant_b_company)

    user = User(
        id=str(uuid.uuid4()),
        email="tenant_b@example.com",
        hashed_password=hash_password("password"),
        full_name="Tenant B User",
        role="USER",
        client_company_id=tenant_b_id,
        is_active=True,
    )
    async_db_session.add(user)
    await async_db_session.commit()
    await async_db_session.refresh(user)

    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Tenant B Campaign",
        purpose="test",
        created_by=user.id,
        tenant_id=tenant_b_id,
        client_company_id=tenant_b_id,
        status="ACTIVE",
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    await async_db_session.refresh(campaign)
    return campaign


@pytest_asyncio.fixture
async def tenant_b_consent(async_db_session) -> ConsentRecord:
    """Consent record in tenant B."""
    tenant_b_id = str(uuid.uuid4())
    # Create client company for tenant B
    tenant_b_company = ClientCompany(
        id=tenant_b_id,
        name="Tenant B Company",
        website="https://tenantb.com",
        is_active=True,
    )
    async_db_session.add(tenant_b_company)
    await async_db_session.commit()
    await async_db_session.refresh(tenant_b_company)

    # Create a prospect company for the contact
    from app.models.prospect_company import ProspectCompany
    prospect_company = ProspectCompany(
        id=str(uuid.uuid4()),
        client_company_id=tenant_b_id,
        name="Tenant B Prospect",
        website="https://prospectb.com",
        is_deleted=False,
    )
    async_db_session.add(prospect_company)
    await async_db_session.commit()
    await async_db_session.refresh(prospect_company)

    # Create a contact for tenant B
    from app.models.contact import Contact
    contact = Contact(
        id=str(uuid.uuid4()),
        prospect_company_id=prospect_company.id,
        client_company_id=tenant_b_id,
        name="Tenant B Contact",
        email="contact@tenantb.com",
        phone="+15559876543",
        job_title="CTO",
        verification_status="verified",
        outreach_eligibility="OPTED_IN",
        is_suppressed=False,
        is_deleted=False,
    )
    async_db_session.add(contact)
    await async_db_session.commit()
    await async_db_session.refresh(contact)

    record = ConsentRecord(
        id=str(uuid.uuid4()),
        contact_id=contact.id,
        tenant_id=tenant_b_id,
        client_id=tenant_b_id,
        channel="VOICE",
        contact_value="+15559876543",
        contact_value_hash="hashed_value",
        status="GRANTED",
        purpose="SALES_OUTREACH",
        provenance="EXPLICIT_OPT_IN",
    )
    async_db_session.add(record)
    await async_db_session.commit()
    await async_db_session.refresh(record)
    return record


@pytest_asyncio.fixture
async def tenant_b_webhook(async_db_session) -> WebhookEndpoint:
    """Webhook in tenant B."""
    tenant_b_id = str(uuid.uuid4())
    # Create client company for tenant B
    tenant_b_company = ClientCompany(
        id=tenant_b_id,
        name="Tenant B Company",
        website="https://tenantb.com",
        is_active=True,
    )
    async_db_session.add(tenant_b_company)

    webhook = WebhookEndpoint(
        id=str(uuid.uuid4()),
        name="Tenant B Webhook",
        url="https://example.com/webhook",
        events=["test.event"],
        secret_encrypted="encrypted",
        active=True,
        tenant_id=tenant_b_id,
        created_by=tenant_b_id,
    )
    async_db_session.add(webhook)
    await async_db_session.commit()
    await async_db_session.refresh(webhook)
    return webhook


# ============================================================
# Other Fixtures
# ============================================================

@pytest_asyncio.fixture
async def old_audit_logs(async_db_session):
    """Create old audit logs for retention testing."""
    from app.models.audit import AuditLog
    import json
    logs = []
    for i in range(10):
        log = AuditLog(
            id=str(uuid.uuid4()),
            user_id=str(uuid.uuid4()),
            action="CREATE",
            resource_type="campaign",
            resource_id=str(uuid.uuid4()),
            changes=json.dumps({"test": "data"}),
            ip_address="127.0.0.1",
            timestamp=datetime.now(timezone.utc) - timedelta(days=60),
        )
        async_db_session.add(log)
        logs.append(log)
    await async_db_session.commit()
    return logs


@pytest_asyncio.fixture
async def old_recordings(async_db_session, tmp_path):
    """Create old recording files for retention testing."""
    from app.models.call import CallRecording
    recordings = []
    for i in range(5):
        file_path = tmp_path / f"recording_{i}.wav"
        file_path.write_bytes(b"fake audio data")

        recording = CallRecording(
            id=str(uuid.uuid4()),
            call_id=str(uuid.uuid4()),
            format="wav",
            duration_seconds=60,
            size_bytes=1024,
            storage_path=str(file_path),
            created_at=datetime.now(timezone.utc) - timedelta(days=120),
        )
        async_db_session.add(recording)
        recordings.append(recording)
    await async_db_session.commit()
    return recordings


@pytest_asyncio.fixture
async def old_completed_jobs(async_db_session, test_campaign, test_user, test_client_company, test_contact):
    """Create old completed jobs for archival testing."""
    from app.models.scheduler import ScheduledCallJob as ScheduledJob
    import json
    jobs = []
    for i in range(10):
        job = ScheduledJob(
            id=str(uuid.uuid4()),
            tenant_id=str(test_client_company.id),
            campaign_id=str(test_campaign.id),
            job_type="TEST",
            contact_id=str(test_contact.id),
            phone_number="+15551234567",
            job_metadata=json.dumps({"test": True}),
            priority=100,
            scheduled_at=datetime.now(timezone.utc) - timedelta(days=60),
            status="COMPLETED",
            completed_at=datetime.now(timezone.utc) - timedelta(days=60),
            started_at=datetime.now(timezone.utc) - timedelta(days=60),
            idempotency_key=f"test-idempotency-key-{i}-{uuid.uuid4()}",
            created_by=str(test_user.id),
        )
        async_db_session.add(job)
        jobs.append(job)
    await async_db_session.commit()
    return jobs


@pytest_asyncio.fixture
async def test_recording(async_db_session, tmp_path):
    """Create a test recording file."""
    from app.models.call import CallRecording
    file_path = tmp_path / "test_recording.wav"
    file_path.write_bytes(b"encrypted_audio_data")

    recording = CallRecording(
        id=str(uuid.uuid4()),
        call_id=str(uuid.uuid4()),
        format="wav",
        duration_seconds=60,
        size_bytes=1024,
        storage_path=str(file_path),
    )
    async_db_session.add(recording)
    await async_db_session.commit()
    await async_db_session.refresh(recording)
    return recording


@pytest_asyncio.fixture
async def test_audit_log(async_db_session):
    """Create a test audit log."""
    from app.models.audit import AuditLog
    import json
    log = AuditLog(
        id=str(uuid.uuid4()),
        user_id=str(uuid.uuid4()),
        action="UPDATE",
        resource_type="campaign",
        resource_id=str(uuid.uuid4()),
        changes=json.dumps({"name": "updated"}),
        ip_address="127.0.0.1",
        integrity_hash="test_hash",
    )
    async_db_session.add(log)
    await async_db_session.commit()
    await async_db_session.refresh(log)
    return log


@pytest_asyncio.fixture
async def test_webhook(async_db_session, test_user):
    """Create a test webhook."""
    import json
    webhook = WebhookEndpoint(
        id=str(uuid.uuid4()),
        name="Test Webhook",
        url="https://example.com/webhook",
        events=["test.event"],
        secret_encrypted="encrypted",
        active=True,
        retry_policy=json.dumps({"max_attempts": 3, "backoff_seconds": 60}),
        tenant_id=test_user.tenant_id,
        created_by=test_user.id,
    )
    async_db_session.add(webhook)
    await async_db_session.commit()
    await async_db_session.refresh(webhook)
    webhook.plain_secret = "test_secret"
    return webhook


@pytest_asyncio.fixture
async def tenant_with_business_hours(async_db_session, test_user, test_client_company):
    """Tenant with business hours configured."""
    # Create an active campaign for this tenant
    campaign = Campaign(
        id=str(uuid.uuid4()),
        name="Business Hours Campaign",
        description="Campaign for business hours testing",
        purpose="test",
        created_by=test_user.id,
        tenant_id=test_client_company.id,
        client_company_id=test_client_company.id,
        status=CampaignStatus.ACTIVE,
    )
    async_db_session.add(campaign)
    await async_db_session.commit()
    await async_db_session.refresh(campaign)

    # Return settings with actual campaign_id
    class TenantSettings:
        campaign_id = str(campaign.id)
        timezone = "America/New_York"
        business_hours_start = "09:00"
        business_hours_end = "17:00"
    return TenantSettings()


@pytest_asyncio.fixture
async def test_prospect_company(async_db_session, test_client_company):
    """Create a test prospect company."""
    from app.models.prospect_company import ProspectCompany
    prospect = ProspectCompany(
        id=str(uuid.uuid4()),
        client_company_id=test_client_company.id,
        name="Test Prospect Company",
        website="https://prospect.com",
        industry="Technology",
        verification_status="verified",
    )
    async_db_session.add(prospect)
    await async_db_session.commit()
    await async_db_session.refresh(prospect)
    return prospect


@pytest_asyncio.fixture
async def test_contact(async_db_session, test_user, test_client_company, test_prospect_company):
    """Create a test contact."""
    from app.models.contact import Contact
    contact = Contact(
        id=str(uuid.uuid4()),
        prospect_company_id=test_prospect_company.id,
        client_company_id=test_client_company.id,
        name="Test Contact",
        email="contact@test.com",
        phone="+15551234567",
        job_title="CTO",
        verification_status="verified",
        outreach_eligibility="OPTED_IN",
        is_suppressed=False,
        is_deleted=False,
    )
    async_db_session.add(contact)
    await async_db_session.commit()
    await async_db_session.refresh(contact)
    return contact


@pytest_asyncio.fixture
async def contact_with_followups(async_db_session, test_user, test_client_company, test_campaign):
    """Contact with pending follow-up tasks."""
    from app.models.followup import FollowUpTask, FollowUpTaskStatus, FollowUpChannel, FollowUpSequence, FollowUpTemplate, FollowUpTemplateType, FollowUpStatus
    from app.models.contact import Contact as ContactModel
    from app.models.prospect_company import ProspectCompany
    import json

    # Create a contact first
    prospect = ProspectCompany(
        id=str(uuid.uuid4()),
        client_company_id=test_client_company.id,
        name="Test Prospect",
        website="https://testprospect.com",
        industry="Technology",
        verification_status="unverified",
        is_deleted=False,
    )
    async_db_session.add(prospect)
    await async_db_session.flush()

    contact = ContactModel(
        id=str(uuid.uuid4()),
        prospect_company_id=prospect.id,
        client_company_id=test_client_company.id,
        name="Test Contact",
        email="contact@test.com",
        phone="+15551234567",
        job_title="CTO",
        verification_status="verified",
        outreach_eligibility="OPTED_IN",
        is_suppressed=False,
        is_deleted=False,
    )
    async_db_session.add(contact)
    await async_db_session.flush()

    # Create sequence
    sequence = FollowUpSequence(
        id=str(uuid.uuid4()),
        tenant_id=test_client_company.id,
        campaign_id=test_campaign.id,
        name="Test Sequence",
        description="Test sequence",
        trigger_type="CALL_COMPLETED",
        trigger_conditions=json.dumps({}),
        max_steps=3,
        stop_on_reply=True,
        stop_on_meeting_booked=True,
        status=FollowUpStatus.ACTIVE,
        created_by=test_user.id,
    )
    async_db_session.add(sequence)
    await async_db_session.flush()

    # Create template
    template = FollowUpTemplate(
        id=str(uuid.uuid4()),
        tenant_id=test_client_company.id,
        name="Test Template",
        template_type=FollowUpTemplateType.NURTURE,
        channel=FollowUpChannel.EMAIL,
        subject_template="Follow-up {step}",
        body_template="Body for step {step}",
        variables='{"step": "string"}',
        delay_hours=24,
        priority=50,
        campaign_id=test_campaign.id,
        status="ACTIVE",
        version=1,
        created_by=test_user.id,
    )
    async_db_session.add(template)
    await async_db_session.flush()

    # Create tasks
    for i in range(3):
        task = FollowUpTask(
            id=str(uuid.uuid4()),
            tenant_id=test_client_company.id,
            sequence_id=sequence.id,
            template_id=template.id,
            contact_id=str(contact.id),
            channel=FollowUpChannel.EMAIL,
            subject=f"Follow-up {i+1}",
            body=f"Body {i+1}",
            scheduled_at=datetime.now(timezone.utc) + timedelta(hours=24 * i),
            status=FollowUpTaskStatus.PENDING,
            retry_count=0,
            max_retries=3,
            created_by=test_user.id,
        )
        async_db_session.add(task)

    # Create active consent record for contact so /consent/revoke finds a record to revoke
    from app.models.consent import ConsentRecord, ConsentStatus, CommunicationChannel, ConsentProvenance
    consent = ConsentRecord(
        id=str(uuid.uuid4()),
        tenant_id=test_client_company.id,
        contact_id=str(contact.id),
        channel=CommunicationChannel.EMAIL,
        contact_value="contact@test.com",
        contact_value_hash="hashed_value",
        provenance=ConsentProvenance.EXPLICIT_OPT_IN,
        status=ConsentStatus.GRANTED,
        expires_at=datetime.now(timezone.utc) + timedelta(days=365),
    )
    async_db_session.add(consent)

    await async_db_session.commit()

    class Contact:
        id = contact.id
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


@pytest.fixture(autouse=True, scope="function")
def reset_rate_limiter_state():
    """Reset rate limiter state between tests to prevent state contamination."""
    from app.core.rate_limit import limiter

    limiter.reset()
    try:
        yield
    finally:
        limiter.reset()