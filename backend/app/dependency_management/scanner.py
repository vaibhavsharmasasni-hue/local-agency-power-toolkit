"""
Dependency Scanner - Kilo Area 5
Scans project dependencies for vulnerabilities, outdated packages, and license issues.
"""

import json
import subprocess
import asyncio
import re
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


@dataclass
class Dependency:
    """A project dependency."""
    name: str
    version: str
    latest_version: Optional[str] = None
    required_version: str = ""
    is_direct: bool = True
    license: str = ""
    description: str = ""
    vulnerabilities: List[Dict[str, Any]] = field(default_factory=list)
    outdated: bool = False


@dataclass
class ScanResult:
    """Result of dependency scan."""
    scan_id: str
    target: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: float = 0.0
    dependencies: List[Dependency] = field(default_factory=list)
    vulnerabilities: List[Dict[str, Any]] = field(default_factory=list)
    outdated_count: int = 0
    vulnerable_count: int = 0
    license_issues: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scan_id": self.scan_id,
            "target": self.target,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "total_dependencies": len(self.dependencies),
            "direct_dependencies": len([d for d in self.dependencies if d.is_direct]),
            "outdated_count": self.outdated_count,
            "vulnerable_count": self.vulnerable_count,
            "dependencies": [
                {
                    "name": d.name,
                    "version": d.version,
                    "latest_version": d.latest_version,
                    "is_direct": d.is_direct,
                    "license": d.license,
                    "outdated": d.outdated,
                    "vulnerabilities": d.vulnerabilities,
                }
                for d in self.dependencies
            ],
            "vulnerabilities": self.vulnerabilities,
            "license_issues": self.license_issues,
        }


class DependencyScanner:
    """
    Scans Python dependencies for vulnerabilities, updates, and compliance.
    """

    def __init__(self):
        self._scan_history: List[ScanResult] = []

    async def scan_requirements(self, requirements_file: str = "requirements.txt") -> ScanResult:
        """Scan a requirements.txt file."""
        scan_id = f"dep-scan-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        start_time = datetime.now(timezone.utc)

        # Parse requirements
        dependencies = self._parse_requirements(requirements_file)

        # Check for vulnerabilities
        vulnerabilities = await self._check_vulnerabilities(dependencies)

        # Check for updates
        await self._check_updates(dependencies)

        # Check licenses
        license_issues = await self._check_licenses(dependencies)

        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()

        outdated_count = sum(1 for d in dependencies if d.outdated)
        vulnerable_count = sum(1 for d in dependencies if d.vulnerabilities)

        result = ScanResult(
            scan_id=scan_id,
            target=requirements_file,
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            dependencies=dependencies,
            vulnerabilities=vulnerabilities,
            outdated_count=outdated_count,
            vulnerable_count=vulnerable_count,
            license_issues=license_issues,
        )

        self._scan_history.append(result)
        return result

    async def scan_pyproject(self, pyproject_file: str = "pyproject.toml") -> ScanResult:
        """Scan a pyproject.toml file."""
        scan_id = f"dep-scan-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        start_time = datetime.now(timezone.utc)

        dependencies = self._parse_pyproject(pyproject_file)

        vulnerabilities = await self._check_vulnerabilities(dependencies)
        await self._check_updates(dependencies)
        license_issues = await self._check_licenses(dependencies)

        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()

        outdated_count = sum(1 for d in dependencies if d.outdated)
        vulnerable_count = sum(1 for d in dependencies if d.vulnerabilities)

        result = ScanResult(
            scan_id=scan_id,
            target=pyproject_file,
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            dependencies=dependencies,
            vulnerabilities=vulnerabilities,
            outdated_count=outdated_count,
            vulnerable_count=vulnerable_count,
            license_issues=license_issues,
        )

        self._scan_history.append(result)
        return result

    async def scan_environment(self) -> ScanResult:
        """Scan currently installed packages in environment."""
        scan_id = f"env-scan-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        start_time = datetime.now(timezone.utc)

        # Get installed packages
        result = subprocess.run(
            ["pip", "list", "--format=json"],
            capture_output=True,
            text=True,
        )

        dependencies = []
        if result.returncode == 0:
            try:
                packages = json.loads(result.stdout)
                for pkg in packages:
                    dependencies.append(Dependency(
                        name=pkg["name"],
                        version=pkg["version"],
                        required_version=pkg["version"],
                        is_direct=True,  # Can't easily determine from pip list
                    ))
            except json.JSONDecodeError:
                pass

        vulnerabilities = await self._check_vulnerabilities(dependencies)
        await self._check_updates(dependencies)
        license_issues = await self._check_licenses(dependencies)

        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()

        outdated_count = sum(1 for d in dependencies if d.outdated)
        vulnerable_count = sum(1 for d in dependencies if d.vulnerabilities)

        result = ScanResult(
            scan_id=scan_id,
            target="environment",
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            dependencies=dependencies,
            vulnerabilities=vulnerabilities,
            outdated_count=outdated_count,
            vulnerable_count=vulnerable_count,
            license_issues=license_issues,
        )

        self._scan_history.append(result)
        return result

    def _parse_requirements(self, file_path: str) -> List[Dependency]:
        """Parse requirements.txt file."""
        dependencies = []

        try:
            with open(file_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or line.startswith("-"):
                        continue

                    # Parse package spec
                    # Format: package==version, package>=version, package~=version, etc.
                    match = re.match(r"^([A-Za-z0-9_.-]+)([=<>!~]+.*)?$", line)
                    if match:
                        name = match.group(1)
                        version_spec = match.group(2) or ""
                        version = version_spec.lstrip("=<>!~")

                        dependencies.append(Dependency(
                            name=name,
                            version=version,
                            required_version=version_spec,
                            is_direct=True,
                        ))
        except FileNotFoundError:
            logger.warning(f"Requirements file not found: {file_path}")

        return dependencies

    def _parse_pyproject(self, file_path: str) -> List[Dependency]:
        """Parse pyproject.toml for dependencies."""
        dependencies = []

        try:
            with open(file_path, "r") as f:
                content = f.read()

            # Try to parse as TOML
            try:
                import tomli
                data = tomli.loads(content)

                # Check project.dependencies
                deps = data.get("project", {}).get("dependencies", [])
                for dep in deps:
                    match = re.match(r"^([A-Za-z0-9_.-]+)([=<>!~]+.*)?$", dep)
                    if match:
                        name = match.group(1)
                        version_spec = match.group(2) or ""
                        version = version_spec.lstrip("=<>!~")
                        dependencies.append(Dependency(
                            name=name,
                            version=version,
                            required_version=version_spec,
                            is_direct=True,
                        ))

                # Check optional dependencies
                optional = data.get("project", {}).get("optional-dependencies", {})
                for extra_deps in optional.values():
                    for dep in extra_deps:
                        match = re.match(r"^([A-Za-z0-9_.-]+)([=<>!~]+.*)?$", dep)
                        if match:
                            name = match.group(1)
                            version_spec = match.group(2) or ""
                            version = version_spec.lstrip("=<>!~")
                            dependencies.append(Dependency(
                                name=name,
                                version=version,
                                required_version=version_spec,
                                is_direct=False,
                            ))

            except ImportError:
                # Fallback regex parsing
                pass

        except FileNotFoundError:
            logger.warning(f"pyproject.toml not found: {file_path}")

        return dependencies

    async def _check_vulnerabilities(self, dependencies: List[Dependency]) -> List[Dict[str, Any]]:
        """Check dependencies for known vulnerabilities using pip-audit or safety."""
        all_vulnerabilities = []

        # Try pip-audit
        try:
            result = await asyncio.create_subprocess_exec(
                "pip-audit", "--format=json",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await result.communicate()

            if result.returncode in (0, 1) and stdout:  # 0 = no vulns, 1 = vulns found
                try:
                    audit_data = json.loads(stdout.decode())
                    for vuln in audit_data.get("vulnerabilities", []):
                        vuln_info = {
                            "package": vuln.get("package"),
                            "installed_version": vuln.get("installed_version"),
                            "fixed_version": vuln.get("fixed_version"),
                            "vulnerability_id": vuln.get("id"),
                            "description": vuln.get("description", ""),
                            "severity": vuln.get("severity", "unknown"),
                        }
                        all_vulnerabilities.append(vuln_info)

                        # Attach to dependency
                        for dep in dependencies:
                            if dep.name.lower() == vuln.get("package", "").lower():
                                dep.vulnerabilities.append(vuln_info)
                except json.JSONDecodeError:
                    pass

        except FileNotFoundError:
            logger.debug("pip-audit not available")

        # Try safety as fallback
        if not all_vulnerabilities:
            try:
                result = await asyncio.create_subprocess_exec(
                    "safety", "check", "--json",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await result.communicate()

                if stdout:
                    try:
                        safety_data = json.loads(stdout.decode())
                        for vuln in safety_data:
                            vuln_info = {
                                "package": vuln.get("package"),
                                "installed_version": vuln.get("installed_version"),
                                "fixed_version": vuln.get("fixed_version"),
                                "vulnerability_id": vuln.get("vulnerability_id"),
                                "description": vuln.get("advisory", ""),
                                "severity": "high",  # Safety doesn't provide severity
                            }
                            all_vulnerabilities.append(vuln_info)

                            for dep in dependencies:
                                if dep.name.lower() == vuln.get("package", "").lower():
                                    dep.vulnerabilities.append(vuln_info)
                    except json.JSONDecodeError:
                        pass
            except FileNotFoundError:
                logger.debug("safety not available")

        return all_vulnerabilities

    async def _check_updates(self, dependencies: List[Dependency]) -> None:
        """Check for available updates using pip index versions."""
        # Get latest versions from PyPI
        package_names = [d.name for d in dependencies if d.is_direct]

        if not package_names:
            return

        try:
            # Use pip index versions to get latest
            result = await asyncio.create_subprocess_exec(
                "pip", "index", "versions", *package_names, "--format=json",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await result.communicate()

            if result.returncode == 0 and stdout:
                try:
                    versions_data = json.loads(stdout.decode())
                    for pkg_name, info in versions_data.items():
                        latest = info.get("latest_version")
                        for dep in dependencies:
                            if dep.name.lower() == pkg_name.lower():
                                dep.latest_version = latest
                                # Check if outdated (simple version comparison)
                                if latest and dep.version != latest:
                                    dep.outdated = True
                except json.JSONDecodeError:
                    pass
        except FileNotFoundError:
            pass

    async def _check_licenses(self, dependencies: List[Dependency]) -> List[Dict[str, Any]]:
        """Check dependency licenses for compliance issues."""
        license_issues = []

        # Problematic licenses
        problematic_licenses = {
            "GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.0", "LGPL-3.0",
            "SSPL-1.0", "Commons Clause", "PolyForm", "Elastic-2.0",
        }

        # Preferred licenses
        preferred_licenses = {
            "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause",
            "ISC", "MPL-2.0", "Unlicense", "CC0-1.0",
        }

        for dep in dependencies:
            if not dep.license:
                # Try to get license from pip show
                try:
                    result = await asyncio.create_subprocess_exec(
                        "pip", "show", dep.name,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )
                    stdout, _ = await result.communicate()
                    if result.returncode == 0:
                        for line in stdout.decode().split("\n"):
                            if line.startswith("License:"):
                                dep.license = line.split(":", 1)[1].strip()
                                break
                except Exception:
                    pass

            if dep.license:
                if dep.license in problematic_licenses:
                    license_issues.append({
                        "package": dep.name,
                        "license": dep.license,
                        "severity": "high",
                        "issue": f"Potentially problematic license: {dep.license}",
                    })
                elif dep.license not in preferred_licenses:
                    license_issues.append({
                        "package": dep.name,
                        "license": dep.license,
                        "severity": "info",
                        "issue": f"Non-standard license: {dep.license}",
                    })

        return license_issues

    def get_scan_history(self, limit: int = 10) -> List[ScanResult]:
        """Get recent scan history."""
        return self._scan_history[-limit:]

    def generate_report(self, scan_result: ScanResult) -> Dict[str, Any]:
        """Generate a detailed dependency report."""
        direct_deps = [d for d in scan_result.dependencies if d.is_direct]
        transitive_deps = [d for d in scan_result.dependencies if not d.is_direct]

        # Group vulnerabilities by severity
        vuln_by_severity = {}
        for vuln in scan_result.vulnerabilities:
            sev = vuln.get("severity", "unknown")
            vuln_by_severity[sev] = vuln_by_severity.get(sev, 0) + 1

        # Top outdated packages
        outdated = sorted(
            [d for d in scan_result.dependencies if d.outdated],
            key=lambda x: x.name
        )

        return {
            "scan_info": {
                "scan_id": scan_result.scan_id,
                "target": scan_result.target,
                "start_time": scan_result.start_time.isoformat(),
                "duration_seconds": scan_result.duration_seconds,
            },
            "summary": {
                "total_dependencies": len(scan_result.dependencies),
                "direct_dependencies": len(direct_deps),
                "transitive_dependencies": len(transitive_deps),
                "outdated": scan_result.outdated_count,
                "vulnerable": scan_result.vulnerable_count,
                "license_issues": len(scan_result.license_issues),
            },
            "vulnerabilities_by_severity": vuln_by_severity,
            "outdated_packages": [
                {"name": d.name, "current": d.version, "latest": d.latest_version}
                for d in outdated[:20]
            ],
            "license_issues": scan_result.license_issues,
            "all_dependencies": [
                {
                    "name": d.name,
                    "version": d.version,
                    "latest": d.latest_version,
                    "direct": d.is_direct,
                    "license": d.license,
                    "outdated": d.outdated,
                    "vulnerabilities": len(d.vulnerabilities),
                }
                for d in scan_result.dependencies
            ],
        }


# Global dependency scanner
_dependency_scanner: Optional["DependencyScanner"] = None


def get_dependency_scanner() -> DependencyScanner:
    """Get the global dependency scanner."""
    global _dependency_scanner
    if _dependency_scanner is None:
        _dependency_scanner = DependencyScanner()
    return _dependency_scanner


def set_dependency_scanner(scanner: DependencyScanner) -> None:
    """Set the global dependency scanner."""
    global _dependency_scanner
    _dependency_scanner = scanner