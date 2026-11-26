import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.client_product_service import client_product_service_catalog
from app.schemas.product_service_intelligence import (
    ProductKnowledgeRetrievalResult,
    ClientProductServiceRead,
)

PRODUCT_SERVICE_POLICY_VERSION = "1.0"

PRODUCT_SERVICE_APPROVAL_STATES = ["DRAFT", "REVIEW_REQUIRED", "APPROVED", "ARCHIVED"]
PRODUCT_SERVICE_LIFECYCLE_STATES = ["DRAFT", "REVIEW_REQUIRED", "APPROVED", "ARCHIVED"]

COMMERCIAL_FIELDS_UNKNOWN = {
    "approved_pricing": None,
    "pricing_model": None,
    "payment_terms": None,
    "cancellation_terms": None,
    "tax_information": None,
    "discount_authority": None,
    "minimum_commitment": None,
}


def _parse_json_field(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value


def _record_to_read_dict(record: Any) -> Dict[str, Any]:
    def _parse(value):
        if isinstance(value, str):
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return value
        return value
    return {
        "id": record.id,
        "client_company_id": record.client_company_id,
        "name": record.name,
        "category": record.category,
        "description": record.description,
        "version": record.version,
        "features": _parse(record.features),
        "approved_benefits": _parse(record.approved_benefits),
        "target_customers": _parse(record.target_customers),
        "suitable_use_cases": _parse(record.suitable_use_cases),
        "eligibility_criteria": _parse(record.eligibility_criteria),
        "deliverables": _parse(record.deliverables),
        "exclusions": _parse(record.exclusions),
        "limitations": _parse(record.limitations),
        "dependencies": _parse(record.dependencies),
        "approved_differentiators": _parse(record.approved_differentiators),
        "approved_faqs": _parse(record.approved_faqs),
        "supporting_evidence": _parse(record.supporting_evidence),
        "approval_status": record.approval_status,
        "approved_pricing": record.approved_pricing,
        "currency": record.currency,
        "pricing_model": record.pricing_model,
        "pricing_conditions": _parse(record.pricing_conditions),
        "package_inclusions": _parse(record.package_inclusions),
        "package_exclusions": _parse(record.package_exclusions),
        "minimum_commitment": record.minimum_commitment,
        "payment_terms": record.payment_terms,
        "cancellation_terms": record.cancellation_terms,
        "tax_information": record.tax_information,
        "discount_authority": record.discount_authority,
        "escalation_rules": _parse(record.escalation_rules),
        "knowledge_lifecycle": record.knowledge_lifecycle,
        "approved_by": record.approved_by,
        "approved_at": record.approved_at,
        "approval_history": _parse(record.approval_history),
        "version_history": _parse(record.version_history),
        "audit_history": _parse(record.audit_history),
        "is_active": record.is_active,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value


def build_product_knowledge_record(
    *,
    name: str,
    category: str,
    description: str,
    version: str = "1.0",
    features: Optional[List[str]] = None,
    approved_benefits: Optional[List[str]] = None,
    target_customers: Optional[List[str]] = None,
    suitable_use_cases: Optional[List[str]] = None,
    eligibility_criteria: Optional[List[str]] = None,
    deliverables: Optional[List[str]] = None,
    exclusions: Optional[List[str]] = None,
    limitations: Optional[List[str]] = None,
    dependencies: Optional[List[str]] = None,
    approved_differentiators: Optional[List[str]] = None,
    approved_faqs: Optional[List[Any]] = None,
    supporting_evidence: Optional[List[str]] = None,
    approved_pricing: Optional[float] = None,
    currency: str = "USD",
    pricing_model: Optional[str] = None,
    pricing_conditions: Optional[List[str]] = None,
    package_inclusions: Optional[List[str]] = None,
    package_exclusions: Optional[List[str]] = None,
    minimum_commitment: Optional[str] = None,
    payment_terms: Optional[str] = None,
    cancellation_terms: Optional[str] = None,
    tax_information: Optional[str] = None,
    discount_authority: Optional[str] = None,
    escalation_rules: Optional[List[str]] = None,
) -> Dict[str, Any]:
    return {
        "name": name,
        "category": category,
        "description": description,
        "version": version,
        "features": features or [],
        "approved_benefits": approved_benefits or [],
        "target_customers": target_customers or [],
        "suitable_use_cases": suitable_use_cases or [],
        "eligibility_criteria": eligibility_criteria or [],
        "deliverables": deliverables or [],
        "exclusions": exclusions or [],
        "limitations": limitations or [],
        "dependencies": dependencies or [],
        "approved_differentiators": approved_differentiators or [],
        "approved_faqs": approved_faqs or [],
        "supporting_evidence": supporting_evidence or [],
        "approved_pricing": approved_pricing,
        "currency": currency,
        "pricing_model": pricing_model,
        "pricing_conditions": pricing_conditions or [],
        "package_inclusions": package_inclusions or [],
        "package_exclusions": package_exclusions or [],
        "minimum_commitment": minimum_commitment,
        "payment_terms": payment_terms,
        "cancellation_terms": cancellation_terms,
        "tax_information": tax_information,
        "discount_authority": discount_authority,
        "escalation_rules": escalation_rules or [],
    }


def determine_approval_status(record: Any) -> str:
    return getattr(record, "approval_status", "DRAFT")


def is_approved_and_active(record: Any) -> bool:
    status = getattr(record, "approval_status", None)
    lifecycle = getattr(record, "knowledge_lifecycle", None)
    is_active = getattr(record, "is_active", True)
    return status == "APPROVED" and lifecycle == "APPROVED" and bool(is_active)


def retrieve_product_knowledge(
    db: Session,
    *,
    client_company_id: str,
    opportunity_context: Optional[Dict[str, Any]] = None,
    candidate_id: Optional[str] = None,
) -> ProductKnowledgeRetrievalResult:
    records = client_product_service_catalog.list_by_tenant(
        db, client_company_id, approval_status="APPROVED", knowledge_lifecycle="APPROVED",
    )

    relevant_products = []
    approved_claims = []
    evidence_backed_claims = []
    missing_information = []
    conflicting_evidence = []
    clarification_questions = []
    commercial_restrictions = []
    compatibility = {}
    abstention_reason = None

    if not records:
        abstention_reason = "No approved product/service knowledge available for this tenant."
        missing_information.append("No approved product or service catalog entries exist.")
        return ProductKnowledgeRetrievalResult(
            relevant_products=[],
            approved_claims=[],
            evidence_backed_claims=[],
            compatibility={},
            missing_information=missing_information,
            conflicting_evidence=[],
            clarification_questions=["What products or services does the client offer?"],
            commercial_restrictions=["No approved knowledge available for sales preparation."],
            human_approval_required=True,
            abstention_reason=abstention_reason,
        )

    # Build opportunity context for compatibility
    opp_company = ""
    opp_industry = ""
    if opportunity_context:
        opp_company = opportunity_context.get("company_name", "")
        opp_industry = opportunity_context.get("industry", "")

    for rec in records:
        # Parse JSON fields
        features = _parse_json_field(rec.features) if hasattr(rec, "features") else []
        benefits = _parse_json_field(rec.approved_benefits) if hasattr(rec, "approved_benefits") else []
        target_cust = _parse_json_field(rec.target_customers) if hasattr(rec, "target_customers") else []
        use_cases = _parse_json_field(rec.suitable_use_cases) if hasattr(rec, "suitable_use_cases") else []
        evidence = _parse_json_field(rec.supporting_evidence) if hasattr(rec, "supporting_evidence") else []

        # Only include approved, active records
        if not is_approved_and_active(rec):
            continue

        relevant_products.append(ClientProductServiceRead(**_record_to_read_dict(rec)))

        # Build approved claims from features/benefits
        for f in (features if isinstance(features, list) else []):
            approved_claims.append(f"Product '{rec.name}': {f}")
        for b in (benefits if isinstance(benefits, list) else []):
            approved_claims.append(f"Product '{rec.name}' benefit: {b}")

        # Evidence-backed claims
        for ev in (evidence if isinstance(evidence, list) else []):
            evidence_backed_claims.append({
                "product_name": rec.name,
                "claim": ev,
                "evidence_ref": ev,
                "status": "approved_fact",
            })

        # Commercial restrictions
        if rec.approved_pricing is None:
            commercial_restrictions.append(f"Product '{rec.name}': pricing is UNKNOWN (not approved).")
            missing_information.append(f"Approved pricing for '{rec.name}' is not available.")
        if not rec.pricing_model:
            missing_information.append(f"Pricing model for '{rec.name}' is not specified.")
        if not rec.payment_terms:
            missing_information.append(f"Payment terms for '{rec.name}' are not specified.")
        if not rec.tax_information:
            missing_information.append(f"Tax information for '{rec.name}' is not provided (remains UNKNOWN).")

        # Compatibility check
        compatibility[rec.name] = {
            "target_customers": target_cust,
            "suitable_use_cases": use_cases,
            "eligibility_criteria": _parse_json_field(rec.eligibility_criteria) if hasattr(rec, "eligibility_criteria") else [],
            "limitations": _parse_json_field(rec.limitations) if hasattr(rec, "limitations") else [],
            "exclusions": _parse_json_field(rec.exclusions) if hasattr(rec, "exclusions") else [],
        }

    # Check for conflicting evidence (same product, different claims)
    product_names = [r.name for r in relevant_products]
    if len(product_names) != len(set(product_names)):
        conflicting_evidence.append("Duplicate product names detected in catalog.")

    # Clarification questions
    if missing_information:
        clarification_questions.append("Can you provide the missing commercial information (pricing, payment terms, tax)?")
    if not approved_claims:
        clarification_questions.append("What are the key features and benefits of the offered products?")

    return ProductKnowledgeRetrievalResult(
        relevant_products=relevant_products,
        approved_claims=approved_claims,
        evidence_backed_claims=evidence_backed_claims,
        compatibility=compatibility,
        missing_information=missing_information,
        conflicting_evidence=conflicting_evidence,
        clarification_questions=clarification_questions,
        commercial_restrictions=commercial_restrictions,
        human_approval_required=True,
        abstention_reason=None,
    )