from typing import Any

PROPOSAL_POLICY_VERSION = "1.0"


def generate_proposal_draft(
    *,
    title: str,
    line_items: list[dict[str, Any]],
    scope_of_work: str | None = None,
    deliverables: list[str] | None = None,
    exclusions: list[str] | None = None,
    supporting_evidence: list[str] | None = None,
) -> dict[str, Any]:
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
        "total_paise": None,
        "scope_of_work": scope_of_work,
        "deliverables": deliverables or [],
        "exclusions": exclusions or [],
        "supporting_evidence": supporting_evidence or [],
        "status": "DRAFT" if subtotal > 0 else "INCOMPLETE_INFORMATION",
    }