from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


CONVERSATION_STATUSES = ["ACTIVE", "PAUSED", "COMPLETED", "TERMINATED"]
CONVERSATION_TURN_TYPES = ["MESSAGE", "QUESTION", "CLARIFICATION", "OBJECTION", "REFUSAL", "ESCALATION"]
CONVERSATION_PROVENANCE = ["CUSTOMER_STATED", "CUSTOMER_CONFIRMED", "RESEARCH_HYPOTHESIS", "APPROVED_PRODUCT_FACT", "CONFLICTING_INFORMATION", "UNKNOWN"]


class ConversationSessionCreate(BaseModel):
    sales_opportunity_context_id: Optional[str] = None
    sales_preparation_session_id: Optional[str] = None
    customer_discovery_id: Optional[str] = None
    conversation_policy_version: str = "1.0"
    approved_knowledge_version: Optional[str] = None
    discovery_version: Optional[int] = None


class ConversationSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_company_id: str
    sales_opportunity_context_id: Optional[str] = None
    sales_preparation_session_id: Optional[str] = None
    customer_discovery_id: Optional[str] = None
    status: str = "ACTIVE"
    conversation_policy_version: str = "1.0"
    approved_knowledge_version: Optional[str] = None
    discovery_version: Optional[int] = None
    audit_history: List[Any] = Field(default_factory=list)
    version_history: List[Any] = Field(default_factory=list)
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ConversationTurnCreate(BaseModel):
    conversation_session_id: str
    speaker: str
    role: str
    content: str
    provenance: str = "CUSTOMER_STATED"
    turn_type: str = "MESSAGE"
    evidence_refs: List[Any] = Field(default_factory=list)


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
    evidence_refs: List[Any] = Field(default_factory=list)
    created_at: Optional[str] = None


class ConversationResponseProposal(BaseModel):
    proposed_response: str
    clarification_questions: List[str] = Field(default_factory=list)
    abstention_reason: Optional[str] = None
    evidence_refs: List[str] = Field(default_factory=list)
    next_step: Optional[str] = None


class PaginatedConversationSession(BaseModel):
    items: List[ConversationSessionRead]
    total: int
    limit: int
    offset: int