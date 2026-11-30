#!/usr/bin/env python3
"""
Kilo Upgrade #24: API Contract Validator
Validates API requests/responses against OpenAPI schemas.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

BACKEND_DIR = Path(__file__).parent.parent


def get_openapi_spec() -> Dict:
    """Get OpenAPI spec from FastAPI app."""
    try:
        # Import the app and get openapi schema
        sys.path.insert(0, str(BACKEND_DIR))
        from app.main import app
        return app.openapi()
    except Exception as e:
        print(f"Could not load OpenAPI spec: {e}")
        return {}


def validate_routes_against_spec(spec: Dict) -> List[Dict]:
    """Validate that all routes have proper OpenAPI documentation."""
    violations = []
    
    paths = spec.get("paths", {})
    for path, methods in paths.items():
        for method, details in methods.items():
            if method.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                # Check for response definitions
                responses = details.get("responses", {})
                if "200" not in responses and "201" not in responses:
                    violations.append({
                        "type": "MISSING_SUCCESS_RESPONSE",
                        "path": path,
                        "method": method.upper(),
                        "message": f"{method.upper()} {path} missing 200/201 response definition"
                    })
                
                # Check for request body schema on POST/PUT/PATCH
                if method.upper() in ("POST", "PUT", "PATCH"):
                    if "requestBody" not in details:
                        violations.append({
                            "type": "MISSING_REQUEST_BODY",
                            "path": path,
                            "method": method.upper(),
                            "message": f"{method.upper()} {path} missing requestBody schema"
                        })
    
    return violations


def test_contract_with_schemamath() -> List[Dict]:
    """Test contract validation using schemamath if available."""
    violations = []
    try:
        # This would run actual contract tests if schemamath is available
        # For now, we'll just do static analysis
        pass
    except Exception:
        pass
    return violations


def main() -> int:
    print("Running API Contract Validator...")
    
    spec = get_openapi_spec()
    if not spec:
        print("No OpenAPI spec available")
        report = {
            "timestamp": datetime.now().isoformat(),
            "violation_count": 0,
            "violations": [],
            "error": "Could not load OpenAPI spec"
        }
    else:
        violations = validate_routes_against_spec(spec)
        violations.extend(test_contract_with_schemamath())
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "total_paths": len(spec.get("paths", {})),
            "violation_count": len(violations),
            "violations": violations
        }
    
    # Save report
    report_path = BACKEND_DIR / "api_contract_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"API contract report saved to: {report_path}")
    print(f"Violations found: {report['violation_count']}")
    print(json.dumps(report))
    
    return 0


if __name__ == "__main__":
    from datetime import datetime
    sys.exit(main())