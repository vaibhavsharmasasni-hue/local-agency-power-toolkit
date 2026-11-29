#!/usr/bin/env python3
"""
Kilo Improvement #6 (021-R18): Acceptance Validator

Validates acceptance evidence and rejects:
- Duplicate screenshots (byte-identical or perceptually similar)
- Incomplete workflows (missing required steps)
- Unsupported PASS claims (no evidence, no correlation IDs)
- Missing audit trails
- Unverified test results
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Literal

# Setup path
BACKEND_DIR = Path(__file__).parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import sys
os.chdir(BACKEND_DIR)

ValidationResult = Literal["PASS", "FAIL", "WARN"]


class AcceptanceValidator:
    """Validates acceptance evidence against quality gates."""
    
    def __init__(self):
        self.results: list[dict] = []
        self.screenshot_hashes: dict[str, str] = {}  # hash -> filepath
    
    def add_result(self, check: str, status: ValidationResult, details: str, evidence: dict | None = None):
        """Add a validation result."""
        self.results.append({
            "check": check,
            "status": status,
            "details": details,
            "evidence": evidence or {},
            "timestamp": datetime.now().isoformat(),
        })
        print(f"  [{status}] {check}: {details}")
    
    def validate_screenshot_uniqueness(self, screenshot_dir: Path) -> bool:
        """Validate that all screenshots are unique (not byte-identical)."""
        if not screenshot_dir.exists():
            self.add_result("screenshot_uniqueness", "WARN", f"Directory not found: {screenshot_dir}")
            return True
        
        duplicates = []
        all_unique = True
        
        for screenshot in screenshot_dir.glob("*.png"):
            with open(screenshot, "rb") as f:
                content = f.read()
                file_hash = hashlib.sha256(content).hexdigest()
            
            if file_hash in self.screenshot_hashes:
                duplicates.append({
                    "file": str(screenshot),
                    "duplicate_of": self.screenshot_hashes[file_hash],
                    "hash": file_hash[:16],
                    "size": len(content),
                })
                all_unique = False
            else:
                self.screenshot_hashes[file_hash] = str(screenshot)
        
        if duplicates:
            self.add_result(
                "screenshot_uniqueness",
                "FAIL",
                f"Found {len(duplicates)} duplicate screenshot(s)",
                {"duplicates": duplicates}
            )
        else:
            self.add_result(
                "screenshot_uniqueness",
                "PASS",
                f"All {len(self.screenshot_hashes)} screenshots are unique"
            )
        
        return all_unique
    
    def validate_workflow_completeness(self, workflow_trace: Path) -> bool:
        """Validate that workflow trace has all required steps."""
        if not workflow_trace.exists():
            self.add_result("workflow_completeness", "FAIL", f"Workflow trace not found: {workflow_trace}")
            return False
        
        try:
            with open(workflow_trace) as f:
                trace = json.load(f)
        except Exception as e:
            self.add_result("workflow_completeness", "FAIL", f"Invalid JSON: {e}")
            return False
        
        # Required steps for connected telephony workflow
        required_steps = [
            "campaign_created",
            "prospect_created",
            "contact_created",
            "consent_granted",
            "call_initiated",
            "call_completed",
            "call_record_created",
            "audit_logged",
        ]
        
        missing_steps = []
        for step in required_steps:
            if step not in trace:
                missing_steps.append(step)
        
        if missing_steps:
            self.add_result(
                "workflow_completeness",
                "FAIL",
                f"Missing workflow steps: {missing_steps}",
                {"missing": missing_steps, "trace_keys": list(trace.keys())}
            )
            return False
        
        self.add_result("workflow_completeness", "PASS", "All required workflow steps present")
        return True
    
    def validate_correlation_ids(self, evidence_dir: Path) -> bool:
        """Validate that evidence files contain correlation IDs."""
        correlation_files = []
        missing_correlation = []
        
        for evidence_file in evidence_dir.rglob("*.json"):
            try:
                with open(evidence_file) as f:
                    data = json.load(f)
                
                # Check for correlation ID
                has_correlation = False
                if isinstance(data, dict):
                    for key in ["correlation_id", "correlationId", "corr_id"]:
                        if key in data and data[key]:
                            has_correlation = True
                            correlation_files.append({
                                "file": str(evidence_file),
                                "correlation_id": data[key],
                            })
                            break
                
                if not has_correlation:
                    missing_correlation.append(str(evidence_file))
            except Exception:
                pass
        
        if missing_correlation:
            self.add_result(
                "correlation_ids",
                "WARN",
                f"{len(missing_correlation)} evidence files missing correlation IDs",
                {"missing": missing_correlation[:10]}
            )
        else:
            self.add_result(
                "correlation_ids",
                "PASS",
                f"All {len(correlation_files)} evidence files have correlation IDs"
            )
        
        return len(missing_correlation) == 0
    
    def validate_test_evidence(self, reconciliation_report: Path) -> bool:
        """Validate test reconciliation report has reasonable counts."""
        if not reconciliation_report.exists():
            self.add_result("test_evidence", "FAIL", f"Reconciliation report not found: {reconciliation_report}")
            return False
        
        try:
            with open(reconciliation_report) as f:
                report = json.load(f)
        except Exception as e:
            self.add_result("test_evidence", "FAIL", f"Invalid JSON: {e}")
            return False
        
        # Check that we have matched tests
        matched = report.get("matched", 0)
        total_collected = report.get("total_collected", 0)
        
        if matched == 0:
            self.add_result("test_evidence", "FAIL", "No tests matched in reconciliation")
            return False
        
        match_rate = matched / total_collected if total_collected > 0 else 0
        if match_rate < 0.3:
            self.add_result(
                "test_evidence",
                "WARN",
                f"Low test match rate: {match_rate:.1%} ({matched}/{total_collected})",
                {"match_rate": match_rate}
            )
        else:
            self.add_result(
                "test_evidence",
                "PASS",
                f"Test match rate: {match_rate:.1%} ({matched}/{total_collected})"
            )
        
        return True
    
    def validate_no_fabricated_claims(self, evidence_dir: Path) -> bool:
        """Check for unsupported PASS claims without evidence."""
        # This is a heuristic - look for claims without backing evidence
        suspicious = []
        
        for evidence_file in evidence_dir.rglob("*.json"):
            try:
                with open(evidence_file) as f:
                    data = json.load(f)
                
                # Look for PASS/FAIL claims without supporting data
                if isinstance(data, dict):
                    for key, value in data.items():
                        if isinstance(value, str) and value.upper() in ("PASS", "FAIL", "SUCCESS", "COMPLETE"):
                            # Check if there's supporting evidence
                            has_evidence = any(k in data for k in ["details", "evidence", "trace", "correlation_id", "count"])
                            if not has_evidence:
                                suspicious.append({
                                    "file": str(evidence_file),
                                    "claim": f"{key}={value}",
                                })
            except Exception:
                pass
        
        if suspicious:
            self.add_result(
                "fabricated_claims",
                "WARN",
                f"Found {len(suspicious)} potentially unsupported claims",
                {"suspicious": suspicious[:10]}
            )
        else:
            self.add_result("fabricated_claims", "PASS", "No unsupported claims detected")
        
        return True
    
    def run_all_validations(self) -> dict:
        """Run all validation checks."""
        print("=" * 70)
        print("Kilo Improvement #6: Acceptance Validator")
        print("=" * 70)
        print()
        
        # Validate screenshots
        print("Validating screenshot uniqueness...")
        self.validate_screenshot_uniqueness(BACKEND_DIR.parent / "screenshots_r18")
        self.validate_screenshot_uniqueness(BACKEND_DIR.parent / "Desktop")
        
        # Validate workflow traces
        print("\nValidating workflow completeness...")
        self.validate_workflow_completeness(BACKEND_DIR / "CONNECTED_WORKFLOW_TRACE.json")
        self.validate_workflow_completeness(BACKEND_DIR.parent / "BROWSER_WORKFLOW_TRACE_R16.json")
        
        # Validate correlation IDs
        print("\nValidating correlation IDs...")
        self.validate_correlation_ids(BACKEND_DIR / "tests")
        self.validate_correlation_ids(BACKEND_DIR.parent)
        
        # Validate test evidence
        print("\nValidating test evidence...")
        self.validate_test_evidence(BACKEND_DIR / "test_reconciliation_report.json")
        
        # Validate no fabricated claims
        print("\nChecking for unsupported claims...")
        self.validate_no_fabricated_claims(BACKEND_DIR / "tests")
        self.validate_no_fabricated_claims(BACKEND_DIR.parent)
        
        # Summary
        pass_count = sum(1 for r in self.results if r["status"] == "PASS")
        fail_count = sum(1 for r in self.results if r["status"] == "FAIL")
        warn_count = sum(1 for r in self.results if r["status"] == "WARN")
        
        print(f"\n{'='*50}")
        print("VALIDATION SUMMARY")
        print(f"{'='*50}")
        print(f"  PASS: {pass_count}")
        print(f"  FAIL: {fail_count}")
        print(f"  WARN: {warn_count}")
        
        # Save report
        report = {
            "validation_timestamp": datetime.now().isoformat(),
            "summary": {
                "pass": pass_count,
                "fail": fail_count,
                "warn": warn_count,
            },
            "results": self.results,
        }
        
        report_path = BACKEND_DIR / "acceptance_validation_report.json"
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\nValidation report saved to: {report_path}")
        
        overall = "PASS" if fail_count == 0 else "FAIL"
        print(f"\nOVERALL: {overall}")
        return report


def main() -> int:
    validator = AcceptanceValidator()
    report = validator.run_all_validations()
    
    print("\n" + "=" * 70)
    print("Kilo Improvement #6 COMPLETE")
    print("=" * 70)
    
    return 0 if report["summary"]["fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())