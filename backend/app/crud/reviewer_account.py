"""Reviewer account CRUD (Command 018-R8).

Tenant-scoped. Password hashing is handled by the service layer; this CRUD
stores only the bcrypt hash.
"""

from typing import Optional

from sqlalchemy.orm import Session

from app.crud.base import CRUDBase
from app.models.reviewer_account import ReviewerAccount


class ReviewerAccountCRUD(CRUDBase[ReviewerAccount, dict, dict]):
    def get_by_username(
        self, db: Session, *, client_company_id: str, username: str
    ) -> Optional[ReviewerAccount]:
        return (
            db.query(ReviewerAccount)
            .filter(
                ReviewerAccount.client_company_id == client_company_id,
                ReviewerAccount.username == username,
            )
            .first()
        )

    def create_account(
        self,
        db: Session,
        *,
        client_company_id: str,
        username: str,
        password_hash: str,
        role: str = "reviewer",
    ) -> ReviewerAccount:
        acct = ReviewerAccount(
            client_company_id=client_company_id,
            username=username,
            password_hash=password_hash,
            role=role,
            is_active=True,
        )
        db.add(acct)
        db.flush()
        db.refresh(acct)
        return acct


reviewer_account = ReviewerAccountCRUD(ReviewerAccount)