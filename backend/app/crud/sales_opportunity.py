"""Sales opportunity context CRUD (Week 4, SE-01, Command 019-R1).

Tenant-scoped CRUD for versioned internal sales opportunity context.
"""


from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.sales_opportunity import SalesOpportunityContext


class SalesOpportunityContextCRUD(CRUDBase[SalesOpportunityContext, dict, dict]):
    def get_by_candidate(
        self,
        db: Session,
        *,
        client_company_id: str,
        candidate_id: str,
    ) -> SalesOpportunityContext | None:
        return (
            db.query(SalesOpportunityContext)
            .filter(
                SalesOpportunityContext.client_company_id == client_company_id,
                SalesOpportunityContext.candidate_id == candidate_id,
            )
            .order_by(SalesOpportunityContext.created_at.desc())
            .first()
        )

    def get_by_id(
        self,
        db: Session,
        *,
        id: str,
        client_company_id: str,
    ) -> SalesOpportunityContext | None:
        return (
            db.query(SalesOpportunityContext)
            .filter(
                SalesOpportunityContext.id == id,
                SalesOpportunityContext.client_company_id == client_company_id,
            )
            .first()
        )

    def create_context(
        self,
        db: Session,
        *,
        client_company_id: str,
        candidate_id: str,
        research_job_id: str,
        crm_opportunity_reference: str | None = None,
        brief_schema_version: str = "1.0",
        research_priority: str | None = None,
        company_name: str,
        readiness_state: str = "RESEARCH_CONTEXT_AVAILABLE",
        authorization_level: str = "NOT_GRANTED",
        context_snapshot: str | None = None,
    ) -> SalesOpportunityContext:
        ctx = SalesOpportunityContext(
            client_company_id=client_company_id,
            candidate_id=candidate_id,
            research_job_id=research_job_id,
            crm_opportunity_reference=crm_opportunity_reference,
            brief_schema_version=brief_schema_version,
            research_priority=research_priority,
            company_name=company_name,
            readiness_state=readiness_state,
            authorization_level=authorization_level,
            context_snapshot=context_snapshot,
        )
        db.add(ctx)
        db.flush()
        db.refresh(ctx)
        return ctx

    def list_by_tenant(
        self,
        db: Session,
        *,
        client_company_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[SalesOpportunityContext]:
        return (
            db.query(SalesOpportunityContext)
            .filter(SalesOpportunityContext.client_company_id == client_company_id)
            .order_by(SalesOpportunityContext.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def update_readiness(
        self,
        db: Session,
        *,
        id: str,
        client_company_id: str,
        readiness_state: str,
    ) -> SalesOpportunityContext | None:
        ctx = self.get_by_id(db, id=id, client_company_id=client_company_id)
        if not ctx:
            return None
        ctx.readiness_state = readiness_state
        db.flush()
        db.refresh(ctx)
        return ctx

    def count_by_tenant(self, db: Session, *, client_company_id: str) -> int:
        return (
            db.query(SalesOpportunityContext)
            .filter(SalesOpportunityContext.client_company_id == client_company_id)
            .count()
        )


sales_opportunity_context = SalesOpportunityContextCRUD(SalesOpportunityContext)