#!/usr/bin/env python3
"""
Kilo Upgrade #22: Schema Drift Detector
Detects divergence between Pydantic schemas and SQLAlchemy models.
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from typing import Dict, List, Set

BACKEND_DIR = Path(__file__).parent.parent


def extract_pydantic_fields(file_path: Path) -> Dict[str, Set[str]]:
    """Extract field names from Pydantic models in a file."""
    models = {}
    try:
        content = file_path.read_text()
        tree = ast.parse(content)
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                # Check if it inherits from BaseModel
                is_pydantic = False
                for base in node.bases:
                    if isinstance(base, ast.Name) and 'BaseModel' in base.id:
                        is_pydantic = True
                    elif isinstance(base, ast.Attribute) and 'BaseModel' in base.attr:
                        is_pydantic = True
                
                if is_pydantic:
                    fields = set()
                    for item in node.body:
                        if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                            field_name = item.target.id
                            if not field_name.startswith('_'):
                                fields.add(field_name)
                        elif isinstance(item, ast.Assign):
                            for target in item.targets:
                                if isinstance(target, ast.Name) and not target.id.startswith('_'):
                                    # Could be a Field() assignment
                                    if isinstance(item.value, ast.Call) and hasattr(item.value.func, 'id'):
                                        if 'Field' in item.value.func.id:
                                            fields.add(target.id)
                    
                    if fields:
                        models[node.name] = fields
    except Exception:
        pass
    return models


def extract_sqlalchemy_fields(file_path: Path) -> Dict[str, Set[str]]:
    """Extract column names from SQLAlchemy models in a file."""
    models = {}
    try:
        content = file_path.read_text()
        tree = ast.parse(content)
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                # Check if it inherits from Base
                is_sqlalchemy = False
                for base in node.bases:
                    if isinstance(base, ast.Name) and base.id == 'Base':
                        is_sqlalchemy = True
                
                if is_sqlalchemy:
                    fields = set()
                    for item in node.body:
                        if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                            field_name = item.target.id
                            if not field_name.startswith('_'):
                                # Check if it's a Mapped column
                                if isinstance(item.annotation, ast.Subscript):
                                    if isinstance(item.annotation.value, ast.Name):
                                        if item.annotation.value.id == 'Mapped':
                                            fields.add(field_name)
                        elif isinstance(item, ast.Assign):
                            for target in item.targets:
                                if isinstance(target, ast.Name) and not target.id.startswith('_'):
                                    # Check if it's a mapped_column
                                    if isinstance(item.value, ast.Call):
                                        if hasattr(item.value.func, 'id') and 'mapped_column' in item.value.func.id:
                                            fields.add(target.id)
                                        elif hasattr(item.value.func, 'attr') and 'mapped_column' in item.value.func.attr:
                                            fields.add(target.id)
                    
                    if fields:
                        models[node.name] = fields
    except Exception:
        pass
    return models


def find_schema_files() -> List[Path]:
    """Find all Pydantic schema files."""
    schema_dir = BACKEND_DIR / "app" / "schemas"
    if not schema_dir.exists():
        return []
    return list(schema_dir.rglob("*.py"))


def find_model_files() -> List[Path]:
    """Find all SQLAlchemy model files."""
    model_dir = BACKEND_DIR / "app" / "models"
    if not model_dir.exists():
        return []
    return list(model_dir.rglob("*.py"))


def compare_schemas(pydantic_models: Dict[str, Set[str]], sqlalchemy_models: Dict[str, Set[str]]) -> List[Dict]:
    """Compare Pydantic and SQLAlchemy models for drift."""
    drifts = []
    
    # Common model name mappings
    name_mappings = {
        'ClientCompanyRead': 'ClientCompany',
        'ProspectCompanyRead': 'ProspectCompany',
        'ContactRead': 'Contact',
        'LeadRead': 'Lead',
        'DealRead': 'Deal',
        'CrmActivityRead': 'CrmActivity',
        'AuditEventRead': 'AuditLog',
        'ResearchJobRead': 'ResearchJob',
        'ResearchCandidateRead': 'ResearchCandidate',
        'ResearchEvidenceRead': 'ResearchEvidence',
        'ResearchReviewRead': 'ResearchReview',
        'BusinessProfileRead': 'BusinessProfile',
        'IdealCustomerProfileRead': 'IdealCustomerProfile',
        'DashboardSummary': 'DashboardConfig',
        'PaymentResponse': 'PaymentTransaction',
        'LedgerEntryResponse': 'RevenueLedgerEntry',
        'SnapshotResponse': 'RevenueLedgerSnapshot',
        'CommissionRuleRead': 'CommissionRule',
        'CommissionCalculationRead': 'CommissionCalculation',
        'SubscriptionPlanRead': 'SubscriptionPlan',
        'CustomerSubscriptionRead': 'CustomerSubscription',
        'InvoiceRead': 'Invoice',
        'RevenueAnalyticsRead': 'RevenueAnalytics',
        'RevenueAttributionRead': 'RevenueAttribution',
        'RecurringRevenueMetricsRead': 'RecurringRevenueMetrics',
        'ConversionMetricsRead': 'ConversionMetrics',
        'DashboardConfigRead': 'DashboardConfig',
        'CallAnalysisRead': 'CallAnalysis',
        'CoachingRecommendationRead': 'CoachingRecommendation',
        'CoachingSessionRead': 'CoachingSession',
    }
    
    for pydantic_name, pydantic_fields in pydantic_models.items():
        sqlalchemy_name = name_mappings.get(pydantic_name, pydantic_name.replace('Read', '').replace('Response', ''))
        
        if sqlalchemy_name in sqlalchemy_models:
            sqlalchemy_fields = sqlalchemy_models[sqlalchemy_name]
            
            # Fields in Pydantic but not in SQLAlchemy
            only_in_pydantic = pydantic_fields - sqlalchemy_fields
            # Fields in SQLAlchemy but not in Pydantic
            only_in_sqlalchemy = sqlalchemy_fields - pydantic_fields
            
            # Filter out common fields that are expected to differ
            ignore_fields = {'id', 'created_at', 'updated_at', 'timestamp', 'integrity_hash'}
            only_in_pydantic = only_in_pydantic - ignore_fields
            only_in_sqlalchemy = only_in_sqlalchemy - ignore_fields
            
            if only_in_pydantic or only_in_sqlalchemy:
                drifts.append({
                    "pydantic_model": pydantic_name,
                    "sqlalchemy_model": sqlalchemy_name,
                    "only_in_pydantic": sorted(list(only_in_pydantic)),
                    "only_in_sqlalchemy": sorted(list(only_in_sqlalchemy)),
                    "drift_severity": "HIGH" if (only_in_pydantic and only_in_sqlalchemy) else "MEDIUM"
                })
    
    return drifts


def main() -> int:
    print("Running Schema Drift Detector...")
    
    # Extract Pydantic models
    pydantic_models = {}
    for schema_file in find_schema_files():
        models = extract_pydantic_fields(schema_file)
        pydantic_models.update(models)
    
    # Extract SQLAlchemy models
    sqlalchemy_models = {}
    for model_file in find_model_files():
        models = extract_sqlalchemy_fields(model_file)
        sqlalchemy_models.update(models)
    
    print(f"Found {len(pydantic_models)} Pydantic models")
    print(f"Found {len(sqlalchemy_models)} SQLAlchemy models")
    
    # Compare
    drifts = compare_schemas(pydantic_models, sqlalchemy_models)
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "total_pydantic_models": len(pydantic_models),
        "total_sqlalchemy_models": len(sqlalchemy_models),
        "total_drifts": len(drifts),
        "drifts": drifts
    }
    
    # Save report
    report_path = BACKEND_DIR / "schema_drift_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"Schema drift report saved to: {report_path}")
    print(f"Total drifts detected: {len(drifts)}")
    
    for drift in drifts:
        print(f"  - {drift['pydantic_model']} <-> {drift['sqlalchemy_model']}: "
              f"Pydantic-only={drift['only_in_pydantic']}, "
              f"SQLAlchemy-only={drift['only_in_sqlalchemy']}")
    
    # Print JSON for the upgrade script
    print(json.dumps(report))
    
    return 0


if __name__ == "__main__":
    from datetime import datetime
    sys.exit(main())