"""P-07: AI Sales Expert Coaching Engine acceptance tests."""

import pytest
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import select, func

from app.models.coaching import (
    CallAnalysis,
    CoachingRecommendation,
    CoachingSession,
)
from app.models.call_history import CallRecord, CallDirection, CallOutcome
from app.models.client_company import ClientCompany
from app.models.reviewer_account import ReviewerAccount
from app.schemas.coaching import (
    CallAnalysisRead,
    CallAnalysisListResponse,
    CoachingRecommendationRead,
    CoachingRecommendationListResponse,
    CoachingSessionCreate,
    CoachingSessionUpdate,
    CoachingSessionRead,
    CoachingSessionListResponse,
    AnalyzeCallResponse,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def tenant_id():
    return "tenant_p07_test"


@pytest.fixture
def user_id():
    return "user_p07_test"


@pytest.fixture
def mock_db_session():
    """Create a mock database session that simulates flush/commit behavior."""
    from unittest.mock import AsyncMock, MagicMock
    session = AsyncMock()
    
    added_objects = []
    
    def mock_add(obj):
        added_objects.append(obj)
    
    async def mock_flush():
        for obj in added_objects:
            if hasattr(obj, 'id') and obj.id is None:
                import uuid
                obj.id = str(uuid.uuid4())
            if hasattr(obj, 'created_at') and obj.created_at is None:
                from datetime import datetime, timezone
                obj.created_at = datetime.now(timezone.utc)
            if hasattr(obj, 'payment_metadata') and obj.payment_metadata is None:
                obj.payment_metadata = {}
            if hasattr(obj, 'details') and obj.details is None:
                obj.details = {}
    
    async def mock_commit():
        await mock_flush()
    
    async def mock_refresh(obj):
        if hasattr(obj, 'id') and obj.id is None:
            import uuid
            obj.id = str(uuid.uuid4())
        if hasattr(obj, 'created_at') and obj.created_at is None:
            from datetime import datetime, timezone
            obj.created_at = datetime.now(timezone.utc)
        if hasattr(obj, 'updated_at') and obj.updated_at is None:
            from datetime import datetime, timezone
            obj.updated_at = datetime.now(timezone.utc)
    
    session.add = MagicMock(side_effect=mock_add)
    session.flush = AsyncMock(side_effect=mock_flush)
    session.commit = AsyncMock(side_effect=mock_commit)
    session.refresh = AsyncMock(side_effect=mock_refresh)
    session.rollback = AsyncMock()
    
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    result.scalars.return_value.all.return_value = []
    session.execute.return_value = result
    
    return session


@pytest.fixture
def mock_tenant(tenant_id: str):
    """Create a test tenant."""
    return ClientCompany(
        id=tenant_id,
        name="P-07 Test Company",
        industry="Technology",
        website="https://test.com",
        product_service_description="Test product",
        status="active",
        is_active=True,
        is_deleted=False,
    )


@pytest.fixture
def mock_user(user_id: str, tenant_id: str):
    """Create a test user."""
    return ReviewerAccount(
        id=user_id,
        client_company_id=tenant_id,
        username="p07user",
        password_hash="hashed_password",
        role="ADMIN",
        is_active=True,
    )


@pytest.fixture
def mock_call_record(tenant_id: str):
    """Create a completed call record with transcript."""
    call = CallRecord(
        id="call_001",
        tenant_id=tenant_id,
        call_id="call_sim_001",
        direction=CallDirection.OUTBOUND,
        contact_id="contact_001",
        campaign_id="campaign_001",
        initiated_at=datetime.now(timezone.utc) - timedelta(minutes=10),
        connected_at=datetime.now(timezone.utc) - timedelta(minutes=9),
        ended_at=datetime.now(timezone.utc) - timedelta(minutes=4),
        duration_seconds=300,
        outcome=CallOutcome.COMPLETED,
        transcript="Hello, this is a sales call. We have a solution for your budget concerns. What is your timeline for implementation?",
        transcript_authorized=True,
        dnc_checked=True,
        consent_verified=True,
        business_hours_verified=True,
        created_by="system",
    )
    return call


# =============================================================================
# Helper: Create current_user for auth
# =============================================================================

def create_current_user(tenant_id: str, user_id: str) -> dict:
    return {"tenant_id": tenant_id, "sub": user_id, "role": "ADMIN"}


# =============================================================================
# Helper: Mock execute result
# =============================================================================

class MockExecuteResult:
    def __init__(self, scalar_value=None, scalars_list=None):
        self._scalar_value = scalar_value
        self._scalars_list = scalars_list or []
    
    def scalar_one_or_none(self):
        return self._scalar_value
    
    def scalar_one(self):
        return self._scalar_value
    
    def one(self):
        return self._scalar_value
    
    def scalars(self):
        class MockScalars:
            def __init__(self, items):
                self._items = items
            def all(self):
                return self._items
            def first(self):
                return self._items[0] if self._items else None
        return MockScalars(self._scalars_list)


# =============================================================================
# Tests: Call Analysis
# =============================================================================

@pytest.mark.asyncio
async def test_analyze_call_creates_analysis(
    mock_db_session, mock_tenant, mock_user, mock_call_record
):
    """Test /coaching/analyze creates a new call analysis."""
    from app.api.v1.coaching import analyze_call
    from app.schemas.coaching import CallAnalysisCreate
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    # Mock call record lookup
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=mock_call_record)
    
    # Mock no existing analysis
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalar_value=mock_call_record),  # call record lookup
        MockExecuteResult(scalar_value=None),  # existing analysis check
    ]
    
    request = CallAnalysisCreate(call_record_id=mock_call_record.id)
    
    result = await analyze_call(obj_in=request, db=mock_db_session, current_user=current_user)
    
    assert result.status == "COMPLETED"
    assert result.analysis_id is not None
    assert "completed" in result.message.lower()


@pytest.mark.asyncio
async def test_analyze_call_force_reanalyze(
    mock_db_session, mock_tenant, mock_user, mock_call_record
):
    """Test /coaching/analyze with force_reanalyze=true."""
    from app.api.v1.coaching import analyze_call
    from app.schemas.coaching import CallAnalysisCreate
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    # Existing analysis
    existing_analysis = CallAnalysis(
        id="analysis_001",
        call_record_id=mock_call_record.id,
        tenant_id=mock_tenant.id,
        overall_score=50.0,
        categories={},
        strengths=[],
        improvements=[],
        key_moments=[],
        transcript_analysis={},
    )
    
    # Need enough mock returns for: call_record lookup, existing analysis check, 
    # and the db.execute calls inside the function (recommendations deletion, etc.)
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalar_value=mock_call_record),  # call record lookup
        MockExecuteResult(scalar_value=existing_analysis),  # existing analysis
        MockExecuteResult(scalar_value=None),  # recommendations deletion
        MockExecuteResult(scalar_value=None),  # commit
    ]
    
    request = CallAnalysisCreate(call_record_id=mock_call_record.id, force_reanalyze=True)
    
    result = await analyze_call(obj_in=request, db=mock_db_session, current_user=current_user)
    
    assert result.status == "COMPLETED"
    assert result.analysis_id == "analysis_001"  # Updates existing


@pytest.mark.asyncio
async def test_analyze_call_invalid_call_record(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/analyze with invalid call record."""
    from app.api.v1.coaching import analyze_call
    from app.schemas.coaching import CallAnalysisCreate
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    # Call record not found
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=None)
    
    request = CallAnalysisCreate(call_record_id="invalid_id")
    
    with pytest.raises(HTTPException) as exc_info:
        await analyze_call(obj_in=request, db=mock_db_session, current_user=current_user)
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_analyze_call_not_completed(
    mock_db_session, mock_tenant, mock_user, mock_call_record
):
    """Test /coaching/analyze with non-completed call."""
    from app.api.v1.coaching import analyze_call
    from app.schemas.coaching import CallAnalysisCreate
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    # Call record with non-completed outcome
    mock_call_record.outcome = CallOutcome.UNANSWERED
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=mock_call_record)
    
    request = CallAnalysisCreate(call_record_id=mock_call_record.id)
    
    with pytest.raises(HTTPException) as exc_info:
        await analyze_call(obj_in=request, db=mock_db_session, current_user=current_user)
    
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_list_analyses(
    mock_db_session, mock_tenant, mock_user, mock_call_record
):
    """Test /coaching/analyses list endpoint."""
    from app.api.v1.coaching import list_analyses
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_analyses = [
        CallAnalysis(
            id=f"analysis_{i}",
            call_record_id=mock_call_record.id,
            tenant_id=mock_tenant.id,
            overall_score=75.0 + i,
            categories={"discovery": 80, "closing": 70},
            strengths=["Good rapport"],
            improvements=["Improve closing"],
            key_moments=[],
            transcript_analysis={},
            generated_at=datetime.now(timezone.utc) - timedelta(days=i),
        )
        for i in range(3)
    ]
    
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalars_list=mock_analyses, scalar_value=3),  # analyses
        MockExecuteResult(scalar_value=3),  # total count
    ]
    
    result = await list_analyses(current_client_id=mock_tenant.id, db=mock_db_session, limit=50, offset=0)
    
    assert result["total"] == 3
    assert len(result["items"]) == 3
    assert result["items"][0].overall_score == 75.0


@pytest.mark.asyncio
async def test_get_analysis(
    mock_db_session, mock_tenant, mock_user, mock_call_record
):
    """Test /coaching/analyses/{id} endpoint."""
    from app.api.v1.coaching import get_analysis
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    analysis = CallAnalysis(
        id="analysis_001",
        call_record_id=mock_call_record.id,
        tenant_id=mock_tenant.id,
        overall_score=80.0,
        categories={"discovery": 85, "closing": 75},
        strengths=["Excellent discovery"],
        improvements=["Closing needs work"],
        key_moments=[{"timestamp": 120, "type": "objection"}],
        transcript_analysis={"sentiment": "positive"},
        generated_at=datetime.now(timezone.utc),
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=analysis)
    
    result = await get_analysis(analysis_id="analysis_001", db=mock_db_session, current_client_id=mock_tenant.id)
    
    assert result.id == "analysis_001"
    assert result.overall_score == 80.0
    assert result.categories["discovery"] == 85


# =============================================================================
# Tests: Coaching Recommendations
# =============================================================================

@pytest.mark.asyncio
async def test_list_recommendations(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/recommendations list endpoint."""
    from app.api.v1.coaching import list_recommendations
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_recs = [
        CoachingRecommendation(
            id=f"rec_{i}",
            tenant_id=mock_tenant.id,
            call_analysis_id="analysis_001",
            category="OBJECTION_HANDLING",
            priority="HIGH",
            title=f"Recommendation {i}",
            description="Description",
            example_good="Good example",
            example_bad="Bad example",
            status="PENDING",
            created_at=datetime.now(timezone.utc) - timedelta(days=i),
        )
        for i in range(4)
    ]
    
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalars_list=mock_recs, scalar_value=4),  # recommendations
        MockExecuteResult(scalar_value=4),  # total count
    ]
    
    result = await list_recommendations(current_client_id=mock_tenant.id, analysis_id=None, category=None, status=None, limit=50, offset=0, db=mock_db_session)
    
    assert result["total"] == 4
    assert len(result["items"]) == 4
    assert result["items"][0].category == "OBJECTION_HANDLING"


@pytest.mark.asyncio
async def test_list_recommendations_filtered(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/recommendations with filters."""
    from app.api.v1.coaching import list_recommendations
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_recs = [
        CoachingRecommendation(
            id="rec_1",
            tenant_id=mock_tenant.id,
            call_analysis_id="analysis_001",
            category="CLOSING",
            priority="HIGH",
            title="Closing recommendation",
            description="Description",
            status="COMPLETED",
            created_at=datetime.now(timezone.utc),
        )
    ]
    
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalars_list=mock_recs, scalar_value=1),
        MockExecuteResult(scalar_value=1),
    ]
    
    result = await list_recommendations(current_client_id=mock_tenant.id, category="CLOSING", status="COMPLETED", analysis_id=None, limit=50, offset=0, db=mock_db_session)
    
    assert result["total"] == 1
    assert result["items"][0].category == "CLOSING"
    assert result["items"][0].status == "COMPLETED"


@pytest.mark.asyncio
async def test_update_recommendation_status(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/recommendations/{id} PATCH endpoint."""
    from app.api.v1.coaching import update_recommendation
    from app.schemas.coaching import CoachingRecommendationUpdate
    from fastapi import HTTPException
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    rec = CoachingRecommendation(
        id="rec_001",
        tenant_id=mock_tenant.id,
        call_analysis_id="analysis_001",
        category="OBJECTION_HANDLING",
        priority="HIGH",
        title="Test",
        description="Test",
        status="PENDING",
        created_at=datetime.now(timezone.utc),
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=rec)
    
    update = CoachingRecommendationUpdate(status="COMPLETED")
    
    result = await update_recommendation(rec_id="rec_001", obj_in=update, db=mock_db_session, current_user=current_user)
    
    assert result.status == "COMPLETED"
    mock_db_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_update_recommendation_invalid_status(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/recommendations/{id} with invalid status."""
    from app.api.v1.coaching import update_recommendation
    from app.schemas.coaching import CoachingRecommendationUpdate
    from fastapi import HTTPException
    from pydantic import ValidationError
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    rec = CoachingRecommendation(
        id="rec_001",
        tenant_id=mock_tenant.id,
        call_analysis_id="analysis_001",
        category="OBJECTION_HANDLING",
        priority="HIGH",
        title="Test",
        description="Test",
        status="PENDING",
        created_at=datetime.now(timezone.utc),
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=rec)
    
    # Invalid status should fail validation
    with pytest.raises(ValidationError):
        CoachingRecommendationUpdate(status="INVALID")


# =============================================================================
# Tests: Coaching Sessions
# =============================================================================

@pytest.mark.asyncio
async def test_create_coaching_session(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/sessions POST endpoint."""
    from app.api.v1.coaching import create_coaching_session
    from app.schemas.coaching import CoachingSessionCreate
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    session_in = CoachingSessionCreate(
        recommendation_ids=["rec_1", "rec_2"],
        notes="Initial coaching session",
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=None)
    
    result = await create_coaching_session(obj_in=session_in, db=mock_db_session, current_client_id=mock_tenant.id, current_user=current_user)
    
    assert result.recommendations == ["rec_1", "rec_2"]
    assert result.notes == "Initial coaching session"
    assert result.reviewer_id == mock_user.id
    assert result.tenant_id == mock_tenant.id
    assert result.updated_at is not None


@pytest.mark.asyncio
async def test_list_coaching_sessions(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/sessions list endpoint."""
    from app.api.v1.coaching import list_coaching_sessions
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    mock_sessions = [
        CoachingSession(
            id=f"session_{i}",
            tenant_id=mock_tenant.id,
            reviewer_id=mock_user.id,
            recommendations=["rec_1", "rec_2"],
            notes=f"Session {i}",
            completed_at=datetime.now(timezone.utc) if i % 2 == 0 else None,
            created_at=datetime.now(timezone.utc) - timedelta(days=i),
            updated_at=datetime.now(timezone.utc),
        )
        for i in range(2)
    ]
    
    mock_db_session.execute.side_effect = [
        MockExecuteResult(scalars_list=mock_sessions, scalar_value=2),
        MockExecuteResult(scalar_value=2),
    ]
    
    result = await list_coaching_sessions(current_client_id=mock_tenant.id, reviewer_id=None, limit=50, offset=0, db=mock_db_session)
    
    assert result["total"] == 2
    assert len(result["items"]) == 2
    assert result["items"][0].reviewer_id == mock_user.id


@pytest.mark.asyncio
async def test_get_coaching_session(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/sessions/{id} GET endpoint."""
    from app.api.v1.coaching import get_coaching_session
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    session = CoachingSession(
        id="session_001",
        tenant_id=mock_tenant.id,
        reviewer_id=mock_user.id,
        recommendations=["rec_1"],
        notes="Test session",
        completed_at=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=session)
    
    result = await get_coaching_session(session_id="session_001", db=mock_db_session, current_client_id=mock_tenant.id)
    
    assert result.id == "session_001"
    assert result.recommendations == ["rec_1"]


@pytest.mark.asyncio
async def test_update_coaching_session(
    mock_db_session, mock_tenant, mock_user
):
    """Test /coaching/sessions/{id} PATCH endpoint."""
    from app.api.v1.coaching import update_coaching_session
    from app.schemas.coaching import CoachingSessionUpdate
    
    current_user = create_current_user(mock_tenant.id, mock_user.id)
    
    session = CoachingSession(
        id="session_001",
        tenant_id=mock_tenant.id,
        reviewer_id=mock_user.id,
        recommendations=["rec_1"],
        notes="Original notes",
        completed_at=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    
    mock_db_session.execute.return_value = MockExecuteResult(scalar_value=session)
    
    update = CoachingSessionUpdate(
        recommendation_ids=["rec_1", "rec_2"],
        notes="Updated notes",
        completed_at=datetime.now(timezone.utc),
    )
    
    result = await update_coaching_session(session_id="session_001", obj_in=update, db=mock_db_session, current_user=current_user)
    
    assert result.recommendations == ["rec_1", "rec_2"]
    assert result.notes == "Updated notes"
    assert result.completed_at is not None


# =============================================================================
# Tests: Helper Functions
# =============================================================================

@pytest.mark.asyncio
async def test_analyze_call_transcript_generates_scores(
    mock_call_record
):
    """Test _analyze_call_transcript generates proper structure."""
    from app.api.v1.coaching import _analyze_call_transcript
    
    result = await _analyze_call_transcript(mock_call_record.transcript, mock_call_record)
    
    assert "overall_score" in result
    assert 0 <= result["overall_score"] <= 100
    assert "categories" in result
    assert "discovery" in result["categories"]
    assert "objection_handling" in result["categories"]
    assert "closing" in result["categories"]
    assert "strengths" in result
    assert "improvements" in result
    assert "key_moments" in result
    assert "transcript_analysis" in result
    assert "sentiment" in result["transcript_analysis"]


@pytest.mark.asyncio
async def test_generate_recommendations_creates_specific_recs():
    """Test _generate_recommendations creates actionable recommendations."""
    from app.api.v1.coaching import _generate_recommendations
    
    analysis_data = {
        "categories": {
            "discovery": 60,
            "objection_handling": 50,
            "closing": 70,
            "rapport": 80,
            "questioning": 55,
            "active_listening": 65,
            "value_articulation": 45,
        },
        "strengths": ["Good rapport"],
        "improvements": ["Improve objection_handling", "Improve value_articulation"],
    }
    
    recommendations = _generate_recommendations("analysis_001", "tenant_001", analysis_data)
    
    # Should create recommendations for low-scoring categories
    assert len(recommendations) > 0
    
    # Check recommendation structure
    for rec in recommendations:
        assert rec.call_analysis_id == "analysis_001"
        assert rec.tenant_id == "tenant_001"
        assert rec.category in ["OBJECTION_HANDLING", "DISCOVERY", "CLOSING", "QUESTIONING", "ACTIVE_LISTENING", "VALUE_ARTICULATION", "RAPPORT"]
        assert rec.priority in ["HIGH", "MEDIUM", "LOW"]
        assert rec.title
        assert rec.description
        assert rec.example_good
        assert rec.example_bad
        assert rec.status == "PENDING"


# =============================================================================
# Run all tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])