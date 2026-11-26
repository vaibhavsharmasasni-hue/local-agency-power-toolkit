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
    # Use Decimal for exact monetary arithmetic
    base_price = Decimal(policy.base_price_paise) / Decimal("100")
    max_discount = Decimal(str(policy.max_discount_percent))
    min_price = Decimal(policy.min_approved_price_paise) / Decimal("100")
    currency = policy.currency or "INR"

    calc_discount_pct = None
    calc_price = None

    if requested_price is not None and base_price > 0:
        req = Decimal(requested_price) / Decimal("100")
        discount = ((base_price - req) / base_price) * Decimal("100")
        calc_discount_pct = discount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        calc_price = req
    elif requested_discount_percent is not None:
        calc_discount_pct = Decimal(str(requested_discount_percent)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        calc_price = (base_price * (Decimal("1") - Decimal(str(requested_discount_percent)) / Decimal("100"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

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
        threshold = Decimal(str(policy.human_approval_threshold)) if policy.human_approval_threshold is not None else None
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

    # Check unknown payment terms
    if not policy.approved_payment_terms:
        missing.append("Approved payment terms not specified (UNKNOWN)")

    # Final values as float for JSON serialization (exact decimal preserved via quantize)
    final_price_paise = int((calc_price * Decimal("100")).to_integral_value(rounding=ROUND_HALF_UP)) if calc_price is not None else None
    final_discount = float(calc_discount_pct) if calc_discount_pct is not None else None

    return {
        "disposition": disposition,
        "calculated_price_paise": final_price_paise,
        "calculated_discount_percent": final_discount,
        "suggested_alternative": suggested_alt,
        "required_approvals": required_approvals,
        "missing_information": missing,
        "recommended_action": recommended_action,
    }