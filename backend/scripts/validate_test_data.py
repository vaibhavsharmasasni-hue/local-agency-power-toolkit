#!/usr/bin/env python3
"""
Kilo Improvement #11 (022-R1): Automated Test Data Validator

Validates test data integrity, foreign key constraints, and business rule compliance.
Ensures test fixtures remain consistent with schema changes.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict

from sqlalchemy import inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database_async import get_db_session
from app.models.client_company import ClientCompany
from app.models.prospect_company import ProspectCompany
from app.models.contact import Contact
from app.models.campaign import Campaign
from app.models.call_history import CallRecord
from app.models.scheduler import ScheduledCallJob
from app.models.consent import ConsentRecord
from app.models.followup import FollowUpTask, FollowUpTemplate
from app.models.escalation import EscalationRecord
from app.models.audit_event import AuditEvent


@dataclass
class ValidationIssue:
    """Represents a data validation issue."""
    severity: str  # ERROR, WARNING
    category: str  # fk_constraint, business_rule, data_integrity, orphan
    entity: str
    entity_id: str
    field: str
    message: str
    
    def to_dict(self) -> Dict:
        return {
            "severity": self.severity,
            "category": self.category,
            "entity": self.entity,
            "entity_id": self.entity_id,
            "field": self.field,
            "message": self.message,
        }


@dataclass
class ValidationReport:
    """Aggregated validation report."""
    issues: List[ValidationIssue] = field(default_factory=list)
    stats: Dict[str, int] = field(default_factory=dict)
    
    def add_issue(self, issue: ValidationIssue) -> None:
        self.issues.append(issue)
    
    def has_errors(self) -> bool:
        return any(i.severity == "ERROR" for i in self.issues)
    
    def summary(self) -> Dict:
        errors = sum(1 for i in self.issues if i.severity == "ERROR")
        warnings = sum(1 for i in self.issues if i.severity == "WARNING")
        return {
            "total_issues": len(self.issues),
            "errors": errors,
            "warnings": warnings,
            "by_category": {
                cat: sum(1 for i in self.issues if i.category == cat)
                for cat in ["fk_constraint", "business_rule", "data_integrity", "orphan"]
            },
            "by_entity": {
                entity: sum(1 for i in self.issues if i.entity == entity)
                for entity in set(i.entity for i in self.issues)
            },
            "stats": self.stats,
        }


class TestDataValidator:
    """Validates test data integrity across all entities."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.report = ValidationReport()
    
    async def validate_all(self) -> ValidationReport:
        """Run all validation checks."""
        print("Validating test data integrity...")
        
        # Collect all entities
        entities = await self._collect_entities()
        self.report.stats = {k: len(v) for k, v in entities.items()}
        
        # Run validations
        await self._validate_foreign_keys(entities)
        await self._validate_business_rules(entities)
        await self._validate_data_integrity(entities)
        await self._validate_orphans(entities)
        
        return self.report
    
    async def _collect_entities(self) -> Dict[str, List]:
        """Collect all test entities from database."""
        entities = {}
        
        queries = {
            "client_company": select(ClientCompany),
            "prospect_company": select(ProspectCompany),
            "contact": select(Contact),
            "campaign": select(Campaign),
            "call_record": select(CallRecord),
            "scheduler_job": select(ScheduledCallJob),
            "consent_record": select(ConsentRecord),
            "followup_template": select(FollowUpTemplate),
            "followup_task": select(FollowUpTask),
            "escalation_record": select(EscalationRecord),
            "audit_event": select(AuditEvent),
        }
        
        for name, query in queries.items():
            result = await self.db.execute(query)
            entities[name] = result.scalars().all()
        
        return entities
    
    async def _validate_foreign_keys(self, entities: Dict) -> None:
        """Validate all foreign key relationships."""
        print("  Checking foreign key constraints...")
        
        # Build ID lookup sets
        client_ids = {c.id for c in entities.get("client_company", [])}
        prospect_ids = {p.id for p in entities.get("prospect_company", [])}
        contact_ids = {c.id for c in entities.get("contact", [])}
        campaign_ids = {c.id for c in entities.get("campaign", [])}
        call_ids = {c.id for c in entities.get("call_record", [])}
        template_ids = {t.id for t in entities.get("followup_template", [])}
        
        # Prospect -> Client (via tenant_id, not direct FK in model)
        # Contact -> Prospect
        for contact in entities.get("contact", []):
            if contact.prospect_company_id and contact.prospect_company_id not in prospect_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="contact",
                    entity_id=contact.id,
                    field="prospect_company_id",
                    message=f"Contact references non-existent prospect {contact.prospect_company_id}",
                ))
        
        # Campaign -> Client (tenant_id)
        for campaign in entities.get("campaign", []):
            if campaign.tenant_id and campaign.tenant_id not in client_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="campaign",
                    entity_id=campaign.id,
                    field="tenant_id",
                    message=f"Campaign references non-existent client {campaign.tenant_id}",
                ))
        
        # Scheduler Job -> Campaign, Contact
        for job in entities.get("scheduler_job", []):
            if job.campaign_id and job.campaign_id not in campaign_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="scheduler_job",
                    entity_id=job.id,
                    field="campaign_id",
                    message=f"Job references non-existent campaign {job.campaign_id}",
                ))
            if job.contact_id and job.contact_id not in contact_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="scheduler_job",
                    entity_id=job.id,
                    field="contact_id",
                    message=f"Job references non-existent contact {job.contact_id}",
                ))
        
        # Call Record -> Campaign, Contact
        for call in entities.get("call_record", []):
            if call.campaign_id and call.campaign_id not in campaign_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="call_record",
                    entity_id=call.id,
                    field="campaign_id",
                    message=f"Call references non-existent campaign {call.campaign_id}",
                ))
            if call.contact_id and call.contact_id not in contact_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="call_record",
                    entity_id=call.id,
                    field="contact_id",
                    message=f"Call references non-existent contact {call.contact_id}",
                ))
        
        # FollowUp Task -> Template, Campaign, Contact
        for task in entities.get("followup_task", []):
            if task.template_id and task.template_id not in template_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="followup_task",
                    entity_id=task.id,
                    field="template_id",
                    message=f"Task references non-existent template {task.template_id}",
                ))
            if task.campaign_id and task.campaign_id not in campaign_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="followup_task",
                    entity_id=task.id,
                    field="campaign_id",
                    message=f"Task references non-existent campaign {task.campaign_id}",
                ))
            if task.contact_id and task.contact_id not in contact_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="followup_task",
                    entity_id=task.id,
                    field="contact_id",
                    message=f"Task references non-existent contact {task.contact_id}",
                ))
        
        # Consent -> Contact
        for consent in entities.get("consent_record", []):
            if consent.contact_id and consent.contact_id not in contact_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="consent_record",
                    entity_id=consent.id,
                    field="contact_id",
                    message=f"Consent references non-existent contact {consent.contact_id}",
                ))
        
        # Escalation -> Contact (customer_id)
        for esc in entities.get("escalation_record", []):
            if esc.customer_id and esc.customer_id not in contact_ids:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="fk_constraint",
                    entity="escalation_record",
                    entity_id=esc.id,
                    field="customer_id",
                    message=f"Escalation references non-existent contact {esc.customer_id}",
                ))
    
    async def _validate_business_rules(self, entities: Dict) -> None:
        """Validate business rule compliance."""
        print("  Checking business rules...")
        
        # Campaign status transitions
        valid_statuses = {"DRAFT", "ACTIVE", "PAUSED", "COMPLETED", "CANCELLED"}
        for campaign in entities.get("campaign", []):
            if campaign.status not in valid_statuses:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="business_rule",
                    entity="campaign",
                    entity_id=campaign.id,
                    field="status",
                    message=f"Invalid campaign status: {campaign.status}",
                ))
        
        # Job status valid values
        valid_job_statuses = {"PENDING", "QUEUED", "RUNNING", "COMPLETED", "FAILED", "STALE"}
        for job in entities.get("scheduler_job", []):
            if job.status not in valid_job_statuses:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="business_rule",
                    entity="scheduler_job",
                    entity_id=job.id,
                    field="status",
                    message=f"Invalid job status: {job.status}",
                ))
        
        # Call outcome valid values
        valid_outcomes = {"COMPLETED", "FAILED", "CANCELLED", "ESCALATED", "BUSY", "UNANSWERED", "REJECTED", "TIMEOUT", "UNKNOWN"}
        for call in entities.get("call_record", []):
            if call.outcome not in valid_outcomes:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="business_rule",
                    entity="call_record",
                    entity_id=call.id,
                    field="outcome",
                    message=f"Invalid call outcome: {call.outcome}",
                ))
        
        # Consent status valid values
        valid_consent = {"GRANTED", "REVOKED", "EXPIRED", "OPTED_OUT", "PENDING_VERIFICATION", "UNKNOWN"}
        for consent in entities.get("consent_record", []):
            if consent.status not in valid_consent:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="business_rule",
                    entity="consent_record",
                    entity_id=consent.id,
                    field="status",
                    message=f"Invalid consent status: {consent.status}",
                ))
        
        # Positive amounts for deals/payments
        for call in entities.get("call_record", []):
            if call.duration_seconds is not None and call.duration_seconds < 0:
                self.report.add_issue(ValidationIssue(
                    severity="ERROR",
                    category="business_rule",
                    entity="call_record",
                    entity_id=call.id,
                    field="duration_seconds",
                    message=f"Negative call duration: {call.duration_seconds}",
                ))
        
        # Campaign dates logical
        for campaign in entities.get("campaign", []):
            # Campaign model doesn't have start_date/end_date fields
            # Check if emergency_stop_at is before created_at (logical error)
            if campaign.emergency_stop_at and campaign.created_at and campaign.emergency_stop_at < campaign.created_at:
                self.report.add_issue(ValidationIssue(
                    severity="WARNING",
                    category="business_rule",
                    entity="campaign",
                    entity_id=campaign.id,
                    field="emergency_stop_at",
                    message="Campaign emergency_stop_at before created_at",
                ))
    
    async def _validate_data_integrity(self, entities: Dict) -> None:
        """Validate data integrity (non-null, formats, ranges)."""
        print("  Checking data integrity...")
        
        # Required fields non-null
        required_fields = {
            "client_company": ["id", "name", "domain"],
            "prospect_company": ["id", "name"],
            "contact": ["id", "prospect_company_id", "name", "phone"],
            "campaign": ["id", "tenant_id", "name", "status"],
            "call_record": ["id", "tenant_id", "call_id", "direction", "outcome"],
            "scheduler_job": ["id", "tenant_id", "campaign_id", "contact_id", "status"],
            "consent_record": ["id", "tenant_id", "contact_id", "status", "channel"],
        }
        
        for entity_name, fields in required_fields.items():
            for entity in entities.get(entity_name, []):
                for field in fields:
                    value = getattr(entity, field, None)
                    if value is None or (isinstance(value, str) and not value.strip()):
                        self.report.add_issue(ValidationIssue(
                            severity="ERROR",
                            category="data_integrity",
                            entity=entity_name,
                            entity_id=entity.id,
                            field=field,
                            message=f"Required field '{field}' is null or empty",
                        ))
        
        # Phone format validation
        import re
        phone_pattern = re.compile(r'^\+?[1-9]\d{1,14}$')
        for contact in entities.get("contact", []):
            if contact.phone and not phone_pattern.match(contact.phone.replace(" ", "").replace("-", "")):
                self.report.add_issue(ValidationIssue(
                    severity="WARNING",
                    category="data_integrity",
                    entity="contact",
                    entity_id=contact.id,
                    field="phone",
                    message=f"Phone format may be invalid: {contact.phone}",
                ))
        
        # Email format validation
        email_pattern = re.compile(r'^[^@]+@[^@]+\.[^@]+$')
        for contact in entities.get("contact", []):
            if contact.email and not email_pattern.match(contact.email):
                self.report.add_issue(ValidationIssue(
                    severity="WARNING",
                    category="data_integrity",
                    entity="contact",
                    entity_id=contact.id,
                    field="email",
                    message=f"Email format may be invalid: {contact.email}",
                ))
    
    async def _validate_orphans(self, entities: Dict) -> None:
        """Find orphaned records (referenced but not reachable)."""
        print("  Checking for orphans...")
        
        # Build reachability from client companies
        client_ids = {c.id for c in entities.get("client_company", [])}
        campaign_ids = {c.id for c in entities.get("campaign", [])}
        contact_ids = {c.id for c in entities.get("contact", [])}
        
        # Prospects without client (via campaigns)
        prospect_ids_in_campaigns = set()
        for campaign in entities.get("campaign", []):
            # Campaigns don't directly reference prospects, but jobs do
            pass
        
        # Jobs for non-existent campaigns
        for job in entities.get("scheduler_job", []):
            if job.campaign_id not in campaign_ids:
                self.report.add_issue(ValidationIssue(
                    severity="WARNING",
                    category="orphan",
                    entity="scheduler_job",
                    entity_id=job.id,
                    field="campaign_id",
                    message=f"Job references campaign that may be unreachable",
                ))
        
        # Calls for non-existent campaigns
        for call in entities.get("call_record", []):
            if call.campaign_id not in campaign_ids:
                self.report.add_issue(ValidationIssue(
                    severity="WARNING",
                    category="orphan",
                    entity="call_record",
                    entity_id=call.id,
                    field="campaign_id",
                    message=f"Call references campaign that may be unreachable",
                ))
        
        # Contacts for non-existent prospects
        prospect_ids = {p.id for p in entities.get("prospect_company", [])}
        for contact in entities.get("contact", []):
            if contact.prospect_company_id not in prospect_ids:
                self.report.add_issue(ValidationIssue(
                    severity="WARNING",
                    category="orphan",
                    entity="contact",
                    entity_id=contact.id,
                    field="prospect_company_id",
                    message=f"Contact references prospect that may be unreachable",
                ))


async def main():
    print("=== Test Data Validator ===\n")
    
    async for db in get_db_session():
        validator = TestDataValidator(db)
        report = await validator.validate_all()
        
        # Print summary
        summary = report.summary()
        print(f"\n=== Validation Summary ===")
        print(f"Total Issues: {summary['total_issues']}")
        print(f"  Errors: {summary['errors']}")
        print(f"  Warnings: {summary['warnings']}")
        print(f"By Category: {summary['by_category']}")
        print(f"By Entity: {summary['by_entity']}")
        print(f"Stats: {summary['stats']}")
        
        # Save report
        report_path = Path("validation_report.json")
        with open(report_path, "w") as f:
            json.dump({
                "summary": summary,
                "issues": [i.to_dict() for i in report.issues],
                "stats": report.stats,
            }, f, indent=2)
        print(f"\nReport saved to {report_path}")
        
        # Exit with error if validation failed
        import sys
        sys.exit(1 if report.has_errors() else 0)
        
        break  # Only first session


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())