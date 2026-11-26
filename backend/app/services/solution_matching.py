import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.solution_match import solution_match as sm_crud
from app.crud.client_product_service import client_product_service_catalog
from app.crud.customer_discovery import customer_discovery as cd_crud

SOLUTION_MATCHING_POLICY_VERSION = "1.0"


def _parse(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value


def match_solutions(
    db: Session,
    *,
    client_company_id: str,
    customer_discovery_id: str,
) -> List[Dict[str, Any]]:
    discovery = cd_crud.get_by_id(db, customer_discovery_id, client_company_id)
    if not discovery:
        return []

    bs = _parse(discovery.business_situation)
    bp = _parse(discovery.business_problems)
    rq = _parse(discovery.requirements)
    cc = _parse(discovery.commercial_context)

    bs = bs if isinstance(bs, dict) else {}
    bp = bp if isinstance(bp, dict) else {}
    rq = rq if isinstance(rq, dict) else {}
    cc = cc if isinstance(cc, dict) else {}

    mandatory_reqs = rq.get("mandatory_requirements", [])
    preferred_reqs = rq.get("preferred_requirements", [])
    excluded = rq.get("excluded_requirements", [])

    # Get approved products only
    products = client_product_service_catalog.list_by_tenant(
        db, client_company_id, approval_status="APPROVED", knowledge_lifecycle="APPROVED",
    )

    results = []
    for prod in products:
        features = _parse(prod.features)
        benefits = _parse(prod.approved_benefits)
        use_cases = _parse(prod.suitable_use_cases)
        eligibility = _parse(prod.eligibility_criteria)
        exclusions = _parse(prod.exclusions)
        limitations = _parse(prod.limitations)
        dependencies = _parse(prod.dependencies)

        features = features if isinstance(features, list) else []
        benefits = benefits if isinstance(benefits, list) else []
        use_cases = use_cases if isinstance(use_cases, list) else []
        eligibility = eligibility if isinstance(eligibility, list) else []
        exclusions = exclusions if isinstance(exclusions, list) else []
        limitations = limitations if isinstance(limitations, list) else []
        dependencies = dependencies if isinstance(dependencies, list) else []

        matched = []
        unmatched = []
        score = 0.0

        # Check mandatory requirements
        mandatory_met = True
        for req in mandatory_reqs:
            req_lower = str(req).lower()
            feature_match = any(req_lower in str(f).lower() for f in features)
            use_case_match = any(req_lower in str(u).lower() for u in use_cases)
            if feature_match or use_case_match:
                matched.append(req)
                score += 2.0
            else:
                unmatched.append(req)
                mandatory_met = False

        # Check preferred requirements
        for req in preferred_reqs:
            req_lower = str(req).lower()
            if any(req_lower in str(f).lower() for f in features) or any(req_lower in str(u).lower() for u in use_cases):
                matched.append(req)
                score += 1.0
            else:
                unmatched.append(req)

        # Check exclusions
        excluded_match = False
        for ex in excluded:
            ex_lower = str(ex).lower()
            if any(ex_lower in str(e).lower() for e in exclusions):
                excluded_match = True

        # Determine disposition
        if excluded_match:
            disposition = "NO_SUITABLE_SOLUTION"
        elif not mandatory_met and mandatory_reqs:
            disposition = "PARTIAL_MATCH"
        elif not mandatory_reqs and not preferred_reqs:
            disposition = "INSUFFICIENT_INFORMATION"
        elif score >= len(mandatory_reqs) * 2 + len(preferred_reqs):
            disposition = "STRONG_MATCH"
        elif score >= len(mandatory_reqs) * 2:
            disposition = "CONDITIONAL_MATCH"
        else:
            disposition = "PARTIAL_MATCH"

        # Check budget compatibility
        budget = cc.get("budget")
        if budget and prod.approved_pricing is not None:
            try:
                budget_val = float(budget)
                if prod.approved_pricing > budget_val:
                    disposition = "CONDITIONAL_MATCH" if disposition != "NO_SUITABLE_SOLUTION" else disposition
                    unmatched.append(f"Budget: price {prod.approved_pricing} exceeds budget {budget_val}")
            except (ValueError, TypeError):
                pass

        # Check missing info
        clarification = []
        if not budget:
            clarification.append("Customer budget not confirmed (UNKNOWN)")
        if not cc.get("decision_maker"):
            clarification.append("Decision-maker not identified (UNKNOWN)")

        # Build proposed benefit
        proposed_benefit = None
        if benefits:
            proposed_benefit = "; ".join(benefits[:3])

        result = {
            "product_service_catalog_id": prod.id,
            "product_name": prod.name,
            "product_version": prod.version,
            "disposition": disposition,
            "matched_requirements": matched,
            "unmatched_requirements": unmatched,
            "supporting_evidence": _parse(prod.supporting_evidence) if hasattr(prod, "supporting_evidence") else [],
            "proposed_benefit": proposed_benefit,
            "known_limitations": limitations,
            "unresolved_dependencies": dependencies,
            "clarification_questions": clarification,
            "human_approval_required": True,
            "match_score": score,
            "discovery_version": discovery.version,
            "matching_policy_version": SOLUTION_MATCHING_POLICY_VERSION,
        }
        results.append(result)

    # Sort by score descending, then name
    results.sort(key=lambda r: (-r["match_score"], r.get("product_name", "")))

    # If no products or all excluded
    if not results:
        results.append({
            "product_service_catalog_id": None,
            "product_name": None,
            "product_version": None,
            "disposition": "NO_SUITABLE_SOLUTION",
            "matched_requirements": [],
            "unmatched_requirements": mandatory_reqs + preferred_reqs,
            "supporting_evidence": [],
            "proposed_benefit": None,
            "known_limitations": [],
            "unresolved_dependencies": [],
            "clarification_questions": ["No approved products available for matching."],
            "human_approval_required": True,
            "match_score": 0.0,
            "discovery_version": discovery.version,
            "matching_policy_version": SOLUTION_MATCHING_POLICY_VERSION,
        })

    return results


def _record_to_read_dict(record: Any) -> Dict[str, Any]:
    return {
        "id": record.id,
        "client_company_id": record.client_company_id,
        "customer_discovery_id": record.customer_discovery_id,
        "sales_opportunity_context_id": record.sales_opportunity_context_id,
        "sales_preparation_session_id": record.sales_preparation_session_id,
        "product_service_catalog_id": record.product_service_catalog_id,
        "disposition": record.disposition,
        "matched_requirements": _parse(record.matched_requirements),
        "unmatched_requirements": _parse(record.unmatched_requirements),
        "supporting_evidence": _parse(record.supporting_evidence),
        "proposed_benefit": record.proposed_benefit,
        "known_limitations": _parse(record.known_limitations),
        "unresolved_dependencies": _parse(record.unresolved_dependencies),
        "clarification_questions": _parse(record.clarification_questions),
        "human_approval_required": record.human_approval_required,
        "match_score": record.match_score,
        "is_stale": record.is_stale,
        "stale_reason": record.stale_reason,
        "product_version": record.product_version,
        "discovery_version": record.discovery_version,
        "matching_policy_version": record.matching_policy_version,
        "audit_history": _parse(record.audit_history),
        "version_history": _parse(record.version_history),
        "is_active": record.is_active,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }