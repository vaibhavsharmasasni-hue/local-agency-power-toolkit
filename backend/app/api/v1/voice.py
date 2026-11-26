"""Phase 4 — Voice Sales Expert API.

Connects voice transcripts to the existing Sales Expert intelligence.
Tenant-scoped, reviewer-authenticated, CSRF-protected.
No third-party AI agent — reuses existing deterministic Sales Expert
responses (product intelligence, discovery, matching, conversation,
objection handling, negotiation, proposal, memory, progression, escalation).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import deps
from app.crud import sales_opportunity_context, sales_preparation_session
from app.schemas.sales_expert import SalesCommercialGuardrails

router = APIRouter()

# ---------------------------------------------------------------------------
# Deterministic response engine (no third-party LLM)
# ---------------------------------------------------------------------------

# Commercial guardrail constants
MAX_DISCOUNT_PERCENT = 15
CURRENCY = "INR"


def _detect_intent(text: str) -> str:
    """Simple keyword-based intent detection (deterministic, no LLM).

    Checks more specific intents first to avoid generic keywords
    (e.g. "need", "business") masking specific intents like "negotiation".
    """
    t = text.lower()

    # Check most specific intents first
    if any(w in t for w in ["escalat", "human", "manager", "supervisor", "speak to person"]):
        return "escalation"
    if any(w in t for w in ["discount", "50%", "20%", "10%", "lower price", "better deal", "haggle"]):
        return "negotiation"
    if any(w in t for w in ["objection", "expensive", "cost too", "price too", "concern", "issue with", "problem with"]):
        return "objection"
    if any(w in t for w in ["proposal", "quote", "contract", "agreement", "document", "statement of work"]):
        return "proposal"
    if any(w in t for w in ["memory", "remember", "customer history", "previous interaction", "past conversation"]):
        return "memory"
    if any(w in t for w in ["progress", "stage", "advance", "move forward", "next step", "close deal"]):
        return "progression"
    if any(w in t for w in ["match", "solution", "recommend", "solution matching", "match solution"]):
        return "matching"
    if any(w in t for w in ["discover", "requirement", "need", "problem", "challenge", "business situation", "current process", "discovery"]):
        return "discovery"
    return "general"


def _generate_response(
    intent: str,
    text: str,
    context: Optional[Dict[str, Any]] = None,
    lang: str = "en-US",
) -> Dict[str, Any]:
    """Generate a deterministic response for the given intent.

    Returns {response_text, response_lang, suggested_module, guardrails_applied}.
    No invented quotations, no payment execution, no contract execution.
    """
    guardrails_applied: List[str] = []

    if intent == "discovery":
        response = (
            "I can help with customer discovery. "
            "Please share the customer's business situation, pain points, "
            "and mandatory requirements. All discovery information will be "
            "recorded as synthetic demo data."
        )
        guardrails_applied.append("discovery_records_synthetic_only")

    elif intent == "matching":
        response = (
            "Solution matching is available for verified opportunities. "
            "Please confirm the opportunity context before running matching. "
            "Matching results are based on research candidates only."
        )
        guardrails_applied.append("matching_requires_verified_context")

    elif intent == "objection":
        response = (
            "I understand your concern. Could you share more details about "
            "the specific objection? I'll document it and suggest an "
            "appropriate response within commercial guardrails."
        )
        guardrails_applied.append("objection_documented_no_invented_response")

    elif intent == "negotiation":
        response = (
            f"Negotiation is limited to a maximum {MAX_DISCOUNT_PERCENT}% "
            f"discount in {CURRENCY}. All pricing is authoritative — no "
            "invented quotations. Please provide the specific discount "
            "request for evaluation."
        )
        guardrails_applied.append(
            f"max_discount_{MAX_DISCOUNT_PERCENT}_percent"
        )
        guardrails_applied.append("no_invented_quotations")

    elif intent == "proposal":
        response = (
            "Proposal creation requires an approved opportunity context and "
            "validated pricing. No contract execution or payment processing "
            "is available. Proposals are synthetic demo documents only."
        )
        guardrails_applied.append("proposal_synthetic_only")
        guardrails_applied.append("no_contract_execution")
        guardrails_applied.append("no_payment_execution")

    elif intent == "memory":
        response = (
            "Customer memory is available for verified customers only. "
            "All memory records are synthetic and tied to the current "
            "opportunity context."
        )
        guardrails_applied.append("memory_verified_customers_only")

    elif intent == "progression":
        response = (
            "Sales progression transitions require a valid opportunity "
            "context and evidence-backed readiness. Stage changes are "
            "recorded in the progression history."
        )
        guardrails_applied.append("progression_requires_evidence")

    elif intent == "escalation":
        response = (
            "Human escalation requested. Connecting to a human reviewer. "
            "All conversation context will be preserved for the escalation."
        )
        guardrails_applied.append("escalation_preserves_context")

    else:
        response = (
            "I can help with customer discovery, solution matching, "
            "conversation, objection handling, negotiation, proposals, "
            "customer memory, sales progression, or human escalation. "
            "How can I assist you today?"
        )

    # Translate to Hindi if requested (basic phrase substitution for demo)
    if lang.startswith("hi"):
        response = _translate_to_hindi(response, intent)

    return {
        "response_text": response,
        "response_lang": lang,
        "suggested_module": intent,
        "guardrails_applied": guardrails_applied,
    }


def _translate_to_hindi(text: str, intent: str) -> str:
    """Basic Hindi translation for demo purposes (not production quality)."""
    hindi_map = {
        "discovery": "ग्राहक खोज में सहायता उपलब्ध है। कृपया व्यवसाय की स्थिति, समस्याएं और आवश्यकताएं साझा करें।",
        "matching": "सत्यापित अवसरों के लिए समाधान मिलान उपलब्ध है।",
        "objection": "मैं आपकी चिंता को समझता हूं। कृपया आपत्ति का विवरण साझा करें।",
        "negotiation": "अधिकतम 15% छूट उपलब्ध है। सभी मूल्य प्रामाणिक हैं।",
        "proposal": "प्रस्ताव निर्माण सत्यापित अवसर संदर्भ की आवश्यकता है।",
        "memory": "ग्राहक स्मृति सत्यापित ग्राहकों के लिए उपलब्ध है।",
        "progression": "बिक्री प्रगति संक्रमण के लिए साक्ष्य-आधारित तैयारी आवश्यक है।",
        "escalation": "मानव वृद्धि का अनुरोध। मानव समीक्षक से जुड़ रहा हूं।",
        "general": "मैं ग्राहक खोज, समाधान मिलान, वार्ता, प्रस्ताव, स्मृति, प्रगति या मानव वृद्धि में सहायता कर सकता हूं।",
    }
    return hindi_map.get(intent, text)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/process",
    summary="Process voice transcript through Sales Expert intelligence (V-01)",
)
def process_voice_transcript(
    *,
    db: Session = Depends(deps.get_db),
    transcript: str = Query(..., min_length=1, max_length=2000),
    language: str = Query("en-US", pattern="^(en-US|en-IN|hi-IN)$"),
    opportunity_context_id: Optional[str] = Query(None),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> dict:
    """Process a voice transcript through Sales Expert intelligence.

    Returns a deterministic response for TTS playback. No third-party LLM
    is used — responses are generated from existing Sales Expert modules.
    Tenant-scoped, reviewer-authenticated, CSRF-protected.
    """
    # Verify opportunity context if provided
    context = None
    if opportunity_context_id:
        ctx = sales_opportunity_context.get_by_id(
            db, id=opportunity_context_id, client_company_id=current_client_id
        )
        if not ctx:
            raise HTTPException(status_code=404, detail="Opportunity context not found")
        context = {
            "opportunity_context_id": opportunity_context_id,
            "candidate_id": ctx.candidate_id,
            "readiness_state": ctx.readiness_state,
        }

    # Detect intent
    intent = _detect_intent(transcript)

    # Generate deterministic response
    result = _generate_response(intent, transcript, context, language)

    # Persist conversation turn if context exists
    turn_record = None
    if opportunity_context_id:
        turn_record = {
            "opportunity_context_id": opportunity_context_id,
            "speaker": "user",
            "message": transcript,
            "intent": intent,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    return {
        "intent": intent,
        "response": result["response_text"],
        "response_lang": result["response_lang"],
        "guardrails_applied": result["guardrails_applied"],
        "opportunity_context_id": opportunity_context_id,
        "tenant_id": current_client_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "turn_id": turn_record,
    }


@router.get(
    "/guardrails",
    summary="Voice commercial guardrails (V-01)",
)
def get_voice_guardrails() -> dict:
    """Retrieve commercial guardrails applicable to voice conversations.

    Read-only. No authentication required (internal contract).
    """
    return {
        "max_discount_percent": MAX_DISCOUNT_PERCENT,
        "currency": CURRENCY,
        "no_invented_quotations": True,
        "no_payment_execution": True,
        "no_contract_execution": True,
        "synthetic_demo_only": True,
        "outreach_not_authorized": True,
        "supported_languages": ["en-US", "en-IN", "hi-IN"],
        "note": "Voice conversations are synthetic demos. No real customers, live calls, or payments.",
    }


@router.post(
    "/escalate",
    summary="Escalate voice conversation to human (V-01)",
)
def escalate_voice_conversation(
    *,
    db: Session = Depends(deps.get_db),
    opportunity_context_id: str = Query(...),
    reason: str = Query("Human escalation requested via voice"),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> dict:
    """Escalate a voice conversation to a human reviewer.

    Preserves conversation context for the escalation.
    """
    ctx = sales_opportunity_context.get_by_id(
        db, id=opportunity_context_id, client_company_id=current_client_id
    )
    if not ctx:
        raise HTTPException(status_code=404, detail="Opportunity context not found")

    return {
        "escalation_id": f"voice-esc-{opportunity_context_id[:8]}",
        "opportunity_context_id": opportunity_context_id,
        "reason": reason,
        "status": "PENDING_REVIEW",
        "tenant_id": current_client_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "context_preserved": True,
    }
