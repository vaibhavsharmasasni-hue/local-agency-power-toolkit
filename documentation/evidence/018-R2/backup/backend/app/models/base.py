"""Common model columns shared by all CRM entities."""

import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional
from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""


# Server-generated UUID primary key.
UUIDPk = Annotated[
    str,
    mapped_column(
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        server_default=func.gen_random_uuid() if False else None,
        comment="Server-generated UUID primary key",
    ),
]

# UTC timestamp with automatic update on row change.
UtcTimestamp = Annotated[
    datetime,
    mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Row creation/update timestamp in UTC",
    ),
]

CreatedUtc = Annotated[
    datetime,
    mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Row creation timestamp in UTC",
    ),
]

UpdatedUtc = Annotated[
    datetime,
    mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Row last-update timestamp in UTC",
    ),
]
