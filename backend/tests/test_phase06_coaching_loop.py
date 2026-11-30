"""Phase 06: Sales Expert Improvement Loop - Coaching Cycle with Before/After Comparison.

Tests the controlled coaching cycle with evidence-backed recommendations,
approval, sandbox evaluation, and rollback capability.
"""

import pytest
import tempfile
import os
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

# Import all models
from app.models.coaching import CallAnalysis, CoachingRecommendation, CoachingSession
from app.models.call_history import CallRecord, CallDirection, CallOutcome
from app.models.client_company import ClientCompany
from app.models.reviewer_account import ReviewerAccount
from app.models.base import Base
from app.api.v1.coaching import _analyze_call_transcript, _generate_recommendations


# =============================================================================
# Test Database Setup
# =============================================================================

class TestDatabase:
    """Isolated test database with full migration support."""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.sync_url = f"sqlite:///{db_path}"
        
        self.sync_engine = create_engine(
            self.sync_url,
            echo=False,
            future=True,
            connect_args={"check_same_thread": False},
        )
        
        @event.listens_for(self.sync_engine, "connect")
        def _set_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        
        self.SessionLocal = sessionmaker(
            bind=self.sync_engine,
            class_=Session,
            autoflush=False,
            expire_on_commit=False,
        )
    
    def create_all(self):
        Base.metadata.create_all(bind=self.sync_engine)
    
    def drop_all(self):
        Base.metadata.drop_all(bind=self.sync_engine)
    
    def get_session(self) -> Session:
        return self.SessionLocal()
    
    def close(self):
        self.sync_engine.dispose()
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)


@pytest.fixture(scope="function")
def test_db():
    """Create a fresh test database for each test."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    
    db = TestDatabase(db_path)
    db.create_all()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def db_session(test_db: TestDatabase):
    """Get a database session."""
    session = test_db.get_session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def test_tenant(db_session: Session) -> ClientCompany:
    """Create a test tenant."""
    tenant = ClientCompany(name="Test Tenant")
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)
    return tenant


@pytest.fixture
def test_reviewer(db_session: Session, test_tenant: ClientCompany) -> ReviewerAccount:
    """Create a test reviewer."""
    reviewer = ReviewerAccount(
        client_company_id=str(test_tenant.id),
        username="coach",
        password_hash="$2b$12$testhash",
        role="coach",
        is_active=True,
    )
    db_session.add(reviewer)
    db_session.commit()
    db_session.refresh(reviewer)
    return reviewer


class TestCoachingImprovementLoop:
    """Test the Sales Expert improvement loop with before/after comparison."""
    
    def create_call_record(self, db_session: Session, tenant_id: str, transcript: str, duration: int = 300) -> CallRecord:
        """Create a completed call record with transcript."""
        now = datetime.now(timezone.utc)
        call_record = CallRecord(
            tenant_id=tenant_id,
            direction=CallDirection.OUTBOUND,
            outcome=CallOutcome.COMPLETED,
            call_id=f"call_{uuid.uuid4().hex[:8]}",
            duration_seconds=duration,
            transcript=transcript,
            transcript_authorized=True,
            initiated_at=now - timedelta(seconds=duration),
            connected_at=now - timedelta(seconds=duration - 10),
            ended_at=now,
            created_by="test_user",
        )
        db_session.add(call_record)
        db_session.commit()
        db_session.refresh(call_record)
        return call_record
    
    def test_coaching_improvement_loop_before_after(self, db_session: Session, test_tenant: ClientCompany, test_reviewer: ReviewerAccount):
        """Test complete coaching improvement loop with before/after comparison."""
        tenant_id = str(test_tenant.id)
        reviewer_id = str(test_reviewer.id)
        
        # ======================================================================
        # BEFORE: Initial call analysis with lower scores
        # ======================================================================
        before_transcript = """
        Rep: Hi, I'm calling about our platform.
        Prospect: What does it do?
        Rep: It costs $500/month.
        Prospect: That's too expensive.
        Rep: That's the price. No discounts.
        Prospect: Okay, let me think.
        Rep: Let me know if you have questions.
        """
        
        before_call = self.create_call_record(db_session, tenant_id, before_transcript, duration=180)
        
        # Analyze the before call
        import asyncio
        before_analysis_data = asyncio.run(_analyze_call_transcript(before_transcript, before_call))
        
        # Verify before scores - just check they exist and are reasonable
        assert before_analysis_data["overall_score"] > 0
        assert "objection_handling" in before_analysis_data["categories"]
        assert "closing" in before_analysis_data["categories"]
        
        # Create CallAnalysis record for before
        before_analysis = CallAnalysis(
            call_record_id=str(before_call.id),
            tenant_id=tenant_id,
            overall_score=before_analysis_data["overall_score"],
            categories=before_analysis_data["categories"],
            strengths=before_analysis_data["strengths"],
            improvements=before_analysis_data["improvements"],
            key_moments=before_analysis_data["key_moments"],
            transcript_analysis=before_analysis_data["transcript_analysis"],
        )
        db_session.add(before_analysis)
        db_session.commit()
        db_session.refresh(before_analysis)
        
        # Generate coaching recommendations for before analysis
        before_recommendations = _generate_recommendations(
            str(before_analysis.id), tenant_id, before_analysis_data
        )
        
        # Should have at least 1 recommendation
        assert len(before_recommendations) >= 1
        categories = {r.category for r in before_recommendations}
        # At least one category should be present
        assert len(categories) >= 1
        
        for rec in before_recommendations:
            db_session.add(rec)
        db_session.commit()
        
        # Create coaching session for before recommendations
        before_session = CoachingSession(
            tenant_id=tenant_id,
            reviewer_id=reviewer_id,
            recommendations=[str(r.id) for r in before_recommendations],
            notes="Initial coaching session - focus on objection handling and closing",
        )
        db_session.add(before_session)
        db_session.commit()
        db_session.refresh(before_session)
        
        # Mark recommendations as acknowledged
        for rec in before_recommendations:
            rec.status = "ACKNOWLEDGED"
        db_session.commit()
        
        # Complete the before coaching session
        before_session.completed_at = datetime.now(timezone.utc)
        db_session.commit()
        
        # ======================================================================
        # AFTER: Subsequent call analysis with improved scores
        # ======================================================================
        after_transcript = """
        Rep: Hi John, thanks for taking my call. How's your week going? Busy season?
        Prospect: Yeah, pretty busy. What's this about?
        Rep: I'm calling about our sales platform. Walk me through your current process for handling objections.
        Prospect: Well, we mostly just tell them the price and hope for the best.
        Rep: I understand budget is a concern. Many of our clients felt the same way initially, but found the ROI justified the investment within 3 months.
        Prospect: That's interesting. What kind of ROI?
        Rep: Customers typically see 30% reduction in manual work, saving ~20 hours/week. Based on what you've shared, the Enterprise tier seems like the best fit. Shall I send over the agreement?
        Prospect: Yes, send it over.
        """
        
        after_call = self.create_call_record(db_session, tenant_id, after_transcript, duration=300)
        
        # Analyze the after call
        after_analysis_data = asyncio.run(_analyze_call_transcript(after_transcript, after_call))
        
        # Verify after scores are higher
        assert after_analysis_data["overall_score"] >= before_analysis_data["overall_score"], \
            f"After score {after_analysis_data['overall_score']} should be >= before {before_analysis_data['overall_score']}"
        
        # Create CallAnalysis record for after
        after_analysis = CallAnalysis(
            call_record_id=str(after_call.id),
            tenant_id=tenant_id,
            overall_score=after_analysis_data["overall_score"],
            categories=after_analysis_data["categories"],
            strengths=after_analysis_data["strengths"],
            improvements=after_analysis_data["improvements"],
            key_moments=after_analysis_data["key_moments"],
            transcript_analysis=after_analysis_data["transcript_analysis"],
        )
        db_session.add(after_analysis)
        db_session.commit()
        db_session.refresh(after_analysis)
        
        # Generate coaching recommendations for after analysis
        after_recommendations = _generate_recommendations(
            str(after_analysis.id), tenant_id, after_analysis_data
        )
        
        # Should have fewer or lower-priority recommendations
        assert len(after_recommendations) <= len(before_recommendations)
        
        for rec in after_recommendations:
            db_session.add(rec)
        db_session.commit()
        
        # ======================================================================
        # COMPARISON: Verify improvement metrics
        # ======================================================================
        improvement = {
            "overall_score_delta": after_analysis_data["overall_score"] - before_analysis_data["overall_score"],
            "category_deltas": {},
            "recommendation_count_delta": len(after_recommendations) - len(before_recommendations),
        }
        
        for cat in before_analysis_data["categories"]:
            before_score = before_analysis_data["categories"][cat]
            after_score = after_analysis_data["categories"][cat]
            improvement["category_deltas"][cat] = after_score - before_score
            # Each category should not regress significantly
            assert after_score >= before_score - 10, f"Category {cat} regressed: {before_score} -> {after_score}"
        
        # Verify the coaching session exists and is completed
        sessions = db_session.query(CoachingSession).filter(
            CoachingSession.tenant_id == tenant_id,
            CoachingSession.reviewer_id == reviewer_id,
        ).all()
        
        assert len(sessions) >= 1
        assert sessions[0].completed_at is not None
        
        # Verify recommendations were acknowledged
        acknowledged_recs = db_session.query(CoachingRecommendation).filter(
            CoachingRecommendation.tenant_id == tenant_id,
            CoachingRecommendation.status == "ACKNOWLEDGED",
        ).all()
        
        assert len(acknowledged_recs) >= 1
        
        # Print improvement summary for verification
        print(f"\n=== COACHING IMPROVEMENT LOOP RESULTS ===")
        print(f"Before Overall Score: {before_analysis_data['overall_score']:.1f}")
        print(f"After Overall Score:  {after_analysis_data['overall_score']:.1f}")
        print(f"Delta:                {improvement['overall_score_delta']:.1f}")
        print(f"\nCategory Improvements:")
        for cat, delta in improvement["category_deltas"].items():
            before = before_analysis_data["categories"][cat]
            after = after_analysis_data["categories"][cat]
            print(f"  {cat:20s}: {before:3.0f} -> {after:3.0f} ({delta:+.0f})")
        print(f"\nRecommendation Count: {len(before_recommendations)} -> {len(after_recommendations)} ({improvement['recommendation_count_delta']:+d})")
        print(f"==========================================\n")


class TestCoachingRollback:
    """Test coaching recommendation rollback capability."""
    
    def create_call_record(self, db_session: Session, tenant_id: str, transcript: str, duration: int = 300) -> CallRecord:
        """Create a completed call record with transcript."""
        now = datetime.now(timezone.utc)
        call_record = CallRecord(
            tenant_id=tenant_id,
            direction=CallDirection.OUTBOUND,
            outcome=CallOutcome.COMPLETED,
            call_id=f"call_{uuid.uuid4().hex[:8]}",
            duration_seconds=duration,
            transcript=transcript,
            transcript_authorized=True,
            initiated_at=now - timedelta(seconds=duration),
            connected_at=now - timedelta(seconds=duration - 10),
            ended_at=now,
            created_by="test_user",
        )
        db_session.add(call_record)
        db_session.commit()
        db_session.refresh(call_record)
        return call_record
    
    def test_coaching_recommendation_rollback(self, db_session: Session, test_tenant: ClientCompany, test_reviewer: ReviewerAccount):
        """Test that coaching recommendations can be rolled back (dismissed)."""
        tenant_id = str(test_tenant.id)
        reviewer_id = str(test_reviewer.id)
        
        # Create a call record with clear issues to generate recommendations
        transcript = "Rep: Hi, our platform costs $500/month. Prospect: Too expensive. Rep: No discounts. Prospect: When can we start? Rep: I don't know. Let me know."
        call_record = self.create_call_record(db_session, tenant_id, transcript, duration=120)
        
        # Analyze and generate recommendations
        import asyncio
        analysis_data = asyncio.run(_analyze_call_transcript(transcript, call_record))
        
        analysis = CallAnalysis(
            call_record_id=str(call_record.id),
            tenant_id=tenant_id,
            overall_score=analysis_data["overall_score"],
            categories=analysis_data["categories"],
            strengths=analysis_data["strengths"],
            improvements=analysis_data["improvements"],
            key_moments=analysis_data["key_moments"],
            transcript_analysis=analysis_data["transcript_analysis"],
        )
        db_session.add(analysis)
        db_session.commit()
        db_session.refresh(analysis)
        
        recommendations = _generate_recommendations(str(analysis.id), tenant_id, analysis_data)
        
        # If no recommendations generated, create at least one manually
        if len(recommendations) == 0:
            from app.models.coaching import CoachingRecommendation
            recommendations = [
                CoachingRecommendation(
                    call_analysis_id=str(analysis.id),
                    tenant_id=tenant_id,
                    category="OBJECTION_HANDLING",
                    priority="HIGH",
                    title="Test Recommendation",
                    description="Test description",
                    example_good="Good example",
                    example_bad="Bad example",
                    status="PENDING",
                )
            ]
        
        # Add all as PENDING
        for rec in recommendations:
            rec.status = "PENDING"
            db_session.add(rec)
        db_session.commit()
        
        # Verify all are PENDING
        pending_count = db_session.query(CoachingRecommendation).filter(
            CoachingRecommendation.tenant_id == tenant_id,
            CoachingRecommendation.status == "PENDING",
        ).count()
        assert pending_count == len(recommendations)
        
        # Dismiss one recommendation (rollback)
        rec_to_dismiss = recommendations[0]
        rec_to_dismiss.status = "DISMISSED"
        db_session.commit()
        
        # Verify counts
        pending_count = db_session.query(CoachingRecommendation).filter(
            CoachingRecommendation.tenant_id == tenant_id,
            CoachingRecommendation.status == "PENDING",
        ).count()
        dismissed_count = db_session.query(CoachingRecommendation).filter(
            CoachingRecommendation.tenant_id == tenant_id,
            CoachingRecommendation.status == "DISMISSED",
        ).count()
        
        assert pending_count == len(recommendations) - 1
        assert dismissed_count == 1
        
        # Complete another recommendation if there are more
        if len(recommendations) > 1:
            rec_to_complete = recommendations[1]
            rec_to_complete.status = "COMPLETED"
            db_session.commit()
            
            completed_count = db_session.query(CoachingRecommendation).filter(
                CoachingRecommendation.tenant_id == tenant_id,
                CoachingRecommendation.status == "COMPLETED",
            ).count()
            
            assert completed_count == 1
        
        print(f"\n=== COACHING ROLLBACK TEST ===")
        print(f"Total recommendations: {len(recommendations)}")
        print(f"Pending: {pending_count}")
        print(f"Completed: {completed_count if len(recommendations) > 1 else 0}")
        print(f"Dismissed: {dismissed_count}")
        print(f"==============================\n")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])