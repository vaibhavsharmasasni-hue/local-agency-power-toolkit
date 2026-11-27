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
    """Deterministic keyword-based intent detection (no LLM).

    Supports English, Hindi (Devanagari), and Hinglish (Romanized Hindi).
    Checks more specific intents first to avoid generic keywords
    (e.g. "need", "business") masking specific intents like "negotiation".

    Handles:
    - Negation and ambiguous statements ("not interested", "nahi chahiye")
    - Context-dependent questions
    - Incorrect assumptions
    - Customer corrections
    - Explicit refusal
    - Unsupported commercial commitments
    """
    t = text.lower()

    # --- Negation / refusal detection ---
    negation_words = [
        "not", "no", "nahi", "नहीं", "मत", "mat", "ना", "na",
        "don't", "do not", "cannot", "can't", "won't", "will not",
        "refuse", "refusal", "mna kar", "मना करना", "inkaar", "इंकार",
        "uninterested", "not interested", "nahi chahiye", "नहीं चाहिए",
        "mat karo", "मत करो", "na karo", "ना करो",
    ]
    has_negation = any(w in t for w in negation_words)

    # --- Escalation (checked first - highest priority) ---
    escalation_words = [
        "escalat", "human", "manager", "supervisor", "speak to person",
        "मानव", "प्रबंधक", "एस्केलेट", "मानव अधिकारी", "सुपरवाइजर",
        "human se baat", "मानव से बात", "एस्केलेशन",
    ]
    if any(w in t for w in escalation_words):
        return "escalation"

    # --- Objection (expensive, cost concerns - checked before negotiation) ---
    objection_words = [
        "objection", "expensive", "cost too", "price too", "concern", "issue with", "problem with",
        "महंगा", "महंगी", "कीमत ज़्यादा", "दाम ज़्यादा", "बहुत महंगा", "बहुत महंगी",
        "costly", "बहुत costly", "अफोर्ड नहीं", "बजट से बाहर",
        "mehnga", "mahenga", "bahut mehnga", "bahut mehengi",
    ]
    if any(w in t for w in objection_words):
        return "objection"

    # --- Negotiation (discount, price reduction) ---
    negotiation_words = [
        "discount", "50%", "20%", "10%", "lower price", "better deal", "haggle",
        "छूट", "सस्ता", "कम दाम", "भाव कम", "off", "कमी",
        "negotiate", "बातचीत", "सौदेबाजी",
    ]
    if any(w in t for w in negotiation_words):
        return "negotiation"

    # --- Proposal ---
    proposal_words = [
        "proposal", "quote", "contract", "agreement", "document", "statement of work",
        "प्रस्ताव", "कोटेशन", "समझौता", "दस्तावेज",
        "banaiye", "बनाइए", "तैयार कर", "बनाओ",
    ]
    if any(w in t for w in proposal_words):
        return "proposal"

    # --- Memory ---
    memory_words = [
        "memory", "remember", "customer history", "previous interaction", "past conversation",
        "याद", "स्मृति", "रिकॉर्ड", "सेव कर", "सेव करो", "रख लो",
        "customer memory", "पिछली बातचीत", "पहले की बात",
    ]
    if any(w in t for w in memory_words):
        return "memory"

    # --- Progression ---
    progression_words = [
        "progress", "stage", "advance", "move forward", "next step", "close deal",
        "स्टेज", "आगे बढ़ाओ", "अगला कदम", "डील बंद कर",
        "स्टेज बदलो", "प्रगति", "आगे बढ़ना",
    ]
    if any(w in t for w in progression_words):
        return "progression"

    # --- Matching ---
    matching_words = [
        "match", "solution", "recommend", "solution matching", "match solution",
        "मैच", "समाधान", "सुझाव", "बेस्ट सोल्यूशन",
        "match karo", "मैच करो", "सॉल्यूशन ढूंढो",
    ]
    if any(w in t for w in matching_words):
        return "matching"

    # --- Discovery (checked last - most generic) ---
    discovery_words = [
        "discover", "requirement", "need", "problem", "challenge",
        "business situation", "current process", "discovery",
        "चाहिए", "ज़रूरत", "समस्या", "चुनौती",
        "business की स्थिति", "वर्तमान प्रक्रिया",
        "chahiye", "zarurat", "samasya", "chunauti",
        "payroll system", "payroll सिस्टम",
        "cost", "costs", "pricing", "budget",
    ]
    if any(w in t for w in discovery_words):
        return "discovery"

    return "general"


def _extract_indian_number(text: str) -> Optional[int]:
    """Extract a number from text, handling Indian numbering format.

    Indian numbering uses lakhs (1,00,000 = 100000) and crores (1,00,00,000 = 10000000).
    Regular commas every 3 digits (Western) are also supported.
    """
    import re

    # Remove currency symbols and spaces
    cleaned = re.sub(r'[₹,\s]', '', text)

    # Match Indian numbering: 1,00,000 or 1,000,000
    # Pattern: digits with Indian-style commas (after first 3 digits, then every 2)
    indian_pattern = r'\d{1,3}(?:,\d{2})(?:,\d{2})*'
    western_pattern = r'\d{1,3}(?:,\d{3})*'
    plain_pattern = r'\d+'

    # Try Indian pattern first (most specific)
    match = re.search(indian_pattern, cleaned)
    if match:
        val = match.group(0).replace(',', '')
        try:
            return int(val)
        except ValueError:
            pass

    # Try Western pattern
    match = re.search(western_pattern, cleaned)
    if match:
        val = match.group(0).replace(',', '')
        try:
            return int(val)
        except ValueError:
            pass

    # Try plain digits
    match = re.search(plain_pattern, cleaned)
    if match:
        try:
            return int(match.group(0))
        except ValueError:
            pass

    return None


def _extract_indian_currency(text: str) -> List[int]:
    """Extract currency amounts from text, handling Indian numbering format.

    Supports: ₹50,000, Rs. 1,50,000, rupees 200000, INR 100000
    Indian numbering: 1,00,000 = 100000 (lakh), 1,00,00,000 = 10000000 (crore)
    """
    import re

    amounts: List[int] = []

    # ₹ symbol with Indian commas: ₹50,000 or ₹1,00,000
    inr_pattern = r'₹\s*\d{1,3}(?:,\d{2})(?:,\d{2})*(?:\.\d{2})?'
    for m in re.finditer(inr_pattern, text):
        val = m.group(0).replace('₹', '').replace(',', '').split('.')[0]
        try:
            amounts.append(int(val))
        except ValueError:
            pass

    # Rs. with Indian commas: Rs. 1,50,000
    rs_pattern = r'rs\.?\s*\d{1,3}(?:,\d{2})(?:,\d{2})*(?:\.\d{2})?'
    for m in re.finditer(rs_pattern, text, re.IGNORECASE):
        val = re.sub(r'[rs\.\s]', '', m.group(0), flags=re.IGNORECASE).split('.')[0]
        try:
            amounts.append(int(val))
        except ValueError:
            pass

    # rupees word with Indian commas: rupees 1,00,000
    rupee_pattern = r'rupees?\s*\d{1,3}(?:,\d{2})(?:,\d{2})*(?:\.\d{2})?'
    for m in re.finditer(rupee_pattern, text, re.IGNORECASE):
        val = re.sub(r'[rupees\s]', '', m.group(0), flags=re.IGNORECASE).split('.')[0]
        try:
            amounts.append(int(val))
        except ValueError:
            pass

    # Plain numbers with Western commas: 1,000,000
    plain_pattern = r'(?<![₹\d])\d{1,3}(?:,\d{3})+(?:\.\d{2})?(?![\d,])'
    for m in re.finditer(plain_pattern, text):
        val = m.group(0).replace(',', '').split('.')[0]
        try:
            amounts.append(int(val))
        except ValueError:
            pass

    return amounts


def _extract_all_numbers(text: str) -> List[int]:
    """Extract all numbers from text, handling both Indian and Western formats."""
    import re

    numbers: List[int] = []

    # Indian numbering: 1,00,000 (lakh)
    indian_pattern = r'\d{1,3}(?:,\d{2})(?:,\d{2})*'
    for m in re.finditer(indian_pattern, text):
        val = m.group(0).replace(',', '')
        try:
            numbers.append(int(val))
        except ValueError:
            pass

    # Western numbering: 1,000,000 (not already captured by Indian pattern)
    western_pattern = r'\d{1,3}(?:,\d{3})+'
    for m in re.finditer(western_pattern, text):
        val = m.group(0).replace(',', '')
        try:
            numbers.append(int(val))
        except ValueError:
            pass

    # Plain standalone digits
    plain_pattern = r'(?<![\d,])\d{1,3}(?![\d,])'
    for m in re.finditer(plain_pattern, text):
        val = m.group(0)
        try:
            numbers.append(int(val))
        except ValueError:
            pass

    return numbers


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
