"""Cleanup services for data retention and archival."""

from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.call import CallRecording
from app.models.scheduler import ScheduledCallJob


async def cleanup_audit_logs(
    session: AsyncSession,
    tenant_id: str,
    retention_days: int = 90,
    batch_size: int = 1000,
) -> int:
    """
    Clean up audit logs older than retention_days.
    Returns number of deleted logs.
    """
    cutoff = datetime.now() - timedelta(days=retention_days)

    # Get IDs to delete in batches
    stmt = select(AuditLog.id).where(
        AuditLog.timestamp < cutoff
    ).limit(batch_size)

    result = await session.execute(stmt)
    ids_to_delete = [row[0] for row in result.fetchall()]

    if not ids_to_delete:
        return 0

    # Delete in batch
    delete_stmt = delete(AuditLog).where(AuditLog.id.in_(ids_to_delete))
    await session.execute(delete_stmt)
    await session.commit()

    return len(ids_to_delete)


async def cleanup_recordings(
    session: AsyncSession,
    tenant_id: str,
    retention_days: int = 365,
    storage_path: Optional[str] = None,
) -> int:
    """
    Clean up old call recordings.
    Returns number of deleted recordings.
    """
    cutoff = datetime.now() - timedelta(days=retention_days)

    # Get recordings to delete
    stmt = select(CallRecording).where(
        CallRecording.created_at < cutoff
    )

    result = await session.execute(stmt)
    recordings = result.scalars().all()

    deleted = 0
    for recording in recordings:
        # Delete file from storage if path provided
        if storage_path:
            import os
            file_path = os.path.join(storage_path, os.path.basename(recording.storage_path))
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except OSError:
                    pass  # File might already be gone

        # Delete database record
        await session.delete(recording)
        deleted += 1

    if deleted > 0:
        await session.commit()

    return deleted


async def archive_completed_jobs(
    session: AsyncSession,
    tenant_id: str,
    archive_after_days: int = 30,
    batch_size: int = 1000,
) -> int:
    """
    Archive completed/failed/cancelled jobs older than archive_after_days.
    In practice, this would move them to an archive table.
    For now, we just delete them.
    Returns number of archived jobs.
    """
    cutoff = datetime.now() - timedelta(days=archive_after_days)

    stmt = select(ScheduledCallJob.id).where(
        ScheduledCallJob.status.in_(["COMPLETED", "FAILED", "CANCELLED", "EXPIRED"]),
        ScheduledCallJob.completed_at < cutoff,
    ).limit(batch_size)

    result = await session.execute(stmt)
    ids_to_archive = [row[0] for row in result.fetchall()]

    if not ids_to_archive:
        return 0

    # For now, delete (in production would move to archive table)
    delete_stmt = delete(ScheduledCallJob).where(ScheduledCallJob.id.in_(ids_to_archive))
    await session.execute(delete_stmt)
    await session.commit()

    return len(ids_to_archive)