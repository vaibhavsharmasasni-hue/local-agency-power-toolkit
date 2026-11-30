from sqlalchemy import Column, Integer, String, Text

from app.models.base import Base


class SalesProgression(Base):
    __tablename__ = "sales_progression"

    id = Column(String, primary_key=True)
    client_company_id = Column(String, nullable=False, index=True)
    opportunity_id = Column(String, nullable=False, index=True)
    current_stage = Column(String, nullable=False)
    previous_stage = Column(String, nullable=True)
    transition_reason = Column(Text, nullable=True)
    supporting_evidence = Column(Text, nullable=True)
    blocking_conditions = Column(Text, nullable=True)
    readiness_status = Column(String, nullable=True)
    recommended_action = Column(Text, nullable=True)
    authorized_by = Column(String, nullable=True)
    created_at = Column(String, nullable=False)
    is_archived = Column(Integer, nullable=False, default=0)
