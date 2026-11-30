from sqlalchemy import Column, Integer, String, Text

from app.models.base import Base


class EscalationRecord(Base):
    __tablename__ = "escalation_record"

    id = Column(String, primary_key=True)
    client_company_id = Column(String, nullable=False, index=True)
    customer_id = Column(String, nullable=True)
    opportunity_id = Column(String, nullable=True)
    originating_workflow = Column(String, nullable=False)
    escalation_category = Column(String, nullable=False)
    priority = Column(String, nullable=False, default="MEDIUM")
    reason = Column(Text, nullable=False)
    supporting_evidence = Column(Text, nullable=True)
    blocking_conditions = Column(Text, nullable=True)
    requested_action = Column(String, nullable=False)
    required_permission = Column(String, nullable=False)
    assigned_reviewer = Column(String, nullable=True)
    status = Column(String, nullable=False, default="OPEN")
    created_at = Column(String, nullable=False)
    resolved_at = Column(String, nullable=True)
    resolution_history = Column(Text, nullable=True)
    is_archived = Column(Integer, nullable=False, default=0)
