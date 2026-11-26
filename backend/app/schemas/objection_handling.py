from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


OBJECTION_CATEGORIES = [
    "PRICE", "BUDGET", "TRUST", "EXISTING_VENDOR", "COMPETITOR",
    "PRODUCT_FIT", "IMPLEMENTATION", "TIMING", "DECISION_AUTHORITY",
    "ROI_UNCERTAINTY", "SECURITY_PRIVACY", "CONTRACT_TERMS",
    "MULTIPLE_OBJECTIONS", "UNKNOWN",
]

OBJECTION_STATUSES = [
    "DETECTED", "CLARIFICATION_REQUIRED", "RESPONSE_PROPOSED",
    "HUMAN_REVIEW_REQUIRED", "CUSTOMER_CONFIRMED_RESOLVED",
    "UNRESOLVED", "CONVERSATION_TERMINATED",
]


class ObjectionRecordCreate(BaseModel):
    conversation_session_id: Optional[str] = None
    conversation_turn_id: Optional[str] = None
    category: str = "UNKNOWN"
    customer_statement: str
    classification_basis: Optional[str] = None
    supporting_evidence: List[Any] = Field(default_factory=list)
    response_proposal: Optional[str] = None
    clarification_question: Optional[str] = None
    known_limitations: List[Any] = Field(default_factory=list)
    recommended_action: Optional[str] = None
    status: str = "DETECTED"
    knowledge_version: Optional[str] = None
    discovery_version: Optional[int] = None


class ObjectionRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    conversation_session_id: Optional[str] = None
    conversation_turn_id: Optional[str] = None
    category: str
    customer_statement: str
    classification_basis: Optional[str] = None
    supporting_evidence: List[Any] = Field(default_factory=list)
    response_proposal: Optional[str] = None
    clarification_question: Optional[str] = None
    known_limitations: List[Any] = Field(default_factory=list)
    recommended_action: Optional[str] = None
    status: str
    resolution_confirmed_by: Optional[str] = None
    resolution_confirmed_at: Optional[str] = None
    knowledge_version: Optional[str] = None
    discovery_version: Optional[int] = None
    audit_history: List[Any] = Field(default_factory=list)
    version_history: List[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ObjectionRecordUpdate(BaseModel):
    status: Optional[str] = None
    response_proposal: Optional[str] = None
    clarification_question: Optional[str] = None
    recommended_action: Optional[str] = None


class PaginatedObjectionRecord(BaseModel):
    items: List[ObjectionRecordRead]
    total: int
    limit: int
    offset: int