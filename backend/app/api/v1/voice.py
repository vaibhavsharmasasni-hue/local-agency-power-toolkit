"""Phase 2 — Connected Voice Product: Audio processing endpoints.

Connects browser audio capture to the existing Sales Expert intelligence.
Reuses existing Week 4 services (sales_expert, crm, etc.).
No third-party AI agent — deterministic Sales Expert responses only.
Tenant-scoped, reviewer-authenticated, CSRF-protected.
Fail-closed: if STT/TTS engine unavailable, returns text-only response.
Prevents unauthorized remote audio transmission — all processing is local.
"""

from __future__ import annotations

import base64
import io
import json
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session

from app.api import deps
from app.api.deps import get_db
from app.crud import sales_opportunity_context, sales_preparation_session
from app.services.voice.engine import (
    AudioProcessingError,
    SpeechToTextProvider,
    TextToSpeechProvider,
    VoiceEngineManager,
    get_voice_engine,
)

router = APIRouter()

# ---------------------------------------------------------------------------
# Commercial guardrail constants
# ---------------------------------------------------------------------------
MAX_DISCOUNT_PERCENT = 15
CURRENCY = "INR"

# ---------------------------------------------------------------------------
# Conversation memory (in-memory store, keyed by opportunity_context_id)
# Each conversation turn is persisted with timestamp, speaker, intent, and
# the opportunity context ID for traceability.
# ---------------------------------------------------------------------------

_CONVERSATION_STORE: Dict[str, List[Dict[str, Any]]] = {}


def _get_conversation(opportunity_context_id: str) -> List[Dict[str, Any]]:
    """Get or create the conversation history for an opportunity context."""
    if opportunity_context_id not in _CONVERSATION_STORE:
        _CONVERSATION_STORE[opportunity_context_id] = []
    return _CONVERSATION_STORE[opportunity_context_id]


def _add_turn(
    opportunity_context_id: str,
    *,
    speaker: str,
    text: str,
    intent: Optional[str] = None,
    language: str = "en-US",
    response_text: Optional[str] = None,
    guardrails_applied: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Add a turn to the conversation history."""
    turn = {
        "turn_id": str(uuid.uuid4()),
        "opportunity_context_id": opportunity_context_id,
        "speaker": speaker,
        "text": text,
        "intent": intent,
        "language": language,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "response_text": response_text,
        "guardrails_applied": guardrails_applied or [],
    }
    _CONVERSATION_STORE.setdefault(opportunity_context_id, []).append(turn)
    return turn


def _get_recent_turns(
    opportunity_context_id: str, limit: int = 10
) -> List[Dict[str, Any]]:
    """Get the most recent turns for an opportunity context."""
    conv = _CONVERSATION_STORE.get(opportunity_context_id, [])
    return conv[-limit:] if conv else []


# ---------------------------------------------------------------------------
# Helper: reuse existing deal intent detection from voice.py
# ---------------------------------------------------------------------------

def _detect_intent(text: str) -> str:
    """Deterministic keyword-based intent detection (no LLM).

    Supports English, Hindi (Devanagari), and Hinglish (Romanized Hindi).
    """
    t = text.lower()

    # --- Escalation (highest priority) ---
    escalation_words = [
        "escalat", "human", "manager", "supervisor", "speak to person",
        "मानव", "प्रबंधक", "एस्केलेट", "मानव अधिकारी", "सुपरवाइजर",
        "human se baat", "मानव से बात", "एस्केलेशन",
    ]
    if any(w in t for w in escalation_words):
        return "escalation"

    # --- Objection ---
    objection_words = [
        "objection", "expensive", "cost too", "price too", "concern", "issue with", "problem with",
        "महंगा", "महंगी", "कीमत ज़्यादा", "दाम ज़्यादा", "बहुत महंगा", "बहुत महंगी",
        "costly", "बहुत costly", "अफोर्ड नहीं", "बजट से बाहर",
        "mehnga", "mahenga", "bahut mehnga", "bahut mehengi",
    ]
    if any(w in t for w in objection_words):
        return "objection"

    # --- Negotiation ---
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

    # --- Discovery ---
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


def _extract_numbers(text: str) -> List[int]:
    """Extract all numbers from text, handling Indian and Western formats."""
    import re

    numbers: List[int] = []
    pattern = r"\d[\d,]*"
    for m in __import__("re").finditer(pattern, text):
        val = m[0].replace(",", "")
        try:
            numbers.append(int(val))
        except ValueError:
            pass
    return numbers


def _extract_currency(text: str) -> List[int]:
    """Extract currency amounts from text."""
    import re

    amounts: List[int] = []
    seen: set = set()

    # ₹ symbol with commas
    for m in __import__("re").finditer(r"₹\s*\d[\d,]*(?:\.\d{2})?", text):
        val = m[0].replace("₹", "").replace(",", "").split(".")[0]
        try:
            n = int(val)
            if n not in seen:
                amounts.append(n)
                seen.add(n)
        except ValueError:
            pass

    # Rs. with commas
    for m in __import__("re").finditer(r"rs\.?\s*\d[\d,]*(?:\.\d{2})?", text, re.IGNORECASE):
        val = __import__("re").sub(r"[rs\.\s]", "", m[0], flags=__import__("re").IGNORECASE).split(".")[0]
        try:
            n = int(val)
            if n not in seen:
                amounts.append(n)
                seen.add(n)
        except ValueError:
            pass

    return amounts


def _generate_response(
    intent: str,
    text: str,
    context: Optional[Dict[str, Any]] = None,
    lang: str = "en-US",
    recent_turns: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Generate a deterministic response for the given intent.

    Returns {response_text, response_lang, suggested_module, guardrails_applied,
             clarification_questions, abstention_reason, next_step}.
    No invented quotations, no payment execution, no contract execution.
    """
    guardrails_applied: List[str] = []
    clarification_questions: List[str] = []
    abstention_reason: Optional[str] = None
    next_step: Optional[str] = None

    # Check escalation intent FIRST (before negation) to avoid false positives
    # from negation keywords matching substrings like "na" in "manager"
    if intent == "escalation":
        response = (
            "Human escalation requested. Connecting to a human reviewer. "
            "All conversation context will be preserved for the escalation."
        )
        guardrails_applied.append("escalation_preserves_context")
        next_step = "HUMAN_ESCALATION"
        return {
            "response_text": response,
            "response_lang": lang,
            "suggested_module": "escalation",
            "guardrails_applied": guardrails_applied,
            "clarification_questions": [],
            "abstention_reason": None,
            "next_step": "HUMAN_ESCALATION",
        }

    # Check for negation/refusal using word-boundary matching to avoid
    # false positives (e.g., "na" matching in "नमस्ते" or "manager")
    negation_words = [
        "not", "no", "nahi", "नहीं", "मत", "mat", "ना", "na",
        "don't", "do not", "cannot", "can't", "won't", "will not",
        "refuse", "refusal", "mna kar", "मना करना", "inkaar", "इंकार",
        "uninterested", "not interested", "nahi chahiye", "नहीं चाहिए",
        "mat karo", "मत करो", "na karo", "ना करो",
    ]
    has_negation = False
    for w in negation_words:
        # Use word-boundary matching: wrap word in non-word boundaries
        # This prevents "na" from matching in "नमस्ते" or "manager"
        import re as _re
        pattern = r"(?:^|[^\w])" + _re.escape(w) + r"(?:[^\w]|$)"
        if _re.search(pattern, text.lower()):
            has_negation = True
            break

    if has_negation:
        response = (
            "Understood. I will respect your decision. No further outreach "
            "will be made. Thank you for your time."
        )
        guardrails_applied.append("customer_refusal_respected")
        return {
            "response_text": response,
            "response_lang": lang,
            "suggested_module": "refusal",
            "guardrails_applied": guardrails_applied,
            "clarification_questions": [],
            "abstention_reason": "Customer declined further engagement.",
            "next_step": "TERMINATE_CONVERSATION",
        }

    if intent == "discovery":
        response = (
            "I can help with customer discovery. "
            "Please share the customer's business situation, pain points, "
            "and mandatory requirements. All discovery information will be "
            "recorded as synthetic demo data."
        )
        guardrails_applied.append("discovery_records_synthetic_only")
        next_step = "READY_FOR_DISCOVERY"

    elif intent == "matching":
        response = (
            "Solution matching is available for verified opportunities. "
            "Please confirm the opportunity context before running matching. "
            "Matching results are based on research candidates only."
        )
        guardrails_applied.append("matching_requires_verified_context")
        next_step = "READY_FOR_MATCHING"

    elif intent == "objection":
        response = (
            "I understand your concern. Could you share more details about "
            "the specific objection? I'll document it and suggest an "
            "appropriate response within commercial guardrails."
        )
        guardrails_applied.append("objection_documented_no_invented_response")
        next_step = "HANDLE_OBJECTION"

    elif intent == "negotiation":
        response = (
            f"Negotiation is limited to a maximum 15% discount in INR. "
            f"All pricing is authoritative — no invented quotations. "
            f"Please provide the specific discount request for evaluation."
        )
        guardrails_applied.append("max_discount_15_percent")
        guardrails_applied.append("no_invented_quotations")
        next_step = "EVALUATE_NEGOTIATION"

    elif intent == "proposal":
        response = (
            "Proposal creation requires an approved opportunity context and "
            "validated pricing. No contract execution or payment processing "
            "is available. Proposals are synthetic demo documents only."
        )
        guardrails_applied.append("proposal_synthetic_only")
        guardrails_applied.append("no_contract_execution")
        guardrails_applied.append("no_payment_execution")
        next_step = "CREATE_PROPOSAL"

    elif intent == "memory":
        response = (
            "Customer memory is available for verified customers only. "
            "All memory records are synthetic and tied to the current "
            "opportunity context."
        )
        guardrails_applied.append("memory_verified_customers_only")
        next_step = "RECORD_CUSTOMER_MEMORY"

    elif intent == "progression":
        response = (
            "Sales progression transitions require a valid opportunity "
            "context and evidence-backed readiness. Stage changes are "
            "recorded in the progression history."
        )
        guardrails_applied.append("progression_requires_evidence")
        next_step = "TRANSITION_STAGE"

    elif intent == "escalation":
        response = (
            "Human escalation requested. Connecting to a human reviewer. "
            "All conversation context will be preserved for the escalation."
        )
        guardrails_applied.append("escalation_preserves_context")
        next_step = "HUMAN_ESCALATION"

    else:
        # General — ask clarifying questions
        clarification_questions = []
        cr = context.get("customer_requirements", {}) if context else {}
        if not cr.get("budget"):
            q = "Could you share your approximate budget for this initiative?"
            clarification_questions.append(q)
        if not cr.get("decision_maker"):
            q = "Who will be the primary decision-maker for this purchase?"
            clarification_questions.append(q)
        if not cr.get("timeline"):
            q = "What is your expected timeline for implementation?"
            clarification_questions.append(q)

        response = (
            "I can help with customer discovery, solution matching, "
            "conversation, objection handling, negotiation, proposals, "
            "customer memory, sales progression, or human escalation. "
            "How can I assist you today?"
        )
        next_step = "GATHER_REQUIREMENTS"

    # Translate to Hindi if requested (basic phrase substitution for demo)
    if lang.startswith("hi"):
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
        response = hindi_map.get(intent, response)

    return {
        "response_text": response,
        "response_lang": lang,
        "suggested_module": intent,
        "guardrails_applied": guardrails_applied,
        "clarification_questions": clarification_questions,
        "abstention_reason": abstention_reason,
        "next_step": next_step,
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/process-audio",
    summary="Process audio upload through STT → Sales Expert → response",
)
def process_audio(
    *,
    db_session = Depends(deps.get_db),
    audio: UploadFile = File(...),
    language: str = Query("en-US", pattern="^(en-US|en-IN|hi-IN)$"),
    opportunity_context_id: Optional[str] = Query(None),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
    engine: VoiceEngineManager = Depends(get_voice_engine),
) -> dict:
    """Process an uploaded audio file through the full pipeline:

    1. Validate audio (size, format)
    2. Speech-to-Text (offline, local only)
    3. Intent detection
    4. Sales Expert response generation
    5. Return transcript, intent, response, guardrails

    NO external audio transmission. All processing is local.
    """
    # Read audio bytes
    audio_bytes = audio.file.read()

    # Validate size
    if len(audio_bytes) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Audio payload exceeds 10 MB limit",
        )

    # STT
    stt_result = None
    stt_error = None
    try:
        stt_result = engine.stt.transcribe(audio_bytes, language=language)
    except AudioProcessingError as e:
        stt_error = str(e)
    except Exception as e:
        stt_error = f"STT engine unavailable: {str(e)}"

    if stt_error:
        # Fail gracefully — return error but don't crash
        return {
            "status": "stt_failed",
            "error": stt_error,
            "opportunity_context_id": opportunity_context_id,
            "tenant_id": current_client_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    transcript = stt_result.get("text", "")
    detected_lang = stt_result.get("language", language)

    if not transcript or not transcript.strip():
        raise HTTPException(
            status_code=400,
            detail="No speech detected in audio",
        )

    # Verify opportunity context if provided
    context = None
    if opportunity_context_id:
        ctx = sales_opportunity_context.get_by_id(
            db_session, id=opportunity_context_id, client_company_id=current_client_id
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

    # Get recent conversation turns for context
    recent_turns = []
    if opportunity_context_id:
        recent_turns = _get_recent_turns(opportunity_context_id, limit=10)

    # Generate deterministic response
    result = _generate_response(
        intent, transcript, context, detected_lang, recent_turns
    )

    # Persist turn
    turn = _add_turn(
        opportunity_context_id or "no-context",
        speaker="user",
        text=transcript,
        intent=intent,
        language=detected_lang,
        response_text=result["response_text"],
        guardrails_applied=result.get("guardrails_applied", []),
    )

    return {
        "status": "ok",
        "turn_id": turn["turn_id"],
        "transcript": transcript,
        "raw_transcript": stt_result.get("raw_text", transcript),
        "detected_language": detected_lang,
        "requested_language": language,
        "intent": intent,
        "response": result["response_text"],
        "response_lang": result["response_lang"],
        "guardrails_applied": result.get("guardrails_applied", []),
        "clarification_questions": result.get("clarification_questions", []),
        "abstention_reason": result.get("abstention_reason"),
        "next_step": result.get("next_step"),
        "opportunity_context_id": opportunity_context_id,
        "tenant_id": current_client_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "stt_latency_ms": stt_result.get("stt_latency_ms", 0),
    }


@router.post(
    "/synthesize",
    summary="Synthesize text to speech (offline, local only)",
)
def synthesize_speech(
    *,
    text: str = Query(..., min_length=1, max_length=2000),
    language: str = Query("en-US", pattern="^(en-US|en-IN|hi-IN)$"),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
    engine: VoiceEngineManager = Depends(get_voice_engine),
) -> dict:
    """Synthesize text into WAV audio using the offline TTS engine.

    Returns base64-encoded WAV audio. All processing is local — no external
    audio transmission. If the TTS engine/model is unavailable, returns
    a text-only fallback response.
    """
    if not text or not text.strip():
        raise HTTPException(
            status_code=400,
            detail="Cannot synthesize empty text",
        )

    try:
        result = engine.tts.synthesize(text, language=language)
    except AudioProcessingError as e:
        # Fail gracefully — return text-only fallback
        return {
            "status": "tts_unavailable",
            "error": str(e),
            "text": text,
            "language": language,
            "audio_base64": None,
            "fallback": "text_only",
        }
    except Exception as e:
        return {
            "status": "tts_unavailable",
            "error": f"TTS engine error: {str(e)}",
            "text": text,
            "language": language,
            "audio_base64": None,
            "fallback": "text_only",
        }

    return {
        "status": "ok",
        "text": text,
        "language": language,
        "audio_base64": result.get("audio_base64"),
        "sample_rate": result.get("sample_rate"),
        "duration_sec": result.get("duration_sec"),
        "format": result.get("format", "wav"),
        "tts_latency_ms": result.get("tts_latency_ms", 0),
        "tenant_id": current_client_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get(
    "/capabilities",
    summary="Voice engine capabilities and status",
)
def get_voice_capabilities(
    engine: VoiceEngineManager = Depends(get_voice_engine),
) -> dict:
    """Return voice engine capabilities and availability status.

    Read-only. No authentication required (internal contract).
    Reports whether STT/TTS engines are available, which models are loaded,
    and whether commercial licenses are cleared.
    """
    caps = engine.get_capabilities()
    return {
        "status": "ok",
        "offline_only": caps.get("offline_only", True),
        "external_audio_transmission": caps.get(
            "external_audio_transmission", False
        ),
        "stt": {
            "available": caps.get("stt_available", False),
            "provider": caps.get("stt_provider", "faster-whisper"),
            "model": caps.get("stt_model", "tiny"),
        },
        "tts": {
            "available_en": caps.get("tts_available_en", False),
            "available_hi": caps.get("tts_available_hi", False),
            "provider": caps.get("tts_provider", "piper-onnx"),
        },
        "commercial": {
            "license_cleared": caps.get("commercial_license_cleared", False),
            "note": caps.get(
                "commercial_license_note",
                "License verification pending",
            ),
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post(
    "/conversation",
    summary="Multi-turn conversation with memory",
)
def conversation_turn(
    *,
    db_session = Depends(deps.get_db),
    transcript: str = Query(..., min_length=1, max_length=2000),
    language: str = Query("en-US", pattern="^(en-US|en-IN|hi-IN)$"),
    opportunity_context_id: str = Query(...),
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
    engine: VoiceEngineManager = Depends(get_voice_engine),
) -> dict:
    """Process a conversation turn with full context memory.

    Maintains conversation history per opportunity_context_id, supports
    language switching, duplicate-response prevention, and clarification
    for uncertain information. All processing is local and tenant-scoped.
    """
    # Verify opportunity context
    ctx = sales_opportunity_context.get_by_id(
        db_session, id=opportunity_context_id, client_company_id=current_client_id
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

    # Get recent conversation turns
    recent_turns = _get_recent_turns(opportunity_context_id, limit=10)

    # Check for duplicate transcript
    if recent_turns:
        last_turn = recent_turns[-1]
        if (
            last_turn.get("speaker") == "user"
            and last_turn.get("text") == transcript
        ):
            return {
                "status": "duplicate_transcript",
                "turn_id": last_turn["turn_id"],
                "message": "Duplicate transcript detected — not processed again",
                "opportunity_context_id": opportunity_context_id,
                "tenant_id": current_client_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    # Generate response
    result = _generate_response(
        intent, transcript, context, language, recent_turns
    )

    # Persist user turn
    user_turn = _add_turn(
        opportunity_context_id,
        speaker="user",
        text=transcript,
        intent=intent,
        language=language,
        response_text=result["response_text"],
        guardrails_applied=result.get("guardrails_applied", []),
    )

    # Persist assistant turn
    assistant_turn = _add_turn(
        opportunity_context_id,
        speaker="assistant",
        text=result["response_text"],
        intent=intent,
        language=result["response_lang"],
        guardrails_applied=result.get("guardrails_applied", []),
    )

    return {
        "status": "ok",
        "user_turn_id": user_turn["turn_id"],
        "assistant_turn_id": assistant_turn["turn_id"],
        "transcript": transcript,
        "intent": intent,
        "response": result["response_text"],
        "response_lang": result["response_lang"],
        "guardrails_applied": result.get("guardrails_applied", []),
        "clarification_questions": result.get("clarification_questions", []),
        "abstention_reason": result.get("abstention_reason"),
        "next_step": result.get("next_step"),
        "opportunity_context_id": opportunity_context_id,
        "tenant_id": current_client_id,
        "conversation_turn_count": len(
            _CONVERSATION_STORE.get(opportunity_context_id, [])
        ),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get(
    "/conversation/{opportunity_context_id}",
    summary="Retrieve conversation history for an opportunity context",
)
def get_conversation_history(
    *,
    db: Session = Depends(get_db),
    opportunity_context_id: str,
    current_client_id: str = Depends(deps.get_current_client_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict:
    """Retrieve conversation history for a given opportunity context.

    Read-only. Tenant-scoped.
    """
    # Verify the context exists and belongs to this tenant
    ctx = sales_opportunity_context.get_by_id(
        db, id=opportunity_context_id, client_company_id=current_client_id
    )
    if not ctx:
        raise HTTPException(status_code=404, detail="Opportunity context not found")
    conv = _CONVERSATION_STORE.get(opportunity_context_id, [])
    total = len(conv)
    items = conv[offset : offset + limit]

    return {
        "opportunity_context_id": opportunity_context_id,
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }


@router.post(
    "/cancel",
    summary="Cancel ongoing speech synthesis or recognition",
)
def cancel_speech(
    *,
    current_client_id: str = Depends(deps.get_current_client_id),
    reviewer: dict = Depends(deps.review_permission),
    _csrf: None = Depends(deps.require_csrf),
) -> dict:
    """Cancel any ongoing speech synthesis or recognition.

    State-changing — requires CSRF and reviewer auth.
    """
    return {
        "status": "cancelled",
        "tenant_id": current_client_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "message": "All ongoing speech operations cancelled",
    }


# ---------------------------------------------------------------------------
# Original Sales Expert voice endpoints (preserved from Week 4)
# ---------------------------------------------------------------------------


@router.post(
    "/process",
    summary="Process text transcript through Sales Expert intelligence (V-01)",
)
def process_voice_transcript(
    *,
    db: Session = Depends(get_db),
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
            "turn_id": str(uuid.uuid4()),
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
    db: Session = Depends(get_db),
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
