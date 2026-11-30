from sqlalchemy import Column, Integer, String, Text

from app.models.base import Base


class CustomerMemory(Base):
    __tablename__ = "customer_memory"

    id = Column(String, primary_key=True)
    client_company_id = Column(String, nullable=False, index=True)
    customer_id = Column(String, nullable=False, index=True)
    contact_id = Column(String, nullable=True)
    opportunity_id = Column(String, nullable=True)
    memory_category = Column(String, nullable=False)
    memory_content = Column(Text, nullable=False)
    source_type = Column(String, nullable=False)
    source_record_id = Column(String, nullable=True)
    supporting_evidence = Column(Text, nullable=True)
    verification_status = Column(String, nullable=False, default="HYPOTHESIS")
    created_at = Column(String, nullable=False)
    last_verified_at = Column(String, nullable=True)
    validity_expires_at = Column(String, nullable=True)
    revision_history = Column(Text, nullable=True)
    superseded_by = Column(String, nullable=True)
    is_archived = Column(Integer, nullable=False, default=0)
