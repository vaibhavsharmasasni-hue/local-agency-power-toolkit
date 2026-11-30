from typing import Any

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
    conversation_session_id: str | None = None
    conversation_turn_id: str | None = None
    category: str = "UNKNOWN"
    customer_statement: str
    classification_basis: str | None = None
    supporting_evidence: list[Any] = Field(default_factory=list)
    response_proposal: str | None = None
    clarification_question: str | None = None
    known_limitations: list[Any] = Field(default_factory=list)
    recommended_action: str | None = None
    status: str = "DETECTED"
    knowledge_version: str | None = None
    discovery_version: int | None = None


class ObjectionRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    conversation_session_id: str | None = None
    conversation_turn_id: str | None = None
    category: str
    customer_statement: str
    classification_basis: str | None = None
    supporting_evidence: list[Any] = Field(default_factory=list)
    response_proposal: str | None = None
    clarification_question: str | None = None
    known_limitations: list[Any] = Field(default_factory=list)
    recommended_action: str | None = None
    status: str
    resolution_confirmed_by: str | None = None
    resolution_confirmed_at: str | None = None
    knowledge_version: str | None = None
    discovery_version: int | None = None
    audit_history: list[Any] = Field(default_factory=list)
    version_history: list[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class ObjectionRecordUpdate(BaseModel):
    status: str | None = None
    response_proposal: str | None = None
    clarification_question: str | None = None
    recommended_action: str | None = None


class PaginatedObjectionRecord(BaseModel):
    items: list[ObjectionRecordRead]
    total: int
    limit: int
    offset: int