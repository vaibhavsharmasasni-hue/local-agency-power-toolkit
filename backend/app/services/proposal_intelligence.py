import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.proposal_intelligence import proposal as prop_crud

PROPOSAL_POLICY_VERSION = "1.0"


def generate_proposal_draft(
    *,
    title: str,
    line_items: List[Dict[str, Any]],
    scope_of_work: Optional[str] = None,
    deliverables: Optional[List[str]] = None,
    exclusions: Optional[List[str]] = None,
    supporting_evidence: Optional[List[str]] = None,
) -> Dict[str, Any]:
    # Calculate subtotal from line items
    subtotal = 0
    for item in line_items:
        qty = item.get("quantity", 1)
        unit_price = item.get("unit_price_paise", 0)
        subtotal += qty * unit_price

    return {
        "title": title,
        "line_items": line_items,
        "subtotal_paise": subtotal if subtotal > 0 else None,
        "discount_paise": None,
        "tax_paise": None,
        "total_paise": subtotal if subtotal > 0 else None,
        "scope_of_work": scope_of_work,
        "deliverables": deliverables or [],
        "exclusions": exclusions or [],
        "supporting_evidence": supporting_evidence or [],
        "status": "DRAFT" if subtotal > 0 else "INCOMPLETE_INFORMATION",
    }