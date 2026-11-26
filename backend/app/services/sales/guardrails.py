"""Sales commercial guardrails (Week 4, SE-01, Command 019-R1).

Internal contract for future sales policies: approved products/services,
approved claims, pricing availability, discount authority, commercial
exclusions, required human approvals. Missing pricing remains UNKNOWN.
No invented quotations or discounts. No payment or contract execution.
"""

from typing import List

SALES_COMMERCIAL_GUARDRAILS_POLICY_VERSION = "1.0"


def get_default_guardrails() -> dict:
    """Return the default sales commercial guardrails.

    All fields default to empty/UNKNOWN/NOT_AUTHORIZED — no invented
    pricing, discounts, or commercial commitments.
    """
    return {
        "approved_products_services": [],
        "approved_claims": [],
        "pricing_available": False,
        "discount_authority": "NONE",
        "commercial_exclusions": [],
        "required_human_approvals": [
            "pricing_quotation",
            "discount_application",
            "contract_terms",
            "outreach_authorization",
        ],
        "pricing_unknown": True,
        "no_invented_quotations": True,
        "no_invented_discounts": True,
        "no_payment_execution": True,
        "no_contract_execution": True,
        "policy_version": SALES_COMMERCIAL_GUARDRAILS_POLICY_VERSION,
        "note": (
            "Sales commercial guardrails — internal contract for future sales "
            "policies. All pricing, discounts, and commercial commitments are "
            "UNKNOWN until explicitly approved. No payment or contract execution. "
            "Full product intelligence belongs to the next authorized module (SE-02)."
        ),
    }