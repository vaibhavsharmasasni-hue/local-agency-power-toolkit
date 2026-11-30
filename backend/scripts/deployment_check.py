#!/usr/bin/env python3
"""
Kilo Improvement #12 (022-R1): Deployment Readiness Checker

Validates deployment readiness: migrations, config, secrets, health checks.
Ensures all pre-deployment requirements are met before release.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
from collections import defaultdict


@dataclass
class DeploymentCheck:
    """Represents a single deployment readiness check."""
    name: str
    category: str  # migrations, config, secrets, health, security, performance
    status: str  # PASS, FAIL, WARN, SKIP
    message: str
    details: Optional[str] = None
    fix_hint: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "category": self.category,
            "status": self.status,
            "message": self.message,
            "details": self.details,
            "fix_hint": self.fix_hint,
        }


@dataclass
class DeploymentReport:
    """Aggregated deployment readiness report."""
    checks: List[DeploymentCheck] = field(default_factory=list)
    environment: str = "unknown"
    
    def add_check(self, check: DeploymentCheck) -> None:
        self.checks.append(check)
    
    def get_failed(self) -> List[DeploymentCheck]:
        return [c for c in self.checks if c.status == "FAIL"]
    
    def get_warnings(self) -> List[DeploymentCheck]:
        return [c for c in self.checks if c.status == "WARN"]
    
    def summary(self) -> Dict:
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c.status == "PASS")
        failed = sum(1 for c in self.checks if c.status == "FAIL")
        warned = sum(1 for c in self.checks if c.status == "WARN")
        skipped = sum(1 for c in self.checks if c.status == "SKIP")
        
        by_category = defaultdict(lambda: {"pass": 0, "fail": 0, "warn": 0, "skip": 0})
        for c in self.checks:
            by_category[c.category][c.status.lower()] += 1
        
        return {
            "environment": self.environment,
            "total_checks": total,
            "passed": passed,
            "failed": failed,
            "warnings": warned,
            "skipped": skipped,
            "ready": failed == 0,
            "by_category": dict(by_category),
        }


class DeploymentChecker:
    """Comprehensive deployment readiness checker."""
    
    def __init__(self, project_root: Path, environment: str = "development"):
        self.project_root = project_root
        self.environment = environment
        self.report = DeploymentReport(environment=environment)
    
    def run_all(self) -> DeploymentReport:
        """Run all deployment checks."""
        print(f"Running deployment readiness checks for {self.environment}...")
        
        self._check_migrations()
        self._check_config()
        self._check_secrets()
        self._check_health_endpoints()
        self._check_security()
        self._check_dependencies()
        self._check_database()
        self._check_static_assets()
        
        return self.report
    
    def _check_migrations(self) -> None:
        """Check database migration status."""
        print("  Checking migrations...")
        
        # Check migration files exist
        migrations_dir = self.project_root / "backend" / "app" / "migrations"
        if not migrations_dir.exists():
            self.report.add_check(DeploymentCheck(
                name="migrations_directory",
                category="migrations",
                status="FAIL",
                message="Migrations directory not found",
                details=f"Expected at {migrations_dir}",
                fix_hint="Create migrations directory and initial schema",
            ))
            return
        
        migration_files = list(migrations_dir.glob("*.sql"))
        if not migration_files:
            self.report.add_check(DeploymentCheck(
                name="migration_files",
                category="migrations",
                status="FAIL",
                message="No migration files found",
                details="Migrations directory is empty",
                fix_hint="Add migration SQL files",
            ))
            return
        
        # Check migration numbering sequence
        versions = []
        for f in migration_files:
            try:
                version = int(f.name.split("_")[0])
                versions.append(version)
            except (ValueError, IndexError):
                self.report.add_check(DeploymentCheck(
                    name="migration_naming",
                    category="migrations",
                    status="WARN",
                    message=f"Migration file has invalid naming: {f.name}",
                    details="Expected format: NNN_description.sql",
                    fix_hint="Rename file to follow convention",
                ))
        
        if versions:
            versions.sort()
            expected = list(range(1, max(versions) + 1))
            missing = set(expected) - set(versions)
            if missing:
                self.report.add_check(DeploymentCheck(
                    name="migration_sequence",
                    category="migrations",
                    status="WARN",
                    message=f"Missing migration versions: {sorted(missing)}",
                    details="Migration sequence has gaps",
                    fix_hint="Ensure all migrations are created in sequence",
                ))
        
        self.report.add_check(DeploymentCheck(
            name="migration_files_exist",
            category="migrations",
            status="PASS",
            message=f"Found {len(migration_files)} migration files",
            details=f"Versions: {versions[:10]}{'...' if len(versions) > 10 else ''}",
        ))
    
    def _check_config(self) -> None:
        """Check configuration files and environment variables."""
        print("  Checking configuration...")
        
        # Check required config files
        config_files = {
            "backend/.env.example": "Environment template",
            "backend/app/core/config.py": "Config module",
        }
        
        for path, desc in config_files.items():
            full_path = self.project_root / path
            if full_path.exists():
                self.report.add_check(DeploymentCheck(
                    name=f"config_{path.replace('/', '_').replace('.', '_')}",
                    category="config",
                    status="PASS",
                    message=f"{desc} found",
                    details=str(full_path),
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name=f"config_{path.replace('/', '_').replace('.', '_')}",
                    category="config",
                    status="FAIL" if "example" not in path else "WARN",
                    message=f"{desc} missing",
                    details=f"Expected at {full_path}",
                    fix_hint=f"Create {path}",
                ))
        
        # Check critical environment variables
        required_env = [
            "DATABASE_URL",
            "SECRET_KEY",
            "CSRF_SECRET",
            "QA_REVIEWER_PASSWORD",
        ]
        
        for var in required_env:
            value = os.environ.get(var)
            if value:
                self.report.add_check(DeploymentCheck(
                    name=f"env_{var}",
                    category="config",
                    status="PASS",
                    message=f"Environment variable {var} is set",
                    details=f"Length: {len(value)} chars",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name=f"env_{var}",
                    category="config",
                    status="FAIL" if var != "QA_REVIEWER_PASSWORD" else "WARN",
                    message=f"Required environment variable {var} not set",
                    fix_hint=f"Set {var} in environment or .env file",
                ))
    
    def _check_secrets(self) -> None:
        """Check for hardcoded secrets in codebase."""
        print("  Checking for secrets...")
        
        # Patterns that indicate secrets
        secret_patterns = [
            (r'password\s*=\s*["\'][^"\']{8,}["\']', "Hardcoded password"),
            (r'api_key\s*=\s*["\'][^"\']{16,}["\']', "Hardcoded API key"),
            (r'secret\s*=\s*["\'][^"\']{16,}["\']', "Hardcoded secret"),
            (r'token\s*=\s*["\'][^"\']{16,}["\']', "Hardcoded token"),
            (r'AWS_ACCESS_KEY_ID\s*=', "AWS credentials"),
            (r'AWS_SECRET_ACCESS_KEY\s*=', "AWS credentials"),
        ]
        
        issues_found = 0
        for py_file in self.project_root.rglob("*.py"):
            if "__pycache__" in str(py_file) or ".pyc" in str(py_file):
                continue
            try:
                content = py_file.read_text()
                for pattern, desc in secret_patterns:
                    import re
                    matches = re.findall(pattern, content, re.IGNORECASE)
                    if matches:
                        # Filter out environment variable usage
                        for match in matches:
                            if "os.environ" not in match and "environ.get" not in match:
                                issues_found += 1
                                self.report.add_check(DeploymentCheck(
                                    name=f"secret_{py_file.name}_{issues_found}",
                                    category="secrets",
                                    status="FAIL",
                                    message=f"{desc} detected in {py_file.relative_to(self.project_root)}",
                                    details=f"Pattern: {pattern}",
                                    fix_hint="Move secret to environment variable or secret manager",
                                ))
            except Exception:
                pass
        
        if issues_found == 0:
            self.report.add_check(DeploymentCheck(
                name="no_hardcoded_secrets",
                category="secrets",
                status="PASS",
                message="No hardcoded secrets detected",
            ))
    
    def _check_health_endpoints(self) -> None:
        """Check health endpoint availability."""
        print("  Checking health endpoints...")
        
        # Check if health endpoint is defined
        main_py = self.project_root / "backend" / "app" / "main.py"
        if main_py.exists():
            content = main_py.read_text()
            if "@app.get(\"/health\")" in content or '"/health"' in content:
                self.report.add_check(DeploymentCheck(
                    name="health_endpoint_defined",
                    category="health",
                    status="PASS",
                    message="Health endpoint defined in main.py",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name="health_endpoint_defined",
                    category="health",
                    status="FAIL",
                    message="Health endpoint not found in main.py",
                    fix_hint="Add /health endpoint for load balancer checks",
                ))
        
        # Check readiness endpoint
        if main_py.exists():
            content = main_py.read_text()
            if "readiness" in content.lower() or "/ready" in content:
                self.report.add_check(DeploymentCheck(
                    name="readiness_endpoint",
                    category="health",
                    status="PASS",
                    message="Readiness endpoint found",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name="readiness_endpoint",
                    category="health",
                    status="WARN",
                    message="No readiness endpoint found",
                    fix_hint="Consider adding /ready endpoint for k8s readiness probes",
                ))
    
    def _check_security(self) -> None:
        """Check security configurations."""
        print("  Checking security...")
        
        # CORS configuration
        main_py = self.project_root / "backend" / "app" / "main.py"
        if main_py.exists():
            content = main_py.read_text()
            if "CORSMiddleware" in content:
                if "allow_origins" in content and "*" not in content:
                    self.report.add_check(DeploymentCheck(
                        name="cors_configured",
                        category="security",
                        status="PASS",
                        message="CORS configured with specific origins",
                    ))
                elif "*" in content:
                    self.report.add_check(DeploymentCheck(
                        name="cors_configured",
                        category="security",
                        status="FAIL",
                        message="CORS allows all origins (*)",
                        fix_hint="Restrict CORS to specific trusted origins",
                    ))
                else:
                    self.report.add_check(DeploymentCheck(
                        name="cors_configured",
                        category="security",
                        status="WARN",
                        message="CORS middleware found but configuration unclear",
                    ))
        
        # Rate limiting
        if main_py and main_py.exists():
            content = main_py.read_text()
            if "SlowAPIMiddleware" in content or "rate_limit" in content.lower():
                self.report.add_check(DeploymentCheck(
                    name="rate_limiting",
                    category="security",
                    status="PASS",
                    message="Rate limiting middleware configured",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name="rate_limiting",
                    category="security",
                    status="WARN",
                    message="No rate limiting detected",
                    fix_hint="Add rate limiting for API protection",
                ))
        
        # HTTPS enforcement
        if main_py and main_py.exists():
            content = main_py.read_text()
            if "HTTPSRedirectMiddleware" in content or "force_https" in content.lower():
                self.report.add_check(DeploymentCheck(
                    name="https_enforcement",
                    category="security",
                    status="PASS",
                    message="HTTPS enforcement configured",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name="https_enforcement",
                    category="security",
                    status="WARN",
                    message="HTTPS enforcement not detected",
                    fix_hint="Add HTTPSRedirectMiddleware for production",
                ))
    
    def _check_dependencies(self) -> None:
        """Check dependencies for vulnerabilities and freshness."""
        print("  Checking dependencies...")
        
        # Check requirements files
        req_files = [
            self.project_root / "backend" / "requirements.txt",
            self.project_root / "backend" / "requirements-dev.txt",
        ]
        
        for req_file in req_files:
            if req_file.exists():
                self.report.add_check(DeploymentCheck(
                    name=f"deps_{req_file.name}",
                    category="dependencies",
                    status="PASS",
                    message=f"Requirements file found: {req_file.name}",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name=f"deps_{req_file.name}",
                    category="dependencies",
                    status="WARN",
                    message=f"Requirements file missing: {req_file.name}",
                ))
        
        # Check for pinned versions
        for req_file in req_files:
            if req_file.exists():
                content = req_file.read_text()
                lines = [l.strip() for l in content.splitlines() if l.strip() and not l.startswith("#")]
                unpinned = [l for l in lines if "==" not in l and ">=" not in l and "<=" not in l and "~=" not in l]
                if unpinned:
                    self.report.add_check(DeploymentCheck(
                        name=f"deps_pinned_{req_file.name}",
                        category="dependencies",
                        status="WARN",
                        message=f"{len(unpinned)} unpinned dependencies in {req_file.name}",
                        details=f"Unpinned: {unpinned[:5]}",
                        fix_hint="Pin all dependencies to specific versions",
                    ))
                else:
                    self.report.add_check(DeploymentCheck(
                        name=f"deps_pinned_{req_file.name}",
                        category="dependencies",
                        status="PASS",
                        message="All dependencies pinned",
                    ))
    
    def _check_database(self) -> None:
        """Check database configuration."""
        print("  Checking database...")
        
        # Check DATABASE_URL format
        db_url = os.environ.get("DATABASE_URL", "")
        if db_url:
            if db_url.startswith("sqlite://"):
                if self.environment == "production":
                    self.report.add_check(DeploymentCheck(
                        name="database_engine",
                        category="database",
                        status="FAIL",
                        message="SQLite used in production",
                        fix_hint="Use PostgreSQL for production",
                    ))
                else:
                    self.report.add_check(DeploymentCheck(
                        name="database_engine",
                        category="database",
                        status="PASS",
                        message=f"Database: SQLite (development)",
                    ))
            elif db_url.startswith("postgresql://"):
                self.report.add_check(DeploymentCheck(
                    name="database_engine",
                    category="database",
                    status="PASS",
                    message="Database: PostgreSQL",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name="database_engine",
                    category="database",
                    status="WARN",
                    message=f"Unknown database engine: {db_url.split(':')[0]}",
                ))
        else:
            self.report.add_check(DeploymentCheck(
                name="database_url",
                category="database",
                status="FAIL",
                message="DATABASE_URL not set",
                fix_hint="Set DATABASE_URL environment variable",
            ))
        
        # Check connection pool settings
        config_py = self.project_root / "backend" / "app" / "core" / "config.py"
        if config_py.exists():
            content = config_py.read_text()
            if "pool_size" in content or "max_overflow" in content:
                self.report.add_check(DeploymentCheck(
                    name="connection_pool",
                    category="database",
                    status="PASS",
                    message="Connection pool settings configured",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name="connection_pool",
                    category="database",
                    status="WARN",
                    message="No connection pool settings found",
                    fix_hint="Configure pool_size and max_overflow for production",
                ))
    
    def _check_static_assets(self) -> None:
        """Check frontend build assets."""
        print("  Checking static assets...")
        
        # Check if frontend build exists
        dist_dir = self.project_root / "frontend" / "dist"
        if dist_dir.exists():
            self.report.add_check(DeploymentCheck(
                name="frontend_build",
                category="assets",
                status="PASS",
                message="Frontend build directory exists",
                details=f"Location: {dist_dir}",
            ))
            
            # Check for index.html
            if (dist_dir / "index.html").exists():
                self.report.add_check(DeploymentCheck(
                    name="index_html",
                    category="assets",
                    status="PASS",
                    message="index.html found in build",
                ))
            else:
                self.report.add_check(DeploymentCheck(
                    name="index_html",
                    category="assets",
                    status="FAIL",
                    message="index.html missing from build",
                ))
        else:
            self.report.add_check(DeploymentCheck(
                name="frontend_build",
                category="assets",
                status="SKIP" if self.environment == "development" else "FAIL",
                message="Frontend build directory not found",
                details="Run 'npm run build' in frontend directory",
            ))


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Deployment readiness checker")
    parser.add_argument("--env", default="development", choices=["development", "staging", "production"])
    parser.add_argument("--output", default="deployment_report.json")
    args = parser.parse_args()
    
    project_root = Path(__file__).parent.parent
    checker = DeploymentChecker(project_root, environment=args.env)
    report = checker.run_all()
    
    # Print summary
    summary = report.summary()
    print(f"\n=== Deployment Readiness Report ({args.env}) ===")
    print(f"Ready: {summary['ready']}")
    print(f"Total Checks: {summary['total_checks']}")
    print(f"  Passed: {summary['passed']}")
    print(f"  Failed: {summary['failed']}")
    print(f"  Warnings: {summary['warnings']}")
    print(f"  Skipped: {summary['skipped']}")
    print(f"By Category: {dict(summary['by_category'])}")
    
    # Print failures
    failed = report.get_failed()
    if failed:
        print("\n=== FAILURES ===")
        for check in failed:
            print(f"  [{check.category}] {check.name}: {check.message}")
            if check.fix_hint:
                print(f"    Fix: {check.fix_hint}")
    
    # Print warnings
    warned = report.get_warnings()
    if warned:
        print("\n=== WARNINGS ===")
        for check in warned:
            print(f"  [{check.category}] {check.name}: {check.message}")
            if check.fix_hint:
                print(f"    Fix: {check.fix_hint}")
    
    # Save report
    output_path = Path(args.output)
    with open(output_path, "w") as f:
        json.dump({
            "summary": summary,
            "checks": [c.to_dict() for c in report.checks],
        }, f, indent=2)
    print(f"\nReport saved to {output_path}")
    
    sys.exit(0 if summary['ready'] else 1)


if __name__ == "__main__":
    main()