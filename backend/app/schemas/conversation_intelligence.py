from typing import Any

from pydantic import BaseModel, ConfigDict, Field

CONVERSATION_STATUSES = ["ACTIVE", "PAUSED", "COMPLETED", "TERMINATED"]
CONVERSATION_TURN_TYPES = ["MESSAGE", "QUESTION", "CLARIFICATION", "OBJECTION", "REFUSAL", "ESCALATION"]
CONVERSATION_PROVENANCE = ["CUSTOMER_STATED", "CUSTOMER_CONFIRMED", "RESEARCH_HYPOTHESIS", "APPROVED_PRODUCT_FACT", "CONFLICTING_INFORMATION", "UNKNOWN"]


class ConversationSessionCreate(BaseModel):
    sales_opportunity_context_id: str | None = None
    sales_preparation_session_id: str | None = None
    customer_discovery_id: str | None = None
    conversation_policy_version: str = "1.0"
    approved_knowledge_version: str | None = None
    discovery_version: int | None = None


class ConversationSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    sales_opportunity_context_id: str | None = None
    sales_preparation_session_id: str | None = None
    customer_discovery_id: str | None = None
    status: str = "ACTIVE"
    conversation_policy_version: str = "1.0"
    approved_knowledge_version: str | None = None
    discovery_version: int | None = None
    audit_history: list[Any] = Field(default_factory=list)
    version_history: list[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class ConversationTurnCreate(BaseModel):
    conversation_session_id: str
    speaker: str
    role: str
    content: str
    provenance: str = "CUSTOMER_STATED"
    turn_type: str = "MESSAGE"
    evidence_refs: list[Any] = Field(default_factory=list)


class ConversationTurnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    conversation_session_id: str
    turn_number: int
    speaker: str
    role: str
    content: str
    provenance: str = "CUSTOMER_STATED"
    turn_type: str = "MESSAGE"
    evidence_refs: list[Any] = Field(default_factory=list)
    created_at: str | None = None


class ConversationResponseProposal(BaseModel):
    proposed_response: str
    clarification_questions: list[str] = Field(default_factory=list)
    abstention_reason: str | None = None
    evidence_refs: list[str] = Field(default_factory=list)
    next_step: str | None = None


class PaginatedConversationSession(BaseModel):
    items: list[ConversationSessionRead]
    total: int
    limit: int
    offset: int