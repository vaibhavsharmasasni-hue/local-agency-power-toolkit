"""Market Opportunity Mapping engine (Lead Hunter V2 Stage 03, Command 018-R15).

Analyzes EXISTING tenant-scoped research candidates into explainable segments.
Uses ONLY persisted candidate attributes — no invented market size, demand,
company counts, or buying intent.

Three evidence tiers (kept strictly separate):
- OBSERVED_RESEARCH_SAMPLE: what the stored candidates actually show.
- POSSIBLE_OPPORTUNITY: a cautious hypothesis grounded in the sample.
- VERIFIED_MARKET_SIZE: NEVER claimed here (no independent data).

Segment = grouping by (industry, geography). All counts use documented
denominators. Duplicates are excluded from unique counts. UNKNOWN fit is
never counted as MATCH. Small samples are flagged INSUFFICIENT_EVIDENCE.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.research_candidate import ResearchCandidate

MATCH = "MATCH"
MISMATCH = "MISMATCH"
UNKNOWN = "UNKNOWN"

CLEAR = "CLEAR"
BLOCKED = "BLOCKED"
UNVERIFIED = "UNVERIFIED"

MIN_SAMPLE_FOR_COMPARISON = 3


def _norm(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def _segment_key(c: ResearchCandidate) -> tuple[str, str, str]:
    """Segment key includes the research job (cohort) so candidates assessed
    against different ICP snapshots are never mixed in one comparison."""
    industry = _norm(c.industry) or "unknown"
    region = _norm(c.region) or _norm(c.city) or "unknown"
    return (industry, region, str(c.research_job_id or "no-job"))


def _fit(c: ResearchCandidate) -> str:
    a = c.icp_assessment or {}
    return a.get("fit") or UNKNOWN


def _exclusion(c: ResearchCandidate) -> str:
    a = c.icp_assessment or {}
    return a.get("exclusion") or UNVERIFIED


def _decision(c: ResearchCandidate) -> str:
    a = c.icp_assessment or {}
    return a.get("decision") or "NEEDS_RESEARCH"


def compute_segments(
    db: Session,
    *,
    client_company_id: str,
    industry: Optional[str] = None,
    geography: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Compute observed segment intelligence from persisted candidates.

    Returns a list of segment dicts with counts, distributions, and an
    evidence-adequacy status. Pure aggregation over stored data.
    """
    q = db.query(ResearchCandidate).filter(
        ResearchCandidate.client_company_id == client_company_id,
        getattr(ResearchCandidate, "is_deleted") == False,  # noqa: E712
    )
    if industry:
        q = q.filter(ResearchCandidate.industry.ilike(f"%{industry}%"))
    if geography:
        q = q.filter(
            (ResearchCandidate.region.ilike(f"%{geography}%"))
            | (ResearchCandidate.city.ilike(f"%{geography}%"))
        )
    candidates = q.all()

    # Group by segment (industry, geography, research job/cohort).
    groups: dict[tuple[str, str, str], list[ResearchCandidate]] = {}
    for c in candidates:
        groups.setdefault(_segment_key(c), []).append(c)

    segments: list[dict[str, Any]] = []
    for (ind, geo, job_id), rows in groups.items():
        # Duplicate-adjusted: exclude flagged duplicates from unique counts.
        unique_rows = [r for r in rows if not r.is_duplicate]
        total = len(rows)
        unique_total = len(unique_rows)

        fit_counts = {MATCH: 0, MISMATCH: 0, UNKNOWN: 0}
        excl_counts = {CLEAR: 0, BLOCKED: 0, UNVERIFIED: 0}
        decision_counts: dict[str, int] = {}
        with_evidence = 0

        for r in unique_rows:
            fit_counts[_fit(r)] = fit_counts.get(_fit(r), 0) + 1
            excl_counts[_exclusion(r)] = excl_counts.get(_exclusion(r), 0) + 1
            d = _decision(r)
            decision_counts[d] = decision_counts.get(d, 0) + 1
            if r.source_url:
                with_evidence += 1

        evidence_coverage = (with_evidence / unique_total) if unique_total else 0.0

        # Evidence adequacy.
        if unique_total == 0:
            status = "INSUFFICIENT_EVIDENCE"
            limitation = "No unique researched companies in this segment."
        elif unique_total < MIN_SAMPLE_FOR_COMPARISON:
            status = "INSUFFICIENT_EVIDENCE"
            limitation = (
                f"Only {unique_total} unique researched company/companies — "
                "too small a sample for a reliable comparison; not representative."
            )
        else:
            status = "OBSERVED_SAMPLE"
            limitation = (
                "Counts reflect the observed research sample only; not a "
                "verified market-size estimate."
            )

        segments.append({
            "industry": ind,
            "geography": geo,
            "research_job_id": job_id,
            "evidence_tier": "OBSERVED_RESEARCH_SAMPLE",
            "status": status,
            "limitation": limitation,
            "total_records": total,
            "unique_companies": unique_total,
            "duplicates_excluded": total - unique_total,
            "fit": fit_counts,
            "exclusion": excl_counts,
            "decisions": decision_counts,
            "evidence_coverage": round(evidence_coverage, 3),
            "companies_with_source": with_evidence,
        })

    # Deterministic ordering by unique count desc.
    segments.sort(key=lambda s: (-s["unique_companies"], s["industry"], s["geography"]))
    return segments


def compare_segments(segments: list[dict[str, Any]]) -> dict[str, Any]:
    """Produce cautious, explainable comparisons. Never claims market size.

    Cohort safety (R15-R2): segments are grouped by research_job_id (each job
    captures one immutable ICP snapshot). Ranking is performed ONLY within the
    same job. Segments from different jobs/ICP versions are NOT silently ranked
    together — they are reported as INCOMPARABLE.
    """
    # Group by job (cohort). Segments with no job are their own cohort.
    by_job: dict[str, list[dict[str, Any]]] = {}
    for s in segments:
        by_job.setdefault(str(s.get("research_job_id") or "no-job"), []).append(s)

    hypotheses: list[str] = []
    comparable_labels: list[str] = []
    insufficient_labels: list[str] = []
    incomparable_jobs: list[str] = []

    for job_id, segs in by_job.items():
        comparable = [s for s in segs if s["unique_companies"] >= MIN_SAMPLE_FOR_COMPARISON]
        insufficient = [s for s in segs if s["unique_companies"] < MIN_SAMPLE_FOR_COMPARISON]

        for s in comparable:
            comparable_labels.append(f"{s['industry']} / {s['geography']} (job {job_id[:8]})")
        for s in insufficient:
            insufficient_labels.append(f"{s['industry']} / {s['geography']} (job {job_id[:8]})")
            hypotheses.append(
                f"'{s['industry']} / {s['geography']}' (job {job_id[:8]}) has insufficient "
                f"evidence ({s['unique_companies']} unique company/companies) for a reliable comparison."
            )
            if s["exclusion"].get(BLOCKED, 0):
                hypotheses.append(
                    f"'{s['industry']} / {s['geography']}' (job {job_id[:8]}) contains documented "
                    f"exclusion risks ({s['exclusion'][BLOCKED]} candidate(s) blocked)."
                )

        # Rank ONLY within this job (same ICP snapshot / cohort).
        if len(comparable) >= 1:
            ranked = sorted(
                comparable,
                key=lambda s: (s["fit"].get(MATCH, 0) / s["unique_companies"]),
                reverse=True,
            )
            top = ranked[0]
            hypotheses.append(
                f"Within research job {job_id[:8]} (same ICP snapshot), "
                f"'{top['industry']} / {top['geography']}' has the highest observed "
                f"ICP-match share ({top['fit'].get(MATCH, 0)}/{top['unique_companies']}). "
                "Sample observation only — NOT a market-size or demand claim."
            )

    # If multiple distinct jobs exist, cross-job comparison is not valid.
    if len(by_job) > 1:
        incomparable_jobs = [f"job {jid[:8]}" for jid in by_job.keys()]
        hypotheses.append(
            "Segments come from multiple research jobs / ICP snapshots and are "
            "NOT directly comparable. Cross-job fit percentages are not ranked "
            "together; each job's segments are compared only within that job."
        )

    return {
        "evidence_tier": "OBSERVED_RESEARCH_SAMPLE",
        "comparable_segments": comparable_labels,
        "insufficient_segments": insufficient_labels,
        "incomparable_jobs": incomparable_jobs,
        "hypotheses": hypotheses,
        "disclaimer": (
            "All figures are from the observed research sample only. Comparisons "
            "are made only within the same research job / ICP snapshot. No verified "
            "market-size estimate (TAM/SAM/SOM) is produced. No buying intent is "
            "inferred. Synthetic fixtures are NOT real market data."
        ),
    }