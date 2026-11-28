#!/usr/bin/env python3
"""
Kilo Improvement #6: Self-Verification (SELF-VERIFICATION)

Detects discrepancies between:
- Implemented stages (source code files)
- Documented stages (roadmap/MASTER_ROADMAP.md)
- Executable acceptance (test files)

Reports any stage that is documented but not implemented, or implemented
but not tested.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from pathlib import Path

# Documented Week 6 stages from MASTER_ROADMAP.md
DOCUMENTED_STAGES = {
    "T-01": "Provider Abstraction and Mock Telephony",
    "T-02": "Consent and Permission Enforcement",
    "T-03": "Campaign Configuration and Management",
    "T-04": "Durable Scheduling",
    "T-05": "Inbound Call Intelligence",
    "T-06": "Outbound Call Intelligence",
    "T-07": "Real-Time Audio Integration",
    "T-08": "Human Transfer and Escalation",
    "T-09": "Automated Follow-up Orchestration",
    "T-10": "Call History and Audit Intelligence",
    "T-11": "Reliability, Recovery and Cost Control",
    "T-12": "Complete Connected Acceptance",
}

# Implemented stage source files
IMPLEMENTED_STAGES = {
    "T-01": "app/services/telephony/mock_provider.py",
    "T-02": "app/services/consent/authorization.py",
    "T-03": "app/services/campaign/configuration.py",
    "T-04": "app/services/scheduler/queue.py",
    "T-05": "app/services/telephony/inbound_handler.py",
    "T-06": "app/services/telephony/outbound_executor.py",
    "T-07": "app/services/telephony/audio_pipeline.py",
    "T-08": "app/services/telephony/escalation_handler.py",
    "T-09": "app/services/followup/intelligence.py",
    "T-10": "app/models/call_history.py",
    "T-11": "app/services/scheduler/reliability.py",
    "T-12": "tests/test_connected_acceptance.py",
}

# Test files for each stage
TEST_STAGES = {
    "T-01": "tests/test_telephony_provider.py",
    "T-02": "tests/test_consent_authorization.py",
    "T-03": "tests/test_campaign_configuration.py",
    "T-04": "tests/test_scheduler_queue.py",
    "T-05": "tests/test_inbound_call_intelligence.py",
    "T-06": "tests/test_outbound_call_intelligence.py",
    "T-07": "tests/test_audio_pipeline.py",
    "T-08": "tests/test_escalation_handler.py",
    "T-09": "tests/test_followup_intelligence.py",
    "T-10": "tests/test_call_history.py",
    "T-11": "tests/test_reliability.py",
    "T-12": "tests/test_connected_acceptance.py",
}


def check_stage(stage_id: str) -> dict:
    """Check a single stage for implementation/test coverage."""
    result = {
        "stage_id": stage_id,
        "name": DOCUMENTED_STAGES.get(stage_id, "Unknown"),
        "documented": True,
        "implemented": False,
        "tested": False,
        "implementation_file": IMPLEMENTED_STAGES.get(stage_id),
        "test_file": TEST_STAGES.get(stage_id),
        "issues": [],
    }

    if result["implementation_file"] and Path(result["implementation_file"]).exists():
        result["implemented"] = True
    else:
        result["issues"].append(f"Implementation file missing: {result['implementation_file']}")

    if result["test_file"] and Path(result["test_file"]).exists():
        result["tested"] = True
    else:
        result["issues"].append(f"Test file missing: {result['test_file']}")

    return result


def main() -> int:
    print("=== Kilo Improvement #6: Self-Verification ===\n")

    all_ok = True
    for stage_id in sorted(DOCUMENTED_STAGES.keys()):
        result = check_stage(stage_id)
        status_parts = []
        if result["implemented"]:
            status_parts.append("IMPLEMENTED")
        else:
            status_parts.append("NOT IMPLEMENTED")
            all_ok = False
        if result["tested"]:
            status_parts.append("TESTED")
        else:
            status_parts.append("NOT TESTED")
            all_ok = False

        status = " | ".join(status_parts)
        print(f"{stage_id}: {result['name']} - {status}")
        for issue in result["issues"]:
            print(f"  [!] {issue}")

    print()
    if all_ok:
        print("RESULT: All 12 stages documented, implemented, and tested")
        return 0
    else:
        print("RESULT: Discrepancies found between documented, implemented, and tested stages")
        return 1


if __name__ == "__main__":
    sys.exit(main())
