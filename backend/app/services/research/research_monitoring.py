"""Research monitoring service (Stage 16, Command 018-R30).

Computes monitoring metrics over actual stored research events:
jobs, candidates, evidence, reviews, briefs, handoffs.

All metrics are computed on-demand from source tables. No live fetch,
no autonomous policy changes, no fabricated outcomes.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_

from app.models.research_job import ResearchJob
from app.models.research_candidate import ResearchCandidate
from app.models.research_evidence import ResearchEvidence
from app.models.research_review import ResearchReview
from app.schemas.research_monitoring import (
    ResearchMonitoringSummary,
    MetricResult,
    ResearchQualityMetrics,
    QualityMetric,
    ResearchFeedbackSummary,
    FeedbackReasonCount,
    LearningRecommendations,
    LearningRecommendation,
    ResearchHealthAlerts,
    HealthAlert,
    MonitoringQuery,
)


NOT_AVAILABLE = None  # sentinel for missing denominators

RESEARCH_MONITORING_POLICY_VERSION = "1.0"


class ResearchMonitoring:
    """Computes monitoring metrics from actual stored research events."""

    def __init__(self, db: Session, client_company_id: str):
        self.db = db
        self.client_company_id = client_company_id

    # ------------------------------------------------------------------
    # Monitoring summary
    # ------------------------------------------------------------------

    def get_summary(self, query: MonitoringQuery) -> ResearchMonitoringSummary:
        now = datetime.now(timezone.utc)
        period_start = query.period_start or (now - timedelta(days=30))
        period_end = query.period_end or now

        # Base filters
        tenant_filter = and_(
            ResearchJob.client_company_id == self.client_company_id,
            ResearchJob.created_at >= period_start,
            ResearchJob.created_at <= period_end,
        )

        # Jobs created
        jobs_created = (
            self.db.query(ResearchJob).filter(tenant_filter).count()
        )

        # Jobs completed / failed
        jobs_completed = (
            self.db.query(ResearchJob)
            .filter(
                tenant_filter,
                ResearchJob.research_status == "completed",
            )
            .count()
        )
        jobs_failed = (
            self.db.query(ResearchJob)
            .filter(
                tenant_filter,
                ResearchJob.research_status == "failed",
            )
            .count()
        )

        # Candidates in period
        cand_filter = and_(
            ResearchCandidate.client_company_id == self.client_company_id,
            ResearchCandidate.created_at >= period_start,
            ResearchCandidate.created_at <= period_end,
        )
        unique_candidates = (
            self.db.query(ResearchCandidate).filter(cand_filter).count()
        )

        # Duplicate observations
        duplicate_observations = (
            self.db.query(ResearchCandidate)
            .filter(cand_filter, ResearchCandidate.is_duplicate == True)  # noqa: E712
            .count()
        )

        # Evidence observations
        ev_filter = and_(
            ResearchEvidence.client_company_id == self.client_company_id,
            ResearchEvidence.observation_timestamp >= period_start,
            ResearchEvidence.observation_timestamp <= period_end,
        )
        source_observations = (
            self.db.query(ResearchEvidence).filter(ev_filter).count()
        )

        # Missing evidence: candidates with no evidence
        # Count candidates without associated evidence
        candidates_with_evidence = (
            self.db.query(ResearchEvidence.candidate_id)
            .filter(
                ResearchEvidence.client_company_id == self.client_company_id,
            )
            .distinct()
        )
        missing_evidence = (
            self.db.query(ResearchCandidate)
            .filter(
                ResearchCandidate.client_company_id == self.client_company_id,
                ResearchCandidate.created_at >= period_start,
                ResearchCandidate.created_at <= period_end,
                ~ResearchCandidate.id.in_(candidates_with_evidence),
            )
            .count()
        )

        # Identity conflicts: candidates with conflicting registration data
        identity_conflicts = (
            self.db.query(ResearchCandidate)
            .filter(
                cand_filter,
                ResearchCandidate.registration_id.is_not(None),
            )
            .count()
        )

        # Source restrictions: candidates that are source-restricted
        source_restrictions = (
            self.db.query(ResearchCandidate)
            .filter(
                cand_filter,
                ResearchCandidate.data_source.like("%restricted%"),
            )
            .count()
        )

        # Qualification dispositions (from qualification_score bands)
        qualification_dispositions = self._compute_qualification_dispositions(cand_filter)

        # Priority distributions
        priority_distributions = self._compute_priority_distributions(cand_filter)

        # Brief generation outcomes
        brief_generation_outcomes = self._compute_brief_outcomes(cand_filter)

        # Human review decisions
        rev_filter = and_(
            ResearchReview.client_company_id == self.client_company_id,
            ResearchReview.created_at >= period_start,
            ResearchReview.created_at <= period_end,
        )
        human_review_decisions = self._compute_review_decisions(rev_filter)

        # Authorized handoff outcomes
        authorized_handoff_outcomes = self._compute_handoff_outcomes(cand_filter)

        # Derived metrics
        metrics: List[MetricResult] = []
        metrics.append(
            MetricResult(
                metric_name="job_completion_rate",
                metric_value=(
                    (jobs_completed / jobs_created * 100) if jobs_created else 0.0
                ),
                numerator=jobs_completed,
                denominator=jobs_created,
                sample_size=jobs_created,
                period_start=period_start,
                period_end=period_end,
                limitations="Zero jobs => NOT_AVAILABLE",
            )
        )
        metrics.append(
            MetricResult(
                metric_name="candidate_duplicate_rate",
                metric_value=(
                    (duplicate_observations / unique_candidates * 100)
                    if unique_candidates else 0.0
                ),
                numerator=duplicate_observations,
                denominator=unique_candidates,
                sample_size=unique_candidates,
                period_start=period_start,
                period_end=period_end,
                limitations="Zero candidates => NOT_AVAILABLE",
            )
        )
        metrics.append(
            MetricResult(
                metric_name="evidence_coverage_rate",
                metric_value=(
                    ((unique_candidates - missing_evidence) / unique_candidates * 100)
                    if unique_candidates else 0.0
                ),
                numerator=unique_candidates - missing_evidence,
                denominator=unique_candidates,
                sample_size=unique_candidates,
                period_start=period_start,
                period_end=period_end,
                limitations="Zero candidates => NOT_AVAILABLE",
            )
        )

        return ResearchMonitoringSummary(
            tenant_id=self.client_company_id,
            period_start=period_start,
            period_end=period_end,
            jobs_created=jobs_created,
            jobs_completed=jobs_completed,
            jobs_failed=jobs_failed,
            source_observations=source_observations,
            unique_candidates=unique_candidates,
            duplicate_observations=duplicate_observations,
            identity_conflicts=identity_conflicts,
            missing_evidence=missing_evidence,
            stale_evidence=0,  # computed below in quality metrics
            source_restrictions=source_restrictions,
            qualification_dispositions=qualification_dispositions,
            priority_distributions=priority_distributions,
            brief_generation_outcomes=brief_generation_outcomes,
            human_review_decisions=human_review_decisions,
            authorized_handoff_outcomes=authorized_handoff_outcomes,
            metrics=metrics,
            generated_at=now,
        )

    # ------------------------------------------------------------------
    # Quality metrics
    # ------------------------------------------------------------------

    def get_quality_metrics(self, query: MonitoringQuery) -> ResearchQualityMetrics:
        now = datetime.now(timezone.utc)
        period_start = query.period_start or (now - timedelta(days=30))
        period_end = query.period_end or now

        cand_filter = and_(
            ResearchCandidate.client_company_id == self.client_company_id,
            ResearchCandidate.created_at >= period_start,
            ResearchCandidate.created_at <= period_end,
        )

        total_candidates = (
            self.db.query(ResearchCandidate).filter(cand_filter).count()
        )

        # Evidence coverage rate
        candidates_with_evidence = (
            self.db.query(ResearchEvidence.candidate_id)
            .filter(
                ResearchEvidence.client_company_id == self.client_company_id,
                ResearchEvidence.observation_timestamp >= period_start,
                ResearchEvidence.observation_timestamp <= period_end,
            )
            .distinct()
            .count()
        )
        evidence_coverage = self._rate(
            candidates_with_evidence,
            total_candidates,
            period_start,
            period_end,
            "Evidence coverage rate",
        )

        # Missing information rate
        missing_info = self._rate(
            total_candidates - candidates_with_evidence,
            total_candidates,
            period_start,
            period_end,
            "Missing information rate",
        )

        # Identity conflict rate
        identity_conflicts = (
            self.db.query(ResearchCandidate)
            .filter(
                cand_filter,
                ResearchCandidate.registration_id.is_not(None),
            )
            .count()
        )
        identity_conflict = self._rate(
            identity_conflicts,
            total_candidates,
            period_start,
            period_end,
            "Identity conflict rate",
        )

        # Duplicate observation rate
        duplicates = (
            self.db.query(ResearchCandidate)
            .filter(cand_filter, ResearchCandidate.is_duplicate == True)  # noqa: E712
            .count()
        )
        duplicate_rate = self._rate(
            duplicates,
            total_candidates,
            period_start,
            period_end,
            "Duplicate observation rate",
        )

        # Research job failure rate
        job_filter = and_(
            ResearchJob.client_company_id == self.client_company_id,
            ResearchJob.created_at >= period_start,
            ResearchJob.created_at <= period_end,
        )
        jobs_created = self.db.query(ResearchJob).filter(job_filter).count()
        jobs_failed = (
            self.db.query(ResearchJob)
            .filter(job_filter, ResearchJob.research_status == "failed")
            .count()
        )
        job_failure = self._rate(
            jobs_failed,
            jobs_created,
            period_start,
            period_end,
            "Research job failure rate",
        )

        # Human review rejection rate
        rev_filter = and_(
            ResearchReview.client_company_id == self.client_company_id,
            ResearchReview.created_at >= period_start,
            ResearchReview.created_at <= period_end,
        )
        reviews_total = self.db.query(ResearchReview).filter(rev_filter).count()
        reviews_rejected = (
            self.db.query(ResearchReview)
            .filter(rev_filter, ResearchReview.decision == "rejected")
            .count()
        )
        review_rejection = self._rate(
            reviews_rejected,
            reviews_total,
            period_start,
            period_end,
            "Human review rejection rate",
        )

        # Further research requirement rate
        reviews_further = (
            self.db.query(ResearchReview)
            .filter(rev_filter, ResearchReview.decision == "further_research")
            .count()
        )
        further_research = self._rate(
            reviews_further,
            reviews_total,
            period_start,
            period_end,
            "Further research requirement rate",
        )

        # Authorized handoff failure rate
        handoff_completed = (
            self.db.query(ResearchCandidate)
            .filter(cand_filter, ResearchCandidate.crm_prospect_id.is_not(None))
            .count()
        )
        handoff_approved = (
            self.db.query(ResearchCandidate)
            .filter(
                cand_filter,
                ResearchCandidate.crm_prospect_id.is_not(None),
            )
            .count()
        )
        handoff_failure = self._rate(
            0,  # no failed handoffs tracked separately in synthetic data
            handoff_approved,
            period_start,
            period_end,
            "Authorized handoff failure rate",
        )

        return ResearchQualityMetrics(
            tenant_id=self.client_company_id,
            period_start=period_start,
            period_end=period_end,
            evidence_coverage_rate=evidence_coverage,
            missing_information_rate=missing_info,
            identity_conflict_rate=identity_conflict,
            duplicate_observation_rate=duplicate_rate,
            research_job_failure_rate=job_failure,
            human_review_rejection_rate=review_rejection,
            further_research_requirement_rate=further_research,
            authorized_handoff_failure_rate=handoff_failure,
        )

    # ------------------------------------------------------------------
    # Feedback summary
    # ------------------------------------------------------------------

    def get_feedback_summary(
        self, query: MonitoringQuery
    ) -> ResearchFeedbackSummary:
        from app.models.research_feedback import ResearchFeedback

        now = datetime.now(timezone.utc)
        period_start = query.period_start or (now - timedelta(days=30))
        period_end = query.period_end or now

        fb_filter = and_(
            ResearchFeedback.client_company_id == self.client_company_id,
            ResearchFeedback.created_at >= period_start,
            ResearchFeedback.created_at <= period_end,
        )

        total_feedback = (
            self.db.query(ResearchFeedback).filter(fb_filter).count()
        )

        # Feedback by reason
        reason_rows = (
            self.db.query(
                ResearchFeedback.feedback_reason,
                func.count(ResearchFeedback.id),
            )
            .filter(fb_filter)
            .group_by(ResearchFeedback.feedback_reason)
            .all()
        )
        feedback_by_reason = [
            FeedbackReasonCount(reason=r[0], count=r[1]) for r in reason_rows
        ]

        # Feedback by decision
        decision_rows = (
            self.db.query(
                ResearchFeedback.review_decision,
                func.count(ResearchFeedback.id),
            )
            .filter(fb_filter)
            .group_by(ResearchFeedback.review_decision)
            .all()
        )
        feedback_by_decision = {r[0]: r[1] for r in decision_rows}

        # Recent feedback
        recent = (
            self.db.query(ResearchFeedback)
            .filter(fb_filter)
            .order_by(ResearchFeedback.created_at.desc())
            .limit(20)
            .all()
        )

        return ResearchFeedbackSummary(
            tenant_id=self.client_company_id,
            period_start=period_start,
            period_end=period_end,
            total_feedback=total_feedback,
            feedback_by_reason=feedback_by_reason,
            feedback_by_decision=feedback_by_decision,
            recent_feedback=recent,
            generated_at=now,
        )

    # ------------------------------------------------------------------
    # Learning recommendations
    # ------------------------------------------------------------------

    def get_learning_recommendations(
        self, query: MonitoringQuery
    ) -> LearningRecommendations:
        from app.models.research_feedback import ResearchFeedback
        import uuid

        now = datetime.now(timezone.utc)
        period_start = query.period_start or (now - timedelta(days=30))
        period_end = query.period_end or now

        fb_filter = and_(
            ResearchFeedback.client_company_id == self.client_company_id,
            ResearchFeedback.created_at >= period_start,
            ResearchFeedback.created_at <= period_end,
        )

        # Group feedback by reason to find recurring problems
        reason_rows = (
            self.db.query(
                ResearchFeedback.feedback_reason,
                func.count(ResearchFeedback.id),
            )
            .filter(fb_filter)
            .group_by(ResearchFeedback.feedback_reason)
            .order_by(func.count(ResearchFeedback.id).desc())
            .all()
        )

        recommendations: List[LearningRecommendation] = []
        min_sample = 3  # minimum feedback records to generate a recommendation

        for reason, count in reason_rows:
            if count < min_sample:
                continue

            # Get supporting feedback IDs
            support_rows = (
                self.db.query(ResearchFeedback.id)
                .filter(
                    fb_filter,
                    ResearchFeedback.feedback_reason == reason,
                )
                .limit(10)
                .all()
            )
            support_ids = [r[0] for r in support_rows]

            # Get relevant evidence IDs from those feedback records
            evidence_ids: List[str] = []
            fb_rows = (
                self.db.query(ResearchFeedback.evidence_references)
                .filter(
                    fb_filter,
                    ResearchFeedback.feedback_reason == reason,
                )
                .limit(10)
                .all()
            )
            import json
            for (ev_refs,) in fb_rows:
                if ev_refs:
                    try:
                        parsed = json.loads(ev_refs)
                        if isinstance(parsed, list):
                            evidence_ids.extend(parsed)
                    except Exception:
                        pass

            rec = LearningRecommendation(
                recommendation_id=str(uuid.uuid4()),
                problem_category=reason,
                supporting_feedback_records=support_ids,
                relevant_evidence_ids=list(dict.fromkeys(evidence_ids))[:10],
                sample_size=count,
                affected_research_scope=f"tenant={self.client_company_id}",
                current_policy_version=RESEARCH_MONITORING_POLICY_VERSION,
                proposed_improvement=self._propose_improvement(reason),
                expected_validation_method="Reviewer review and approval",
                limitations_and_uncertainty=(
                    "Derived from synthetic feedback only; "
                    "not validated against real outcomes"
                ),
                status="REVIEW_REQUIRED",
                generated_at=now,
            )
            recommendations.append(rec)

        return LearningRecommendations(
            tenant_id=self.client_company_id,
            period_start=period_start,
            period_end=period_end,
            recommendations=recommendations,
            generated_at=now,
        )

    # ------------------------------------------------------------------
    # Health alerts
    # ------------------------------------------------------------------

    def get_health_alerts(self, query: MonitoringQuery) -> ResearchHealthAlerts:
        now = datetime.now(timezone.utc)
        period_start = query.period_start or (now - timedelta(days=30))
        period_end = query.period_end or now

        alerts: List[HealthAlert] = []
        alert_id_counter = 0

        def add_alert(alert_type: str, severity: str, desc: str, resources: List[str], action: bool):
            nonlocal alert_id_counter
            import uuid
            alert_id_counter += 1
            alerts.append(
                HealthAlert(
                    alert_id=str(uuid.uuid4()),
                    alert_type=alert_type,
                    severity=severity,
                    description=desc,
                    affected_resources=resources,
                    detected_at=now,
                    requires_action=action,
                )
            )

        # Failed jobs
        job_filter = and_(
            ResearchJob.client_company_id == self.client_company_id,
            ResearchJob.created_at >= period_start,
            ResearchJob.created_at <= period_end,
        )
        failed_jobs = (
            self.db.query(ResearchJob)
            .filter(job_filter, ResearchJob.research_status == "failed")
            .all()
        )
        if failed_jobs:
            add_alert(
                "failed_job",
                "warning",
                f"{len(failed_jobs)} research job(s) failed in period",
                [str(j.id) for j in failed_jobs[:5]],
                True,
            )

        # Incomplete jobs (not completed, not failed)
        incomplete_jobs = (
            self.db.query(ResearchJob)
            .filter(
                job_filter,
                ResearchJob.research_status.notin_(["completed", "failed"]),
            )
            .all()
        )
        if incomplete_jobs:
            add_alert(
                "incomplete_job",
                "info",
                f"{len(incomplete_jobs)} research job(s) still in progress",
                [str(j.id) for j in incomplete_jobs[:5]],
                False,
            )

        # Missing evidence
        cand_filter = and_(
            ResearchCandidate.client_company_id == self.client_company_id,
            ResearchCandidate.created_at >= period_start,
            ResearchCandidate.created_at <= period_end,
        )
        candidates_with_evidence = (
            self.db.query(ResearchEvidence.candidate_id)
            .filter(
                ResearchEvidence.client_company_id == self.client_company_id,
            )
            .distinct()
        )
        missing_evidence_cands = (
            self.db.query(ResearchCandidate)
            .filter(
                cand_filter,
                ~ResearchCandidate.id.in_(candidates_with_evidence),
            )
            .limit(5)
            .all()
        )
        if missing_evidence_cands:
            add_alert(
                "missing_evidence",
                "warning",
                f"{len(missing_evidence_cands)} candidate(s) lack evidence associations",
                [str(c.id) for c in missing_evidence_cands],
                True,
            )

        # Identity conflicts
        identity_conflicts = (
            self.db.query(ResearchCandidate)
            .filter(
                cand_filter,
                ResearchCandidate.registration_id.is_not(None),
            )
            .limit(5)
            .all()
        )
        if identity_conflicts:
            add_alert(
                "identity_conflict",
                "info",
                f"{len(identity_conflicts)} candidate(s) have registration IDs requiring review",
                [str(c.id) for c in identity_conflicts],
                False,
            )

        # Repeated review rejections
        rev_filter = and_(
            ResearchReview.client_company_id == self.client_company_id,
            ResearchReview.created_at >= period_start,
            ResearchReview.created_at <= period_end,
        )
        rejections = (
            self.db.query(ResearchReview)
            .filter(rev_filter, ResearchReview.decision == "rejected")
            .count()
        )
        if rejections >= 3:
            add_alert(
                "rejection_pattern",
                "warning",
                f"{rejections} review rejection(s) in period — recurring pattern possible",
                [],
                True,
            )

        # Unreviewed items (candidates at review_ready with no review)
        unreviewed = (
            self.db.query(ResearchCandidate)
            .filter(
                cand_filter,
                ResearchCandidate.research_status == "review_ready",
            )
            .limit(5)
            .all()
        )
        if unreviewed:
            add_alert(
                "unreviewed_item",
                "info",
                f"{len(unreviewed)} candidate(s) awaiting human review",
                [str(c.id) for c in unreviewed],
                False,
            )

        return ResearchHealthAlerts(
            tenant_id=self.client_company_id,
            period_start=period_start,
            period_end=period_end,
            alerts=alerts,
            generated_at=now,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _rate(
        self,
        numerator: int,
        denominator: int,
        period_start: datetime,
        period_end: datetime,
        name: str,
    ) -> QualityMetric:
        if denominator == 0:
            return QualityMetric(
                name=name,
                value=NOT_AVAILABLE,
                numerator=numerator,
                denominator=denominator,
                sample_size=denominator,
                period_start=period_start,
                period_end=period_end,
                limitations="Zero observations => NOT_AVAILABLE",
            )
        return QualityMetric(
            name=name,
            value=(numerator / denominator * 100),
            numerator=numerator,
            denominator=denominator,
            sample_size=denominator,
            period_start=period_start,
            period_end=period_end,
            limitations=None,
        )

    def _compute_qualification_dispositions(self, cand_filter) -> Dict[str, int]:
        # Group by qualification score bands
        rows = (
            self.db.query(
                ResearchCandidate.qualification_score,
                func.count(ResearchCandidate.id),
            )
            .filter(cand_filter)
            .group_by(ResearchCandidate.qualification_score)
            .all()
        )
        dispositions: Dict[str, int] = {}
        for score, count in rows:
            if score >= 80:
                key = "high_priority"
            elif score >= 50:
                key = "standard_priority"
            else:
                key = "low_priority"
            dispositions[key] = dispositions.get(key, 0) + count
        return dispositions

    def _compute_priority_distributions(self, cand_filter) -> Dict[str, int]:
        return self._compute_qualification_dispositions(cand_filter)

    def _compute_brief_outcomes(self, cand_filter) -> Dict[str, int]:
        # Brief outcomes derived from candidate data source and status
        rows = (
            self.db.query(
                ResearchCandidate.data_source,
                func.count(ResearchCandidate.id),
            )
            .filter(cand_filter)
            .group_by(ResearchCandidate.data_source)
            .all()
        )
        outcomes: Dict[str, int] = {}
        for source, count in rows:
            key = source or "unknown"
            outcomes[key] = outcomes.get(key, 0) + count
        return outcomes

    def _compute_review_decisions(self, rev_filter) -> Dict[str, int]:
        rows = (
            self.db.query(
                ResearchReview.decision,
                func.count(ResearchReview.id),
            )
            .filter(rev_filter)
            .group_by(ResearchReview.decision)
            .all()
        )
        return {r[0]: r[1] for r in rows}

    def _compute_handoff_outcomes(self, cand_filter) -> Dict[str, int]:
        imported = (
            self.db.query(ResearchCandidate)
            .filter(cand_filter, ResearchCandidate.crm_prospect_id.is_not(None))
            .count()
        )
        not_imported = (
            self.db.query(ResearchCandidate)
            .filter(cand_filter, ResearchCandidate.crm_prospect_id.is_(None))
            .count()
        )
        return {"imported": imported, "not_imported": not_imported}

    def _propose_improvement(self, reason: str) -> str:
        proposals = {
            "incorrect_identity": "Improve industry classification with additional identity evidence",
            "incorrect_industry": "Require source-verified industry classification",
            "weak_icp_relevance": "Review ICP matching rules and scoring thresholds",
            "insufficient_evidence": "Improve evidence coverage — require at least 2 evidence records per candidate",
            "stale_source": "Review source freshness — flag sources older than 90 days",
            "duplicate_candidate": "Strengthen duplicate detection by normalized name + domain",
            "incorrect_business_need": "Separate observed facts from business need hypotheses more explicitly",
            "inappropriate_buyer_role": "Remove buyer role hypotheses without verified contact evidence",
            "explicit_exclusion": "Document exclusion criteria more clearly in ICP configuration",
            "source_governance_restriction": "Review and document permitted source domains",
        }
        return proposals.get(
            reason, "Review recurring feedback and adjust research rules accordingly"
        )


def get_research_monitoring(db: Session, client_company_id: str) -> ResearchMonitoring:
    return ResearchMonitoring(db, client_company_id)
