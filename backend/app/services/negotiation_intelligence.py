import json
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.negotiation_intelligence import negotiation_policy as np_crud, negotiation_record as nr_crud

NEGOTIATION_POLICY_VERSION = "1.0"

REQUEST_TYPE_KEYWORDS = {
    "PRICE_NEGOTIATION": ["price", "cost", "rate", "fee"],
    "DISCOUNT_REQUEST": ["discount", "reduce", "lower price", "cheaper"],
    "BUDGET_MISMATCH": ["budget", "can't afford", "too much", "over budget"],
    "PAYMENT_TERMS_REQUEST": ["payment terms", "payment", "net 30", "net 60"],
    "CONTRACT_TERM_REQUEST": ["contract", "duration", "term", "months"],
    "PACKAGE_CHANGE": ["package", "plan", "tier", "bundle"],
    "QUANTITY_NEGOTIATION": ["quantity", "volume", "bulk", "units"],
    "ADDITIONAL_SERVICE_REQUEST": ["additional", "extra", "add-on", "more services"],
}


def classify_request(text: str) -> str:
    lower = text.lower()
    for rtype, keywords in REQUEST_TYPE_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            return rtype
    return "UNKNOWN"


def evaluate_negotiation(
    *,
    policy: Any,
    customer_request: str,
    requested_price: Optional[float] = None,
    requested_discount_percent: Optional[float] = None,
) -> Dict[str, Any]:
    base_price = float(policy.base_price)
    max_discount = float(policy.max_discount_percent)
    min_price = float(policy.min_approved_price)
    currency = policy.currency or "INR"

    # Calculate discount from requested price
    calc_discount_pct = None
    calc_price = None
    if requested_price is not None and base_price > 0:
        discount = ((base_price - requested_price) / base_price) * 100
        calc_discount_pct = round(discount, 2)
        calc_price = requested_price
    elif requested_discount_percent is not None:
        calc_discount_pct = requested_discount_percent
        calc_price = base_price * (1 - requested_discount_percent / 100)

    # Determine disposition
    disposition = "INSUFFICIENT_INFORMATION"
    missing = []
    required_approvals = []
    suggested_alt = None
    recommended_action = "CONTINUE_NEGOTIATION"

    if base_price <= 0:
        return {
            "disposition": "INSUFFICIENT_INFORMATION",
            "calculated_price": None,
            "calculated_discount_percent": None,
            "suggested_alternative": None,
            "required_approvals": [],
            "missing_information": ["Base price is zero or not configured"],
            "recommended_action": "CLARIFY_REQUIREMENTS",
        }

    if requested_price is None and requested_discount_percent is None:
        missing.append("No specific price or discount requested")
        return {
            "disposition": "INSUFFICIENT_INFORMATION",
            "calculated_price": None,
            "calculated_discount_percent": None,
            "suggested_alternative": None,
            "required_approvals": [],
            "missing_information": missing,
            "recommended_action": "CLARIFY_REQUIREMENTS",
        }

    # Check if within policy
    if calc_discount_pct is not None and calc_discount_pct <= max_discount:
        if calc_price is not None and calc_price >= min_price:
            disposition = "WITHIN_APPROVED_POLICY"
            recommended_action = "PROCEED_WITH_APPROVED_TERMS"
        else:
            disposition = "OUTSIDE_APPROVED_POLICY"
            suggested_alt = f"Minimum approved price is {min_price} {currency}"
            recommended_action = "OFFER_ALTERNATIVE"
    elif calc_discount_pct is not None and calc_discount_pct > max_discount:
        # Check if within human approval threshold
        threshold = policy.human_approval_threshold
        if threshold is not None and calc_discount_pct <= threshold:
            disposition = "APPROVAL_REQUIRED"
            required_approvals = ["commercial_manager"]
            recommended_action = "ESCALATE_FOR_APPROVAL"
        else:
            disposition = "OUTSIDE_APPROVED_POLICY"
            suggested_alt = f"Maximum permitted discount is {max_discount}%. Consider offering {min_price} {currency} as the lowest price."
            recommended_action = "OFFER_ALTERNATIVE"

    # Check min price violation
    if calc_price is not None and calc_price < min_price:
        if disposition != "APPROVAL_REQUIRED":
            disposition = "OUTSIDE_APPROVED_POLICY"
        suggested_alt = f"Minimum approved price is {min_price} {currency}. Offer at {min_price} {currency}."

    # Check combined concessions
    concessions = json.loads(policy.approved_concessions) if policy.approved_concessions else []
    if len(concessions) > 0:
        # Could add combined concession logic here
        pass

    # Check unknown payment terms
    if not policy.approved_payment_terms:
        missing.append("Approved payment terms not specified (UNKNOWN)")

    # Check offer validity
    if policy.offer_validity_days:
        pass  # Could check expiration

    return {
        "disposition": disposition,
        "calculated_price": round(calc_price, 2) if calc_price is not None else None,
        "calculated_discount_percent": calc_discount_pct,
        "suggested_alternative": suggested_alt,
        "required_approvals": required_approvals,
        "missing_information": missing,
        "recommended_action": recommended_action,
    }