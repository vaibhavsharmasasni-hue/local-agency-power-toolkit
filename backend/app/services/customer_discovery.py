import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.crud.customer_discovery import customer_discovery as cd_crud
from app.schemas.customer_discovery import (
    DiscoveryQuestionResult,
    DISCOVERY_READINESS_STATES,
)

CUSTOMER_DISCOVERY_POLICY_VERSION = "1.0"

SPIN_FRAMEWORK = "SPIN"
BANT_FRAMEWORK = "BANT"


def _parse(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value


def generate_discovery_questions(
    *,
    business_situation: Optional[Dict] = None,
    business_problems: Optional[Dict] = None,
    requirements: Optional[Dict] = None,
    commercial_context: Optional[Dict] = None,
    opportunity_context: Optional[Dict] = None,
) -> DiscoveryQuestionResult:
    bs = business_situation or {}
    bp = business_problems or {}
    rq = requirements or {}
    cc = commercial_context or {}
    oc = opportunity_context or {}

    questions = []
    spin_questions = []
    bant_questions = []
    missing_info = []

    # SPIN: Situation
    if not bs.get("current_operations"):
        q = {"framework": "SPIN", "type": "Situation", "question": "Can you describe your current business operations and processes?", "provenance": "UNKNOWN"}
        spin_questions.append(q)
        questions.append(q)
        missing_info.append("Current business operations not captured")

    if not bs.get("existing_arrangements"):
        q = {"framework": "SPIN", "type": "Situation", "question": "What products or services do you currently use for this need?", "provenance": "UNKNOWN"}
        spin_questions.append(q)
        questions.append(q)
        missing_info.append("Existing product/service arrangements unknown")

    # SPIN: Problem
    if not bp.get("pain_points"):
        q = {"framework": "SPIN", "type": "Problem", "question": "What are the main challenges or pain points you are experiencing?", "provenance": "UNKNOWN"}
        spin_questions.append(q)
        questions.append(q)
        missing_info.append("Pain points not identified")

    if not bp.get("business_consequences"):
        q = {"framework": "SPIN", "type": "Implication", "question": "What business impact do these challenges have on your operations?", "provenance": "UNKNOWN"}
        spin_questions.append(q)
        questions.append(q)
        missing_info.append("Business consequences not documented")

    # SPIN: Need-payoff
    if not rq.get("mandatory_requirements"):
        q = {"framework": "SPIN", "type": "Need-payoff", "question": "What are the must-have requirements for a solution?", "provenance": "UNKNOWN"}
        spin_questions.append(q)
        questions.append(q)
        missing_info.append("Mandatory requirements not defined")

    # BANT: Budget
    if not cc.get("budget"):
        q = {"framework": "BANT", "type": "Budget", "question": "What is your allocated budget for this initiative?", "provenance": "UNKNOWN"}
        bant_questions.append(q)
        questions.append(q)
        missing_info.append("Budget remains UNKNOWN")

    # BANT: Authority
    if not cc.get("decision_maker"):
        q = {"framework": "BANT", "type": "Authority", "question": "Who is the decision-maker for this purchase?", "provenance": "UNKNOWN"}
        bant_questions.append(q)
        questions.append(q)
        missing_info.append("Decision-maker remains UNKNOWN")

    # BANT: Need
    if not rq.get("preferred_requirements"):
        q = {"framework": "BANT", "type": "Need", "question": "What additional features or capabilities would be preferred?", "provenance": "UNKNOWN"}
        bant_questions.append(q)
        questions.append(q)
        missing_info.append("Preferred requirements not captured")

    # BANT: Timeline
    if not cc.get("timeline"):
        q = {"framework": "BANT", "type": "Timeline", "question": "What is your expected timeline for implementation?", "provenance": "UNKNOWN"}
        bant_questions.append(q)
        questions.append(q)
        missing_info.append("Purchase timeline not specified")

    # Avoid duplicates
    seen = set()
    unique_questions = []
    for q in questions:
        key = q["question"]
        if key not in seen:
            seen.add(key)
            unique_questions.append(q)
    questions = unique_questions

    return DiscoveryQuestionResult(
        questions=questions,
        spin_questions=spin_questions,
        bant_questions=bant_questions,
        missing_info=missing_info,
    )


def determine_discovery_readiness(
    *,
    business_situation: Optional[Dict] = None,
    business_problems: Optional[Dict] = None,
    requirements: Optional[Dict] = None,
    commercial_context: Optional[Dict] = None,
    opportunity_context: Optional[Dict] = None,
) -> str:
    bs = business_situation or {}
    bp = business_problems or {}
    rq = requirements or {}
    cc = commercial_context or {}

    # Check if discovery has started
    has_any = any([bs, bp, rq, cc])
    if not has_any:
        return "DISCOVERY_NOT_STARTED"

    # Check for conflicts
    conflicts = []
    if rq.get("mandatory_requirements") and rq.get("excluded_requirements"):
        conflicts.append("mandatory vs excluded")
    if conflicts:
        return "CONFLICT_REQUIRES_REVIEW"

    # Check mandatory fields
    has_situation = bool(bs.get("current_operations") or bs.get("company_requirements"))
    has_problems = bool(bp.get("pain_points") or bp.get("business_needs"))
    has_requirements = bool(rq.get("mandatory_requirements"))
    has_commercial = bool(cc.get("budget") or cc.get("decision_maker") or cc.get("timeline"))

    if not (has_situation and has_problems and has_requirements):
        return "INSUFFICIENT_INFORMATION"

    # Check if opportunity is restricted
    if opportunity_context:
        if opportunity_context.get("readiness_state") in ("SOURCE_RESTRICTED", "EXCLUDED"):
            return "NOT_APPLICABLE"

    # If all key fields present
    if has_situation and has_problems and has_requirements and has_commercial:
        return "READY_FOR_SOLUTION_MATCHING"

    return "DISCOVERY_IN_PROGRESS"


def _record_to_read_dict(record: Any) -> Dict[str, Any]:
    return {
        "id": record.id,
        "client_company_id": record.client_company_id,
        "sales_opportunity_context_id": record.sales_opportunity_context_id,
        "sales_preparation_session_id": record.sales_preparation_session_id,
        "research_candidate_id": record.research_candidate_id,
        "business_situation": _parse(record.business_situation),
        "business_problems": _parse(record.business_problems),
        "requirements": _parse(record.requirements),
        "commercial_context": _parse(record.commercial_context),
        "discovery_questions": _parse(record.discovery_questions),
        "evidence_provenance": _parse(record.evidence_provenance),
        "discovery_readiness": record.discovery_readiness,
        "version": record.version,
        "version_history": _parse(record.version_history),
        "audit_history": _parse(record.audit_history),
        "is_active": record.is_active,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }