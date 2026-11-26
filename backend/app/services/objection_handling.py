import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.objection_handling import objection_record as or_crud

OBJECTION_POLICY_VERSION = "1.0"

OBJECTION_KEYWORDS = {
    "PRICE": ["expensive", "price", "cost", "too much", "overpriced"],
    "BUDGET": ["budget", "can't afford", "no money", "limited funds"],
    "TRUST": ["trust", "reliable", "reputation", "credible"],
    "EXISTING_VENDOR": ["existing vendor", "current provider", "already using", "current supplier"],
    "COMPETITOR": ["competitor", "alternative", "cheaper option", "other company"],
    "PRODUCT_FIT": ["doesn't fit", "not suitable", "wrong product", "not what we need"],
    "IMPLEMENTATION": ["implement", "deploy", "setup", "integration", "migration"],
    "TIMING": ["not now", "too soon", "later", "timing", "not ready"],
    "DECISION_AUTHORITY": ["need approval", "decision maker", "boss", "committee"],
    "ROI_UNCERTAINTY": ["roi", "return on investment", "value", "worth it", "benefit"],
    "SECURITY_PRIVACY": ["security", "privacy", "data protection", "compliance"],
    "CONTRACT_TERMS": ["contract", "terms", "agreement", "legal"],
}


def classify_objection(text: str) -> List[str]:
    lower = text.lower()
    categories = []
    for cat, keywords in OBJECTION_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            categories.append(cat)
    if not categories:
        return ["UNKNOWN"]
    if len(categories) > 1:
        return ["MULTIPLE_OBJECTIONS"] + categories
    return categories


def generate_objection_response(
    *,
    category: str,
    customer_statement: str,
    approved_knowledge: Optional[Dict[str, Any]] = None,
    conversation_context: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    ak = approved_knowledge or {}
    ctx = conversation_context or []

    # Build response based on category
    ack = "I understand your concern."
    clarification = None
    response = ""
    limitations = []
    recommended_action = "CONTINUE_DISCOVERY"
    status = "RESPONSE_PROPOSED"

    if category == "PRICE":
        ack = "I understand that price is an important consideration."
        if ak.get("approved_pricing") is None:
            response = "I don't have confirmed pricing information available. This remains UNKNOWN and would need to be confirmed by our team."
            clarification = "Would you like me to connect you with someone who can provide detailed pricing?"
            status = "CLARIFICATION_REQUIRED"
            limitations = ["Pricing is UNKNOWN — not confirmed"]
        else:
            response = f"Based on our approved pricing of {ak.get('approved_pricing')} {ak.get('currency', 'USD')}, I can explain the value proposition."
            clarification = "What budget range would work for your organization?"
    elif category == "EXISTING_VENDOR":
        ack = "I understand you're currently working with another provider."
        response = "I appreciate you sharing that. I'd like to understand what's working well and where there might be gaps, so I can share relevant information."
        clarification = "What aspects of your current solution are most important to you?"
    elif category == "PRODUCT_FIT":
        ack = "I understand you have specific requirements."
        response = "Let me make sure I understand your needs correctly so I can share relevant product information."
        clarification = "Could you elaborate on the specific requirements that aren't being met?"
    elif category == "TRUST":
        ack = "I understand trust is essential."
        response = "I appreciate that concern. I can share information about our approved capabilities and evidence."
        clarification = "What specific aspects would help build confidence?"
    elif category == "IMPLEMENTATION":
        ack = "I understand implementation concerns are important."
        response = "I can share information about our implementation approach and requirements."
        clarification = "What are your main implementation concerns?"
    else:
        response = "I appreciate you raising that concern. Let me see how I can help address it."
        clarification = "Could you tell me more about your specific concern?"

    # Add limitations
    if not ak.get("approved_pricing"):
        limitations.append("Pricing is UNKNOWN")
    if not ak.get("supporting_evidence"):
        limitations.append("Limited evidence available")

    # Check for refusal override
    lower = customer_statement.lower()
    refusal_words = ["no", "not interested", "stop", "don't contact", "refuse", "decline"]
    if any(w in lower for w in refusal_words):
        status = "CONVERSATION_TERMINATED"
        recommended_action = "TERMINATE_CONVERSATION"
        response = "Understood. I will respect your decision. No further discussion will be initiated."

    return {
        "category": category,
        "customer_statement": customer_statement,
        "acknowledgment": ack,
        "classification_basis": f"Keyword matching against objection category: {category}",
        "response_proposal": response,
        "clarification_question": clarification,
        "known_limitations": limitations,
        "recommended_action": recommended_action,
        "status": status,
        "human_approval_required": True,
    }