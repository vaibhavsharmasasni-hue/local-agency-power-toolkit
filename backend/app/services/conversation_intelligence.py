import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.conversation_intelligence import conversation_session as cs_crud, conversation_turn as ct_crud

CONVERSATION_POLICY_VERSION = "1.0"

REFUSAL_KEYWORDS = ["no", "not interested", "stop", "don't contact", "do not contact", "unsubscribe", "refuse", "decline", "no thanks"]
ESCALATION_KEYWORDS = ["human", "agent", "manager", "supervisor", "speak to", "talk to"]


def _parse(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value


def classify_turn(content: str) -> str:
    lower = content.lower()
    if any(kw in lower for kw in REFUSAL_KEYWORDS):
        return "REFUSAL"
    if any(kw in lower for kw in ESCALATION_KEYWORDS):
        return "ESCALATION"
    if "?" in content:
        return "QUESTION"
    return "MESSAGE"


def generate_response_proposal(
    *,
    current_message: str,
    conversation_history: List[Dict[str, Any]],
    approved_knowledge: Optional[Dict[str, Any]] = None,
    customer_requirements: Optional[Dict[str, Any]] = None,
    solution_matches: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    ak = approved_knowledge or {}
    cr = customer_requirements or {}
    sm = solution_matches or []
    lower_msg = current_message.lower()

    # Check for refusal
    if classify_turn(current_message) == "REFUSAL":
        return {
            "proposed_response": "Understood. I will respect your decision. No further outreach will be made. Thank you for your time.",
            "clarification_questions": [],
            "abstention_reason": "Customer declined further engagement.",
            "evidence_refs": [],
            "next_step": "TERMINATE_CONVERSATION",
        }

    # Check for escalation
    if classify_turn(current_message) == "ESCALATION":
        return {
            "proposed_response": "I understand you'd like to speak with someone. I'll connect you with a human specialist who can assist further.",
            "clarification_questions": [],
            "abstention_reason": None,
            "evidence_refs": [],
            "next_step": "ESCALATE_TO_HUMAN",
        }

    # Build context
    already_asked = set()
    for turn in conversation_history:
        if turn.get("role") == "assistant" and "?" in turn.get("content", ""):
            already_asked.add(turn.get("content", ""))

    clarification = []
    if not cr.get("budget"):
        q = "Could you share your approximate budget for this initiative?"
        if q not in already_asked:
            clarification.append(q)
    if not cr.get("decision_maker"):
        q = "Who will be the primary decision-maker for this purchase?"
        if q not in already_asked:
            clarification.append(q)
    if not cr.get("timeline"):
        q = "What is your expected timeline for implementation?"
        if q not in already_asked:
            clarification.append(q)

    # Check for customer question about product
    if "price" in lower_msg or "cost" in lower_msg or "pricing" in lower_msg:
        pricing = ak.get("approved_pricing")
        if pricing is None:
            return {
                "proposed_response": "I don't have confirmed pricing information available at this time. This remains UNKNOWN and would need to be confirmed by our team.",
                "clarification_questions": clarification,
                "abstention_reason": "Pricing is UNKNOWN — not confirmed.",
                "evidence_refs": ak.get("supporting_evidence", []),
                "next_step": "AWAIT_HUMAN_INPUT",
            }

    # Check for feature/product info request
    if "feature" in lower_msg or "what does" in lower_msg or "tell me about" in lower_msg:
        features = ak.get("features", [])
        benefits = ak.get("approved_benefits", [])
        if features:
            resp = "Based on our approved product information:\n"
            resp += "Features: " + ", ".join(features[:5]) + "\n"
            if benefits:
                resp += "Benefits: " + ", ".join(benefits[:3]) + "\n"
            return {
                "proposed_response": resp,
                "clarification_questions": clarification,
                "abstention_reason": None,
                "evidence_refs": ak.get("supporting_evidence", []),
                "next_step": "CONTINUE_DISCOVERY",
            }

    # Default: acknowledge and ask next question
    if clarification:
        return {
            "proposed_response": "Thank you for sharing that information. To better understand your needs, I have a few questions.",
            "clarification_questions": clarification[:2],
            "abstention_reason": None,
            "evidence_refs": ak.get("supporting_evidence", []),
            "next_step": "CONTINUE_DISCOVERY",
        }

    return {
        "proposed_response": "Thank you for the information. Based on what we've discussed, I can help explore suitable solutions. Would you like to proceed?",
        "clarification_questions": [],
        "abstention_reason": None,
        "evidence_refs": ak.get("supporting_evidence", []),
        "next_step": "READY_FOR_SOLUTION_MATCHING",
    }