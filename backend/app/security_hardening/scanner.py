"""
Security Scanner - Kilo Area 4
Scans code and dependencies for security vulnerabilities.
"""

import ast
import os
import re
import json
import subprocess
import asyncio
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


@dataclass
class SecurityFinding:
    """A security finding from scanning."""
    id: str
    severity: str  # critical, high, medium, low, info
    category: str
    title: str
    description: str
    file_path: str
    line_number: int
    code_snippet: str
    recommendation: str
    cwe_id: Optional[str] = None
    cve_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "severity": self.severity,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "code_snippet": self.code_snippet,
            "recommendation": self.recommendation,
            "cwe_id": self.cwe_id,
            "cve_id": self.cve_id,
        }


@dataclass
class ScanResult:
    """Result of a security scan."""
    scan_id: str
    target: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: float = 0.0
    findings: List[SecurityFinding] = field(default_factory=list)
    summary: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scan_id": self.scan_id,
            "target": self.target,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "findings": [f.to_dict() for f in self.findings],
            "summary": self.summary,
        }


class SecurityScanner:
    """
    Comprehensive security scanner for Python code and dependencies.
    """

    def __init__(self):
        self._patterns = self._load_patterns()
        self._scan_history: List[ScanResult] = []

    def _load_patterns(self) -> List[Dict[str, Any]]:
        """Load security vulnerability patterns."""
        return [
            # SQL Injection
            {
                "id": "SQLI-001",
                "pattern": r"execute\s*\(\s*[\"'].*%.*[\"']",
                "severity": "high",
                "category": "injection",
                "title": "Potential SQL Injection",
                "description": "String formatting in SQL query detected",
                "recommendation": "Use parameterized queries",
                "cwe_id": "CWE-89",
            },
            {
                "id": "SQLI-002",
                "pattern": r"cursor\.execute\s*\(\s*f[\"']",
                "severity": "high",
                "category": "injection",
                "title": "F-string in SQL Query",
                "description": "F-string used in SQL query - potential injection",
                "recommendation": "Use parameterized queries with placeholders",
                "cwe_id": "CWE-89",
            },

            # Command Injection
            {
                "id": "CMDI-001",
                "pattern": r"subprocess\.(run|call|Popen).*shell=True",
                "severity": "high",
                "category": "injection",
                "title": "Shell Command Injection Risk",
                "description": "subprocess call with shell=True",
                "recommendation": "Avoid shell=True, use list arguments",
                "cwe_id": "CWE-78",
            },
            {
                "id": "CMDI-002",
                "pattern": r"os\.(system|popen|exec)",
                "severity": "high",
                "category": "injection",
                "title": "OS Command Execution",
                "description": "Direct OS command execution",
                "recommendation": "Use subprocess with proper arguments",
                "cwe_id": "CWE-78",
            },

            # Path Traversal
            {
                "id": "PATH-001",
                "pattern": r"open\s*\(\s*.*\.\./",
                "severity": "medium",
                "category": "path_traversal",
                "title": "Potential Path Traversal",
                "description": "File open with relative path traversal",
                "recommendation": "Validate and sanitize file paths",
                "cwe_id": "CWE-22",
            },
            {
                "id": "PATH-002",
                "pattern": r"os\.path\.join\s*\([^)]*\.\.",
                "severity": "medium",
                "category": "path_traversal",
                "title": "Path Join with Traversal",
                "description": "os.path.join with directory traversal",
                "recommendation": "Use os.path.normpath and validate result",
                "cwe_id": "CWE-22",
            },

            # Hardcoded Secrets
            {
                "id": "SECRET-001",
                "pattern": r"(api[_-]?key|secret|password|token)\s*=\s*[\"'][^\"']{8,}[\"']",
                "severity": "critical",
                "category": "secrets",
                "title": "Hardcoded Secret",
                "description": "Possible hardcoded API key, secret, or password",
                "recommendation": "Use environment variables or secret manager",
                "cwe_id": "CWE-798",
            },
            {
                "id": "SECRET-002",
                "pattern": r"(aws_access_key_id|aws_secret_access_key)\s*=",
                "severity": "critical",
                "category": "secrets",
                "title": "AWS Credentials in Code",
                "description": "AWS credentials detected in source code",
                "recommendation": "Use IAM roles or AWS Secrets Manager",
                "cwe_id": "CWE-798",
            },

            # XSS
            {
                "id": "XSS-001",
                "pattern": r"render_template_string\s*\(",
                "severity": "high",
                "category": "xss",
                "title": "Template String Rendering",
                "description": "render_template_string with user input",
                "recommendation": "Use pre-compiled templates with auto-escaping",
                "cwe_id": "CWE-79",
            },
            {
                "id": "XSS-002",
                "pattern": r"Markup\s*\(|safe\s*\|",
                "severity": "medium",
                "category": "xss",
                "title": "Marking Content as Safe",
                "description": "Content explicitly marked as safe",
                "recommendation": "Ensure content is properly sanitized",
                "cwe_id": "CWE-79",
            },

            # Insecure Deserialization
            {
                "id": "DESER-001",
                "pattern": r"pickle\.loads?\s*\(",
                "severity": "high",
                "category": "deserialization",
                "title": "Pickle Deserialization",
                "description": "Unsafe pickle deserialization",
                "recommendation": "Use JSON or safe serialization",
                "cwe_id": "CWE-502",
            },
            {
                "id": "DESER-002",
                "pattern": r"yaml\.load\s*\([^,]+\)",
                "severity": "high",
                "category": "deserialization",
                "title": "Unsafe YAML Load",
                "description": "yaml.load without SafeLoader",
                "recommendation": "Use yaml.safe_load",
                "cwe_id": "CWE-502",
            },

            # Weak Cryptography
            {
                "id": "CRYPTO-001",
                "pattern": r"hashlib\.(md5|sha1)\s*\(",
                "severity": "medium",
                "category": "cryptography",
                "title": "Weak Hash Algorithm",
                "description": "MD5 or SHA1 hash usage",
                "recommendation": "Use SHA256 or stronger",
                "cwe_id": "CWE-327",
            },
            {
                "id": "CRYPTO-002",
                "pattern": r"Crypto\.Cipher\.(DES|ARC4)",
                "severity": "high",
                "category": "cryptography",
                "title": "Weak Cipher",
                "description": "DES or RC4 cipher usage",
                "recommendation": "Use AES-GCM or ChaCha20-Poly1305",
                "cwe_id": "CWE-327",
            },

            # Debug/Development Code
            {
                "id": "DEBUG-001",
                "pattern": r"print\s*\(.*password|secret|token",
                "severity": "low",
                "category": "information_disclosure",
                "title": "Sensitive Data in Print",
                "description": "Print statement may leak sensitive data",
                "recommendation": "Remove debug prints or sanitize output",
                "cwe_id": "CWE-532",
            },
            {
                "id": "DEBUG-002",
                "pattern": r"debug\s*=\s*True",
                "severity": "low",
                "category": "information_disclosure",
                "title": "Debug Mode Enabled",
                "description": "Debug mode enabled in configuration",
                "recommendation": "Disable debug in production",
                "cwe_id": "CWE-489",
            },

            # Missing Security Headers/Config
            {
                "id": "CONFIG-001",
                "pattern": r"SESSION_COOKIE_SECURE\s*=\s*False",
                "severity": "medium",
                "category": "configuration",
                "title": "Insecure Session Cookie",
                "description": "Session cookie not marked secure",
                "recommendation": "Set SESSION_COOKIE_SECURE=True",
                "cwe_id": "CWE-614",
            },
            {
                "id": "CONFIG-002",
                "pattern": r"CSRF_ENABLED\s*=\s*False",
                "severity": "medium",
                "category": "configuration",
                "title": "CSRF Protection Disabled",
                "description": "CSRF protection explicitly disabled",
                "recommendation": "Enable CSRF protection",
                "cwe_id": "CWE-352",
            },
        ]

    async def scan_file(self, file_path: str) -> List[SecurityFinding]:
        """Scan a single Python file for vulnerabilities."""
        findings = []

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
                lines = content.splitlines()

            # Pattern-based scanning
            for pattern_def in self._patterns:
                matches = list(re.finditer(pattern_def["pattern"], content, re.IGNORECASE | re.MULTILINE))
                for match in matches:
                    line_num = content[:match.start()].count("\n") + 1
                    code_snippet = lines[line_num - 1].strip() if line_num <= len(lines) else ""

                    finding = SecurityFinding(
                        id=f"{pattern_def['id']}-{line_num}",
                        severity=pattern_def["severity"],
                        category=pattern_def["category"],
                        title=pattern_def["title"],
                        description=pattern_def["description"],
                        file_path=file_path,
                        line_number=line_num,
                        code_snippet=code_snippet,
                        recommendation=pattern_def["recommendation"],
                        cwe_id=pattern_def.get("cwe_id"),
                    )
                    findings.append(finding)

            # AST-based scanning for more complex patterns
            ast_findings = self._scan_ast(file_path, content)
            findings.extend(ast_findings)

        except Exception as e:
            logger.error(f"Error scanning {file_path}: {e}")

        return findings

    def _scan_ast(self, file_path: str, content: str) -> List[SecurityFinding]:
        """Scan using AST for deeper analysis."""
        findings = []

        try:
            tree = ast.parse(content)

            for node in ast.walk(tree):
                # Detect eval/exec usage
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec", "compile"):
                        findings.append(SecurityFinding(
                            id=f"EVAL-001-{node.lineno}",
                            severity="high",
                            category="code_execution",
                            title="Dynamic Code Execution",
                            description=f"Use of {node.func.id}() detected",
                            file_path=file_path,
                            line_number=node.lineno,
                            code_snippet=ast.get_source_segment(content, node) or "",
                            recommendation="Avoid dynamic code execution",
                            cwe_id="CWE-95",
                        ))

                # Detect insecure SSL/TLS
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Attribute):
                        if node.func.attr in ("create_default_context", "wrap_socket"):
                            # Check for verify_mode=CERT_NONE
                            for kw in node.keywords:
                                if kw.arg == "verify_mode":
                                    if isinstance(kw.value, ast.Attribute):
                                        if kw.value.attr == "CERT_NONE":
                                            findings.append(SecurityFinding(
                                                id=f"TLS-001-{node.lineno}",
                                                severity="high",
                                                category="cryptography",
                                                title="Certificate Verification Disabled",
                                                description="SSL certificate verification disabled",
                                                file_path=file_path,
                                                line_number=node.lineno,
                                                code_snippet=ast.get_source_segment(content, node) or "",
                                                recommendation="Enable certificate verification",
                                                cwe_id="CWE-295",
                                            ))

        except SyntaxError:
            pass  # Skip files with syntax errors
        except Exception as e:
            logger.debug(f"AST scan error for {file_path}: {e}")

        return findings

    async def scan_directory(
        self,
        directory: str,
        extensions: List[str] = None,
        exclude_dirs: List[str] = None,
    ) -> ScanResult:
        """Scan an entire directory."""
        scan_id = f"scan-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        start_time = datetime.now(timezone.utc)

        extensions = extensions or [".py"]
        exclude_dirs = exclude_dirs or ["__pycache__", ".git", "venv", "env", ".venv", "node_modules"]

        all_findings = []

        for root, dirs, files in os.walk(directory):
            # Skip excluded directories
            dirs[:] = [d for d in dirs if d not in exclude_dirs]

            for file in files:
                if any(file.endswith(ext) for ext in extensions):
                    file_path = os.path.join(root, file)
                    findings = await self.scan_file(file_path)
                    all_findings.extend(findings)

        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()

        # Summarize
        summary = {}
        for finding in all_findings:
            summary[finding.severity] = summary.get(finding.severity, 0) + 1

        result = ScanResult(
            scan_id=scan_id,
            target=directory,
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            findings=all_findings,
            summary=summary,
        )

        self._scan_history.append(result)
        return result

    async def scan_dependencies(self, requirements_file: str = "requirements.txt") -> ScanResult:
        """Scan dependencies for known vulnerabilities using safety/pip-audit."""
        scan_id = f"dep-scan-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        start_time = datetime.now(timezone.utc)

        findings = []

        try:
            # Try pip-audit first
            result = subprocess.run(
                ["pip-audit", "-r", requirements_file, "-f", "json"],
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode != 0 and result.stdout:
                try:
                    audit_data = json.loads(result.stdout)
                    for vuln in audit_data.get("vulnerabilities", []):
                        findings.append(SecurityFinding(
                            id=f"DEP-{vuln.get('id', 'UNKNOWN')}",
                            severity=self._map_severity(vuln.get("severity", "medium")),
                            category="dependency",
                            title=f"Vulnerable Dependency: {vuln.get('package', 'unknown')}",
                            description=vuln.get("description", "Vulnerability in dependency"),
                            file_path=requirements_file,
                            line_number=0,
                            code_snippet=f"{vuln.get('package')}=={vuln.get('installed_version')}",
                            recommendation=f"Upgrade to {vuln.get('fixed_version', 'latest')}",
                            cve_id=vuln.get("id"),
                        ))
                except json.JSONDecodeError:
                    pass

        except FileNotFoundError:
            logger.warning("pip-audit not installed, skipping dependency scan")
        except Exception as e:
            logger.error(f"Dependency scan error: {e}")

        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()

        summary = {}
        for finding in findings:
            summary[finding.severity] = summary.get(finding.severity, 0) + 1

        result = ScanResult(
            scan_id=scan_id,
            target=requirements_file,
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            findings=findings,
            summary=summary,
        )

        self._scan_history.append(result)
        return result

    def _map_severity(self, severity: str) -> str:
        """Map external severity to our scale."""
        mapping = {
            "critical": "critical",
            "high": "high",
            "medium": "medium",
            "low": "low",
            "info": "info",
        }
        return mapping.get(severity.lower(), "medium")

    def get_scan_history(self, limit: int = 10) -> List[ScanResult]:
        """Get recent scan history."""
        return self._scan_history[-limit:]

    def get_findings_by_severity(self, severity: str, limit: int = 50) -> List[SecurityFinding]:
        """Get all findings of a specific severity."""
        findings = []
        for scan in self._scan_history:
            findings.extend([f for f in scan.findings if f.severity == severity])
        return findings[:limit]

    def generate_report(self, scan_result: ScanResult) -> Dict[str, Any]:
        """Generate a detailed security report."""
        by_category = {}
        for finding in scan_result.findings:
            cat = finding.category
            if cat not in by_category:
                by_category[cat] = {"total": 0, "by_severity": {}}
            by_category[cat]["total"] += 1
            by_category[cat]["by_severity"][finding.severity] = (
                by_category[cat]["by_severity"].get(finding.severity, 0) + 1
            )

        return {
            "scan_info": {
                "scan_id": scan_result.scan_id,
                "target": scan_result.target,
                "start_time": scan_result.start_time.isoformat(),
                "end_time": scan_result.end_time.isoformat() if scan_result.end_time else None,
                "duration_seconds": scan_result.duration_seconds,
            },
            "summary": scan_result.summary,
            "by_category": by_category,
            "top_findings": sorted(
                [f.to_dict() for f in scan_result.findings],
                key=lambda x: {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}.get(x["severity"], 5)
            )[:20],
            "all_findings": [f.to_dict() for f in scan_result.findings],
        }


# Global security scanner
_security_scanner: Optional[SecurityScanner] = None


def get_security_scanner() -> SecurityScanner:
    """Get the global security scanner."""
    global _security_scanner
    if _security_scanner is None:
        _security_scanner = SecurityScanner()
    return _security_scanner


def set_security_scanner(scanner: SecurityScanner) -> None:
    """Set the global security scanner."""
    global _security_scanner
    _security_scanner = scanner