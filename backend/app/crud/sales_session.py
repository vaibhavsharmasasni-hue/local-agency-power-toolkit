"""Sales preparation session CRUD (Week 4, SE-01, Command 019-R1).

Tenant-scoped CRUD for local internal sales preparation sessions.
"""

from typing import Optional, List

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.sales_session import SalesPreparationSession


class SalesPreparationSessionCRUD(CRUDBase[SalesPreparationSession, dict, dict]):
    def get_by_id(
        self,
        db: Session,
        *,
        id: str,
        client_company_id: str,
    ) -> Optional[SalesPreparationSession]:
        return (
            db.query(SalesPreparationSession)
            .filter(
                SalesPreparationSession.id == id,
                SalesPreparationSession.client_company_id == client_company_id,
            )
            .first()
        )

    def get_by_context(
        self,
        db: Session,
        *,
        client_company_id: str,
        sales_opportunity_context_id: str,
    ) -> Optional[SalesPreparationSession]:
        return (
            db.query(SalesPreparationSession)
            .filter(
                SalesPreparationSession.client_company_id == client_company_id,
                SalesPreparationSession.sales_opportunity_context_id == sales_opportunity_context_id,
            )
            .order_by(SalesPreparationSession.created_at.desc())
            .first()
        )

    def create_session(
        self,
        db: Session,
        *,
        client_company_id: str,
        candidate_id: str,
        research_job_id: str,
        sales_opportunity_context_id: str,
        session_state: str = "CREATED",
        sales_policy_version: str = "1.0",
    ) -> SalesPreparationSession:
        session = SalesPreparationSession(
            client_company_id=client_company_id,
            candidate_id=candidate_id,
            research_job_id=research_job_id,
            sales_opportunity_context_id=sales_opportunity_context_id,
            session_state=session_state,
            sales_policy_version=sales_policy_version,
        )
        db.add(session)
        db.flush()
        db.refresh(session)
        return session

    def list_by_tenant(
        self,
        db: Session,
        *,
        client_company_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[SalesPreparationSession]:
        return (
            db.query(SalesPreparationSession)
            .filter(SalesPreparationSession.client_company_id == client_company_id)
            .order_by(SalesPreparationSession.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def update_state(
        self,
        db: Session,
        *,
        id: str,
        client_company_id: str,
        session_state: str,
    ) -> Optional[SalesPreparationSession]:
        session = self.get_by_id(db, id=id, client_company_id=client_company_id)
        if not session:
            return None
        session.session_state = session_state
        db.flush()
        db.refresh(session)
        return session

    def count_by_tenant(self, db: Session, *, client_company_id: str) -> int:
        return (
            db.query(SalesPreparationSession)
            .filter(SalesPreparationSession.client_company_id == client_company_id)
            .count()
        )


sales_preparation_session = SalesPreparationSessionCRUD(SalesPreparationSession)