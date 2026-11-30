"""P-07: AI Sales Expert Coaching Engine API endpoints."""

import json
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, and_, or_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database_async import get_db_session
from app.api.deps import get_current_user, get_current_client_id
from app.models.coaching import CallAnalysis, CoachingRecommendation, CoachingSession
from app.models.call_history import CallRecord
from app.schemas.coaching import (
    CallAnalysisCreate,
    CallAnalysisRead,
    CallAnalysisListResponse,
    CoachingRecommendationRead,
    CoachingRecommendationUpdate,
    CoachingRecommendationListResponse,
    CoachingSessionCreate,
    CoachingSessionUpdate,
    CoachingSessionRead,
    CoachingSessionListResponse,
    AnalyzeCallResponse,
)

router = APIRouter(prefix="/coaching", tags=["AI Sales Coaching"])


# =============================================================================
# Helper: Build call analysis (simulated AI analysis)
# =============================================================================

async def _analyze_call_transcript(
    transcript: str,
    call_record: CallRecord
) -> Dict[str, Any]:
    """Simulate AI call analysis. In production, this would call an LLM."""
    
    # Simulated analysis based on transcript content
    transcript_lower = transcript.lower() if transcript else ""
    duration = call_record.duration_seconds or 0
    
    # Category scores (simulated)
    categories = {
        "discovery": 75,
        "objection_handling": 65,
        "closing": 60,
        "rapport": 80,
        "questioning": 70,
        "active_listening": 75,
        "value_articulation": 65,
    }
    
    # Adjust based on transcript keywords
    if "budget" in transcript_lower or "price" in transcript_lower:
        categories["objection_handling"] += 10
    if "timeline" in transcript_lower or "when" in transcript_lower:
        categories["closing"] += 10
    if "problem" in transcript_lower or "challenge" in transcript_lower:
        categories["discovery"] += 10
    if duration > 300:  # 5+ minutes
        categories["rapport"] += 5
    
    # Cap at 100
    for k in categories:
        categories[k] = min(categories[k], 100)
    
    overall_score = sum(categories.values()) / len(categories)
    
    # Strengths and improvements
    strengths = []
    improvements = []
    
    for cat, score in categories.items():
        if score >= 80:
            strengths.append(f"Strong {cat.replace('_', ' ')}")
        elif score < 65:
            improvements.append(f"Improve {cat.replace('_', ' ')}")
    
    # Key moments (simulated)
    key_moments = []
    if "price" in transcript_lower:
        key_moments.append({
            "timestamp": 120,
            "type": "objection",
            "summary": "Price objection raised and addressed",
            "rating": "good"
        })
    if "timeline" in transcript_lower:
        key_moments.append({
            "timestamp": 240,
            "type": "closing_signal",
            "summary": "Buyer mentioned timeline - closing opportunity",
            "rating": "missed" if categories["closing"] < 70 else "good"
        })
    
    # Transcript analysis
    transcript_analysis = {
        "sentiment": "positive" if overall_score > 70 else "neutral",
        "talk_ratio": {"rep": 60, "prospect": 40},
        "keyword_matches": {
            "budget": "budget" in transcript_lower,
            "authority": "decision" in transcript_lower or "authority" in transcript_lower,
            "need": "need" in transcript_lower or "problem" in transcript_lower,
            "timeline": "timeline" in transcript_lower or "when" in transcript_lower,
        },
        "questions_asked": transcript.count("?") if transcript else 0,
        "filler_words": transcript_lower.count("um") + transcript_lower.count("uh") if transcript else 0,
    }
    
    return {
        "overall_score": round(overall_score, 1),
        "categories": categories,
        "strengths": strengths,
        "improvements": improvements,
        "key_moments": key_moments,
        "transcript_analysis": transcript_analysis,
    }


# =============================================================================
# Endpoints: Call Analysis
# =============================================================================

@router.post(
    "/analyze",
    summary="Analyze a call and generate coaching insights",
    response_model=AnalyzeCallResponse,
)
async def analyze_call(
    *,
    db: AsyncSession = Depends(get_db_session),
    obj_in: CallAnalysisCreate,
    current_user: dict = Depends(get_current_user),
) -> Dict[str, Any]:
    """Trigger AI analysis of a completed call.
    
    Simulation-only: No real LLM calls. Returns queued analysis job.
    """
    tenant_id = current_user["tenant_id"]
    
    # Verify call record exists and belongs to tenant
    result = await db.execute(
        select(CallRecord).where(
            CallRecord.id == obj_in.call_record_id,
            CallRecord.tenant_id == tenant_id,
        )
    )
    call_record = result.scalar_one_or_none()
    
    if not call_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call record not found"
        )
    
    if call_record.outcome != "COMPLETED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only completed calls can be analyzed"
        )
    
    # Check for existing analysis
    existing_result = await db.execute(
        select(CallAnalysis).where(
            CallAnalysis.call_record_id == obj_in.call_record_id,
            CallAnalysis.tenant_id == tenant_id,
        )
    )
    existing = existing_result.scalar_one_or_none()
    
    if existing and not obj_in.force_reanalyze:
        return AnalyzeCallResponse(
            analysis_id=existing.id,
            status="COMPLETED",
            message="Analysis already exists. Use force_reanalyze=true to regenerate."
        )
    
    # Create analysis record (simulated async - in production would queue job)
    analysis_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    
    # Perform simulated analysis
    if existing:
        # Update existing
        analysis_data = await _analyze_call_transcript(call_record.transcript or "", call_record)
        existing.overall_score = analysis_data["overall_score"]
        existing.categories = analysis_data["categories"]
        existing.strengths = analysis_data["strengths"]
        existing.improvements = analysis_data["improvements"]
        existing.key_moments = analysis_data["key_moments"]
        existing.transcript_analysis = analysis_data["transcript_analysis"]
        existing.generated_at = now
        db.add(existing)
        
        # Delete old recommendations
        await db.execute(
            CoachingRecommendation.__table__.delete().where(
                CoachingRecommendation.call_analysis_id == existing.id
            )
        )
        analysis_id = existing.id
    else:
        # Create new
        analysis_data = await _analyze_call_transcript(call_record.transcript or "", call_record)
        analysis = CallAnalysis(
            id=analysis_id,
            call_record_id=call_record.id,
            tenant_id=tenant_id,
            overall_score=analysis_data["overall_score"],
            categories=analysis_data["categories"],
            strengths=analysis_data["strengths"],
            improvements=analysis_data["improvements"],
            key_moments=analysis_data["key_moments"],
            transcript_analysis=analysis_data["transcript_analysis"],
        )
        db.add(analysis)
    
    await db.flush()
    
    # Generate coaching recommendations based on analysis
    recommendations = _generate_recommendations(analysis_id, tenant_id, analysis_data)
    for rec in recommendations:
        db.add(rec)
    
    await db.commit()
    
    return AnalyzeCallResponse(
        analysis_id=analysis_id,
        status="COMPLETED",
        message="Call analysis completed with coaching recommendations"
    )


def _generate_recommendations(
    analysis_id: str,
    tenant_id: str,
    analysis_data: Dict[str, Any]
) -> List[CoachingRecommendation]:
    """Generate coaching recommendations from analysis data."""
    recommendations = []
    categories = analysis_data.get("categories", {})
    improvements = analysis_data.get("improvements", [])
    
    # Map improvements to specific recommendations
    rec_templates = {
        "objection_handling": {
            "category": "OBJECTION_HANDLING",
            "priority": "HIGH",
            "title": "Improve objection handling technique",
            "description": "Practice the feel-felt-found method for price objections. Acknowledge the concern, share a similar experience, then show how others found value.",
            "example_good": "\"I understand budget is a concern. Many of our clients felt the same way initially, but found the ROI justified the investment within 3 months.\"",
            "example_bad": "\"That's our standard price. We don't offer discounts.\"",
        },
        "discovery": {
            "category": "DISCOVERY",
            "priority": "HIGH",
            "title": "Deepen discovery questioning",
            "description": "Ask more open-ended questions to uncover root causes. Use the SPIN framework: Situation, Problem, Implication, Need-payoff.",
            "example_good": "\"What impact does this challenge have on your team's productivity?\"",
            "example_bad": "\"Do you have this problem?\"",
        },
        "closing": {
            "category": "CLOSING",
            "priority": "HIGH",
            "title": "Strengthen closing technique",
            "description": "When buying signals appear, use assumptive or summary closes. Don't wait for the prospect to ask for next steps.",
            "example_good": "\"Based on what you've shared, the Enterprise tier seems like the best fit. Shall I send over the agreement?\"",
            "example_bad": "\"Let me know if you have any questions.\"",
        },
        "questioning": {
            "category": "QUESTIONING",
            "priority": "MEDIUM",
            "title": "Improve question quality and variety",
            "description": "Mix open and closed questions. Avoid stacking multiple questions. Listen fully before asking the next.",
            "example_good": "\"Walk me through your current process for handling this...\"",
            "example_bad": "\"Do you use a CRM? Do you like it? Is it expensive?\"",
        },
        "active_listening": {
            "category": "ACTIVE_LISTENING",
            "priority": "MEDIUM",
            "title": "Demonstrate active listening",
            "description": "Paraphrase key points back to the prospect. Use verbal acknowledgments. Avoid interrupting.",
            "example_good": "\"So if I'm hearing correctly, the main issue is...\"",
            "example_bad": "\"Right, right. Anyway, about our features...\"",
        },
        "value_articulation": {
            "category": "VALUE_ARTICULATION",
            "priority": "MEDIUM",
            "title": "Sharpen value proposition delivery",
            "description": "Tie features to specific business outcomes. Use customer language. Quantify impact where possible.",
            "example_good": "\"Customers typically see 30% reduction in manual work, saving ~20 hours/week.\"",
            "example_bad": "\"Our platform has AI-powered automation features.\"",
        },
        "rapport": {
            "category": "RAPPORT",
            "priority": "LOW",
            "title": "Build stronger rapport",
            "description": "Open with genuine curiosity about the person, not just the business. Mirror communication style.",
            "example_good": "\"Before we dive in, how's your week going? Busy season?\"",
            "example_bad": "\"Let's get straight to the demo.\"",
        },
    }
    
    for improvement in improvements:
        # Extract category from improvement text
        for key, template in rec_templates.items():
            if key in improvement.lower():
                recommendations.append(CoachingRecommendation(
                    call_analysis_id=analysis_id,
                    tenant_id=tenant_id,
                    category=template["category"],
                    priority=template["priority"],
                    title=template["title"],
                    description=template["description"],
                    example_good=template["example_good"],
                    example_bad=template["example_bad"],
                    status="PENDING",
                ))
                break
    
    # If no specific improvements matched, add general recommendations for low-scoring categories
    for cat, score in categories.items():
        if score < 65:
            key = cat.replace(" ", "_")
            if key in rec_templates:
                template = rec_templates[key]
                # Check if already added
                if not any(r.category == template["category"] for r in recommendations):
                    recommendations.append(CoachingRecommendation(
                        call_analysis_id=analysis_id,
                        tenant_id=tenant_id,
                        category=template["category"],
                        priority=template["priority"],
                        title=template["title"],
                        description=template["description"],
                        example_good=template["example_good"],
                        example_bad=template["example_bad"],
                        status="PENDING",
                    ))
    
    return recommendations


@router.get(
    "/analyses",
    summary="List call analyses for current tenant",
    response_model=CallAnalysisListResponse,
)
async def list_analyses(
    *,
    db: AsyncSession = Depends(get_db_session),
    current_client_id: str = Depends(get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    """List all call analyses for the current tenant."""
    result = await db.execute(
        select(CallAnalysis)
        .where(CallAnalysis.tenant_id == current_client_id)
        .order_by(desc(CallAnalysis.generated_at))
        .limit(limit)
        .offset(offset)
    )
    analyses = result.scalars().all()
    
    total_result = await db.execute(
        select(func.count()).where(CallAnalysis.tenant_id == current_client_id)
    )
    total = total_result.scalar_one() or 0
    
    return {
        "items": [CallAnalysisRead.model_validate(a) for a in analyses],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get(
    "/analyses/{analysis_id}",
    summary="Get call analysis by ID",
    response_model=CallAnalysisRead,
)
async def get_analysis(
    *,
    db: AsyncSession = Depends(get_db_session),
    analysis_id: str,
    current_client_id: str = Depends(get_current_client_id),
) -> CallAnalysisRead:
    """Retrieve a specific call analysis."""
    result = await db.execute(
        select(CallAnalysis).where(
            CallAnalysis.id == analysis_id,
            CallAnalysis.tenant_id == current_client_id,
        )
    )
    analysis = result.scalar_one_or_none()
    
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call analysis not found"
        )
    
    return CallAnalysisRead.model_validate(analysis)


# =============================================================================
# Endpoints: Coaching Recommendations
# =============================================================================

@router.get(
    "/recommendations",
    summary="List coaching recommendations",
    response_model=CoachingRecommendationListResponse,
)
async def list_recommendations(
    *,
    db: AsyncSession = Depends(get_db_session),
    current_client_id: str = Depends(get_current_client_id),
    analysis_id: Optional[str] = Query(None, description="Filter by call analysis ID"),
    category: Optional[str] = Query(None, description="Filter by category"),
    status: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    """List coaching recommendations for the current tenant."""
    query = select(CoachingRecommendation).where(
        CoachingRecommendation.tenant_id == current_client_id
    )
    
    if analysis_id:
        query = query.where(CoachingRecommendation.call_analysis_id == analysis_id)
    if category:
        query = query.where(CoachingRecommendation.category == category)
    if status:
        query = query.where(CoachingRecommendation.status == status)
    
    query = query.order_by(desc(CoachingRecommendation.created_at)).limit(limit).offset(offset)
    
    result = await db.execute(query)
    recommendations = result.scalars().all()
    
    # Count total
    count_query = select(func.count()).where(CoachingRecommendation.tenant_id == current_client_id)
    if analysis_id:
        count_query = count_query.where(CoachingRecommendation.call_analysis_id == analysis_id)
    if category:
        count_query = count_query.where(CoachingRecommendation.category == category)
    if status:
        count_query = count_query.where(CoachingRecommendation.status == status)
    
    total_result = await db.execute(count_query)
    total = total_result.scalar_one() or 0
    
    return {
        "items": [CoachingRecommendationRead.model_validate(r) for r in recommendations],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.patch(
    "/recommendations/{rec_id}",
    summary="Update coaching recommendation status",
    response_model=CoachingRecommendationRead,
)
async def update_recommendation(
    *,
    db: AsyncSession = Depends(get_db_session),
    rec_id: str,
    obj_in: CoachingRecommendationUpdate,
    current_client_id: str = Depends(get_current_client_id),
    current_user: dict = Depends(get_current_user),
) -> CoachingRecommendationRead:
    """Acknowledge, complete, or dismiss a coaching recommendation."""
    result = await db.execute(
        select(CoachingRecommendation).where(
            CoachingRecommendation.id == rec_id,
            CoachingRecommendation.tenant_id == current_client_id,
        )
    )
    rec = result.scalar_one_or_none()
    
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coaching recommendation not found"
        )
    
    rec.status = obj_in.status
    await db.commit()
    await db.refresh(rec)
    
    return CoachingRecommendationRead.model_validate(rec)


# =============================================================================
# Endpoints: Coaching Sessions
# =============================================================================

@router.post(
    "/sessions",
    summary="Create a coaching session",
    response_model=CoachingSessionRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_coaching_session(
    *,
    db: AsyncSession = Depends(get_db_session),
    obj_in: CoachingSessionCreate,
    current_client_id: str = Depends(get_current_client_id),
    current_user: dict = Depends(get_current_user),
) -> CoachingSessionRead:
    """Create a new coaching session for the current reviewer."""
    reviewer_id = current_user["sub"]
    
    session = CoachingSession(
        tenant_id=current_client_id,
        reviewer_id=reviewer_id,
        recommendations=obj_in.recommendation_ids,
        notes=obj_in.notes,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    
    return CoachingSessionRead.model_validate(session)


@router.get(
    "/sessions",
    summary="List coaching sessions",
    response_model=CoachingSessionListResponse,
)
async def list_coaching_sessions(
    *,
    db: AsyncSession = Depends(get_db_session),
    current_client_id: str = Depends(get_current_client_id),
    reviewer_id: Optional[str] = Query(None, description="Filter by reviewer"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    """List coaching sessions for the current tenant."""
    query = select(CoachingSession).where(CoachingSession.tenant_id == current_client_id)
    
    if reviewer_id:
        query = query.where(CoachingSession.reviewer_id == reviewer_id)
    
    query = query.order_by(desc(CoachingSession.created_at)).limit(limit).offset(offset)
    
    result = await db.execute(query)
    sessions = result.scalars().all()
    
    count_query = select(func.count()).where(CoachingSession.tenant_id == current_client_id)
    if reviewer_id:
        count_query = count_query.where(CoachingSession.reviewer_id == reviewer_id)
    
    total_result = await db.execute(count_query)
    total = total_result.scalar_one() or 0
    
    return {
        "items": [CoachingSessionRead.model_validate(s) for s in sessions],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get(
    "/sessions/{session_id}",
    summary="Get coaching session by ID",
    response_model=CoachingSessionRead,
)
async def get_coaching_session(
    *,
    db: AsyncSession = Depends(get_db_session),
    session_id: str,
    current_client_id: str = Depends(get_current_client_id),
) -> CoachingSessionRead:
    """Retrieve a specific coaching session."""
    result = await db.execute(
        select(CoachingSession).where(
            CoachingSession.id == session_id,
            CoachingSession.tenant_id == current_client_id,
        )
    )
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coaching session not found"
        )
    
    return CoachingSessionRead.model_validate(session)


@router.patch(
    "/sessions/{session_id}",
    summary="Update coaching session",
    response_model=CoachingSessionRead,
)
async def update_coaching_session(
    *,
    db: AsyncSession = Depends(get_db_session),
    session_id: str,
    obj_in: CoachingSessionUpdate,
    current_client_id: str = Depends(get_current_client_id),
    current_user: dict = Depends(get_current_user),
) -> CoachingSessionRead:
    """Update a coaching session (add recommendations, notes, mark complete)."""
    result = await db.execute(
        select(CoachingSession).where(
            CoachingSession.id == session_id,
            CoachingSession.tenant_id == current_client_id,
        )
    )
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coaching session not found"
        )
    
    if obj_in.recommendation_ids is not None:
        session.recommendations = obj_in.recommendation_ids
    if obj_in.notes is not None:
        session.notes = obj_in.notes
    if obj_in.completed_at is not None:
        session.completed_at = obj_in.completed_at
    
    session.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(session)
    
    return CoachingSessionRead.model_validate(session)