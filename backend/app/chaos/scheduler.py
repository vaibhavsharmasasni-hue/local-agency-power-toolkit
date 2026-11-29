"""
Chaos Scheduler - Kilo Area 2
Schedules and manages recurring chaos experiments.
"""

import asyncio
import uuid
from typing import Dict, Any, List, Optional, Callable, Awaitable
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ScheduleFrequency(str, Enum):
    """Frequency for scheduled chaos experiments."""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    CUSTOM = "custom"


@dataclass
class ScheduledExperiment:
    """A scheduled chaos experiment."""
    id: str
    name: str
    experiment_config: Dict[str, Any]
    frequency: ScheduleFrequency
    custom_cron: Optional[str] = None  # For custom schedules
    enabled: bool = True
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    run_count: int = 0
    max_runs: Optional[int] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class ChaosScheduler:
    """
    Scheduler for running chaos experiments on a recurring basis.
    """

    def __init__(self, chaos_engine):
        self.chaos_engine = chaos_engine
        self._scheduled: Dict[str, ScheduledExperiment] = {}
        self._running = False
        self._scheduler_task: Optional[asyncio.Task] = None
        self._callbacks: List[Callable[[ScheduledExperiment, Any], Awaitable[None]]] = []

    def schedule_experiment(
        self,
        name: str,
        experiment_config: Dict[str, Any],
        frequency: ScheduleFrequency = ScheduleFrequency.DAILY,
        custom_cron: str = None,
        max_runs: int = None,
    ) -> str:
        """Schedule a recurring chaos experiment."""
        experiment_id = str(uuid.uuid4())

        scheduled = ScheduledExperiment(
            id=experiment_id,
            name=name,
            experiment_config=experiment_config,
            frequency=frequency,
            custom_cron=custom_cron,
            max_runs=max_runs,
        )

        # Calculate next run
        scheduled.next_run = self._calculate_next_run(scheduled)

        self._scheduled[experiment_id] = scheduled
        logger.info(f"Scheduled experiment: {name} (ID: {experiment_id}) - next run: {scheduled.next_run}")

        return experiment_id

    def unschedule_experiment(self, experiment_id: str) -> bool:
        """Remove a scheduled experiment."""
        if experiment_id in self._scheduled:
            del self._scheduled[experiment_id]
            logger.info(f"Unscheduled experiment: {experiment_id}")
            return True
        return False

    def enable_experiment(self, experiment_id: str) -> bool:
        """Enable a scheduled experiment."""
        if experiment_id in self._scheduled:
            self._scheduled[experiment_id].enabled = True
            self._scheduled[experiment_id].next_run = self._calculate_next_run(self._scheduled[experiment_id])
            return True
        return False

    def disable_experiment(self, experiment_id: str) -> bool:
        """Disable a scheduled experiment."""
        if experiment_id in self._scheduled:
            self._scheduled[experiment_id].enabled = False
            return True
        return False

    def get_scheduled(self, experiment_id: str) -> Optional[ScheduledExperiment]:
        """Get a scheduled experiment by ID."""
        return self._scheduled.get(experiment_id)

    def list_scheduled(self) -> List[ScheduledExperiment]:
        """List all scheduled experiments."""
        return list(self._scheduled.values())

    def add_callback(self, callback: Callable[[ScheduledExperiment, Any], Awaitable[None]]) -> None:
        """Add a callback to be called after each experiment run."""
        self._callbacks.append(callback)

    def _calculate_next_run(self, scheduled: ScheduledExperiment) -> datetime:
        """Calculate the next run time for a scheduled experiment."""
        now = datetime.now(timezone.utc)

        if scheduled.frequency == ScheduleFrequency.HOURLY:
            return now + timedelta(hours=1)
        elif scheduled.frequency == ScheduleFrequency.DAILY:
            # Run at 2 AM UTC by default
            next_run = now.replace(hour=2, minute=0, second=0, microsecond=0)
            if next_run <= now:
                next_run += timedelta(days=1)
            return next_run
        elif scheduled.frequency == ScheduleFrequency.WEEKLY:
            # Run on Sunday at 2 AM UTC
            next_run = now.replace(hour=2, minute=0, second=0, microsecond=0)
            days_ahead = 6 - next_run.weekday()  # Sunday = 6
            if days_ahead <= 0:
                days_ahead += 7
            next_run += timedelta(days=days_ahead)
            if next_run <= now:
                next_run += timedelta(weeks=1)
            return next_run
        elif scheduled.frequency == ScheduleFrequency.CUSTOM and scheduled.custom_cron:
            # Simple cron parsing (minute hour day month weekday)
            return self._parse_cron_next(scheduled.custom_cron, now)

        return now + timedelta(hours=1)

    def _parse_cron_next(self, cron: str, now: datetime) -> datetime:
        """Simple cron next run calculation."""
        # This is a simplified implementation
        # For production, use a proper cron library like croniter
        parts = cron.split()
        if len(parts) != 5:
            return now + timedelta(hours=1)

        minute, hour, day, month, weekday = parts

        # Simple: just run at the next matching minute/hour
        target_minute = int(minute) if minute != "*" else now.minute
        target_hour = int(hour) if hour != "*" else now.hour

        next_run = now.replace(minute=target_minute, hour=target_hour, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(hours=1)

        return next_run

    async def start(self) -> None:
        """Start the scheduler."""
        if self._running:
            return

        self._running = True
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        logger.info("Chaos scheduler started")

    async def stop(self) -> None:
        """Stop the scheduler."""
        self._running = False
        if self._scheduler_task:
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass
        logger.info("Chaos scheduler stopped")

    async def _scheduler_loop(self) -> None:
        """Main scheduler loop."""
        while self._running:
            try:
                now = datetime.now(timezone.utc)

                for experiment in list(self._scheduled.values()):
                    if not experiment.enabled:
                        continue

                    if experiment.max_runs and experiment.run_count >= experiment.max_runs:
                        experiment.enabled = False
                        logger.info(f"Experiment {experiment.name} reached max runs, disabling")
                        continue

                    if experiment.next_run and experiment.next_run <= now:
                        await self._run_experiment(experiment)

                await asyncio.sleep(30)  # Check every 30 seconds

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Scheduler loop error: {e}")
                await asyncio.sleep(60)

    async def _run_experiment(self, scheduled: ScheduledExperiment) -> None:
        """Run a scheduled experiment."""
        logger.info(f"Running scheduled experiment: {scheduled.name}")

        # Import here to avoid circular imports
        from .engine import ChaosExperimentConfig, ChaosType

        config = ChaosExperimentConfig(
            name=scheduled.name,
            chaos_type=ChaosType(scheduled.experiment_config.get("chaos_type", "latency")),
            target=scheduled.experiment_config.get("target", "unknown"),
            intensity=scheduled.experiment_config.get("intensity", 0.1),
            duration_seconds=scheduled.experiment_config.get("duration_seconds", 60),
            labels=scheduled.experiment_config.get("labels", {}),
        )

        try:
            result = await self.chaos_engine.run_experiment(config)
            scheduled.last_run = datetime.now(timezone.utc)
            scheduled.run_count += 1
            scheduled.next_run = self._calculate_next_run(scheduled)

            # Call callbacks
            for callback in self._callbacks:
                try:
                    await callback(scheduled, result)
                except Exception as e:
                    logger.error(f"Callback error: {e}")

            logger.info(f"Scheduled experiment completed: {scheduled.name} (status: {result.status.value})")

        except Exception as e:
            logger.error(f"Scheduled experiment failed: {scheduled.name} - {e}")
            scheduled.last_run = datetime.now(timezone.utc)
            scheduled.run_count += 1
            scheduled.next_run = self._calculate_next_run(scheduled)

    async def run_now(self, experiment_id: str) -> Optional[Any]:
        """Manually trigger a scheduled experiment."""
        scheduled = self._scheduled.get(experiment_id)
        if not scheduled:
            return None

        from .engine import ChaosExperimentConfig, ChaosType

        config = ChaosExperimentConfig(
            name=f"{scheduled.name} (manual)",
            chaos_type=ChaosType(scheduled.experiment_config.get("chaos_type", "latency")),
            target=scheduled.experiment_config.get("target", "unknown"),
            intensity=scheduled.experiment_config.get("intensity", 0.1),
            duration_seconds=scheduled.experiment_config.get("duration_seconds", 60),
            labels={**scheduled.experiment_config.get("labels", {}), "trigger": "manual"},
        )

        result = await self.chaos_engine.run_experiment(config)
        scheduled.last_run = datetime.now(timezone.utc)
        scheduled.run_count += 1

        return result


# Global chaos scheduler
_chaos_scheduler: Optional[ChaosScheduler] = None


def get_chaos_scheduler() -> ChaosScheduler:
    """Get the global chaos scheduler."""
    global _chaos_scheduler
    if _chaos_scheduler is None:
        from .engine import get_chaos_engine
        _chaos_scheduler = ChaosScheduler(get_chaos_engine())
    return _chaos_scheduler


def set_chaos_scheduler(scheduler: ChaosScheduler) -> None:
    """Set the global chaos scheduler."""
    global _chaos_scheduler
    _chaos_scheduler = scheduler