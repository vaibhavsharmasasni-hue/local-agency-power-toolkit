"""
Dependency Policy - Kilo Area 5
Defines and enforces dependency policies for the project.
"""

import re
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class PolicyAction(str, Enum):
    """Action to take when policy is violated."""
    WARN = "warn"
    BLOCK = "block"
    ALLOW = "allow"


class LicenseCategory(str, Enum):
    """License compatibility categories."""
    PERMISSIVE = "permissive"  # MIT, Apache, BSD
    COPYLEFT = "copyleft"  # GPL, LGPL, AGPL
    PROPRIETARY = "proprietary"  # Commercial, SSPL
    UNKNOWN = "unknown"


@dataclass
class DependencyPolicyRule:
    """A single policy rule."""
    name: str
    description: str
    action: PolicyAction
    conditions: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PolicyViolation:
    """A policy violation."""
    rule_name: str
    package: str
    version: str
    message: str
    action: PolicyAction
    severity: str


class DependencyPolicy:
    """
    Manages and enforces dependency policies.
    """

    # Default allowed licenses (permissive)
    DEFAULT_ALLOWED_LICENSES = {
        "MIT", "Apache-2.0", "Apache 2.0", "BSD-2-Clause", "BSD-3-Clause",
        "BSD", "ISC", "MPL-2.0", "Unlicense", "CC0-1.0", "Python-2.0",
        "Zlib", "Libpng", "OpenSSL", "BSL-1.0",
    }

    # Default blocked licenses
    DEFAULT_BLOCKED_LICENSES = {
        "GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.0", "LGPL-3.0",
        "SSPL-1.0", "Commons Clause", "PolyForm", "Elastic-2.0",
        "MongoDB Public License", "CockroachDB License",
    }

    # Default blocked packages (known issues)
    DEFAULT_BLOCKED_PACKAGES = {
        "python-memcached": "Known security issues",
        "pycrypto": "Unmaintained, use pycryptodome",
        "requests[security]": "Use requests with proper dependencies",
    }

    def __init__(
        self,
        allowed_licenses: Set[str] = None,
        blocked_licenses: Set[str] = None,
        blocked_packages: Dict[str, str] = None,
        max_vulnerability_severity: str = "high",
        require_pinned_versions: bool = True,
        allow_prereleases: bool = False,
        custom_rules: List[DependencyPolicyRule] = None,
    ):
        self.allowed_licenses = allowed_licenses or self.DEFAULT_ALLOWED_LICENSES.copy()
        self.blocked_licenses = blocked_licenses or self.DEFAULT_BLOCKED_LICENSES.copy()
        self.blocked_packages = blocked_packages or self.DEFAULT_BLOCKED_PACKAGES.copy()
        self.max_vulnerability_severity = max_vulnerability_severity
        self.require_pinned_versions = require_pinned_versions
        self.allow_prereleases = allow_prereleases
        self.custom_rules = custom_rules or []

        # Severity order
        self._severity_order = {
            "critical": 0,
            "high": 1,
            "medium": 2,
            "low": 3,
            "unknown": 4,
        }

    def check_package(
        self,
        name: str,
        version: str,
        license: str = "",
        vulnerabilities: List[Dict[str, Any]] = None,
        is_direct: bool = True,
    ) -> List[PolicyViolation]:
        """Check a package against all policies."""
        violations = []

        # Check blocked packages
        if name.lower() in self.blocked_packages:
            violations.append(PolicyViolation(
                rule_name="blocked_package",
                package=name,
                version=version,
                message=f"Package is blocked: {self.blocked_packages[name.lower()]}",
                action=PolicyAction.BLOCK,
                severity="high",
            ))

        # Check license
        if license:
            if license in self.blocked_licenses:
                violations.append(PolicyViolation(
                    rule_name="blocked_license",
                    package=name,
                    version=version,
                    message=f"License {license} is blocked",
                    action=PolicyAction.BLOCK,
                    severity="high",
                ))
            elif license not in self.allowed_licenses:
                violations.append(PolicyViolation(
                    rule_name="unapproved_license",
                    package=name,
                    version=version,
                    message=f"License {license} is not in allowed list",
                    action=PolicyAction.WARN,
                    severity="medium",
                ))

        # Check version pinning
        if self.require_pinned_versions and is_direct:
            if not self._is_pinned(version):
                violations.append(PolicyViolation(
                    rule_name="unpinned_version",
                    package=name,
                    version=version,
                    message=f"Direct dependency should have pinned version (==), got: {version}",
                    action=PolicyAction.WARN,
                    severity="medium",
                ))

        # Check pre-releases
        if not self.allow_prereleases and self._is_prerelease(version):
            violations.append(PolicyViolation(
                rule_name="prerelease_version",
                package=name,
                version=version,
                message=f"Pre-release version not allowed: {version}",
                action=PolicyAction.BLOCK,
                severity="medium",
            ))

        # Check vulnerabilities
        if vulnerabilities:
            for vuln in vulnerabilities:
                severity = vuln.get("severity", "unknown").lower()
                if self._severity_order.get(severity, 4) <= self._severity_order.get(self.max_vulnerability_severity, 1):
                    violations.append(PolicyViolation(
                        rule_name="vulnerability",
                        package=name,
                        version=version,
                        message=f"Vulnerability {vuln.get('id', 'unknown')}: {vuln.get('description', '')}",
                        action=PolicyAction.BLOCK if severity in ("critical", "high") else PolicyAction.WARN,
                        severity=severity,
                    ))

        # Check custom rules
        for rule in self.custom_rules:
            violation = self._check_custom_rule(rule, name, version, license, vulnerabilities)
            if violation:
                violations.append(violation)

        return violations

    def _is_pinned(self, version: str) -> bool:
        """Check if version is pinned (exact version)."""
        # Accept ==, ===
        return version.startswith("==") or version.startswith("===")

    def _is_prerelease(self, version: str) -> bool:
        """Check if version is a pre-release."""
        prerelease_indicators = ["a", "b", "rc", "alpha", "beta", "dev", "pre"]
        version_lower = version.lower()
        return any(ind in version_lower for ind in prerelease_indicators)

    def _check_custom_rule(
        self,
        rule: DependencyPolicyRule,
        name: str,
        version: str,
        license: str,
        vulnerabilities: List[Dict[str, Any]],
    ) -> Optional[PolicyViolation]:
        """Check a custom rule."""
        conditions = rule.conditions

        # Package name pattern
        if "package_pattern" in conditions:
            pattern = conditions["package_pattern"]
            if not re.match(pattern, name):
                return None

        # Version range
        if "version_range" in conditions:
            # Would need version parsing
            pass

        # License check
        if "license" in conditions:
            if license != conditions["license"]:
                return None

        # Vulnerability check
        if "max_vulnerabilities" in conditions:
            if vulnerabilities and len(vulnerabilities) > conditions["max_vulnerabilities"]:
                return PolicyViolation(
                    rule_name=rule.name,
                    package=name,
                    version=version,
                    message=rule.description,
                    action=rule.action,
                    severity="high",
                )

        return None

    def check_requirements(self, requirements_file: str = "requirements.txt") -> List[PolicyViolation]:
        """Check all packages in a requirements file."""
        violations = []

        try:
            with open(requirements_file, "r") as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line or line.startswith("#") or line.startswith("-"):
                        continue

                    # Parse package and version
                    match = re.match(r"^([A-Za-z0-9_.-]+)([=<>!~]+.*)?$", line)
                    if match:
                        name = match.group(1)
                        version_spec = match.group(2) or ""
                        version = version_spec.lstrip("=<>!~")

                        pkg_violations = self.check_package(name, version)
                        violations.extend(pkg_violations)

        except FileNotFoundError:
            logger.warning(f"Requirements file not found: {requirements_file}")

        return violations

    def check_environment(self) -> List[PolicyViolation]:
        """Check all installed packages in current environment."""
        violations = []

        try:
            import subprocess
            result = subprocess.run(
                ["pip", "list", "--format=json"],
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                import json
                packages = json.loads(result.stdout)
                for pkg in packages:
                    pkg_violations = self.check_package(
                        pkg["name"],
                        pkg["version"],
                        is_direct=True,  # Can't easily determine
                    )
                    violations.extend(pkg_violations)
        except Exception as e:
            logger.error(f"Error checking environment: {e}")

        return violations

    def get_policy_summary(self) -> Dict[str, Any]:
        """Get summary of current policy configuration."""
        return {
            "allowed_licenses": list(self.allowed_licenses),
            "blocked_licenses": list(self.blocked_licenses),
            "blocked_packages": self.blocked_packages,
            "max_vulnerability_severity": self.max_vulnerability_severity,
            "require_pinned_versions": self.require_pinned_versions,
            "allow_prereleases": self.allow_prereleases,
            "custom_rules": [
                {
                    "name": r.name,
                    "description": r.description,
                    "action": r.action.value,
                }
                for r in self.custom_rules
            ],
        }


def create_strict_policy() -> DependencyPolicy:
    """Create a strict production policy."""
    return DependencyPolicy(
        max_vulnerability_severity="medium",
        require_pinned_versions=True,
        allow_prereleases=False,
        custom_rules=[
            DependencyPolicyRule(
                name="no_major_updates",
                description="Block major version updates without review",
                action=PolicyAction.BLOCK,
                conditions={"update_type": "major"},
            ),
        ],
    )


def create_development_policy() -> DependencyPolicy:
    """Create a relaxed development policy."""
    return DependencyPolicy(
        max_vulnerability_severity="critical",
        require_pinned_versions=False,
        allow_prereleases=True,
    )


# Global dependency policy
_dependency_policy: Optional[DependencyPolicy] = None


def get_dependency_policy() -> DependencyPolicy:
    """Get the global dependency policy."""
    global _dependency_policy
    if _dependency_policy is None:
        _dependency_policy = DependencyPolicy()
    return _dependency_policy


def set_dependency_policy(policy: DependencyPolicy) -> None:
    """Set the global dependency policy."""
    global _dependency_policy
    _dependency_policy = policy