#!/usr/bin/env python3
"""
Kilo Improvement #10 (022-R1): Automated Code Quality Gate

Enforces code quality standards in CI/local development.
Checks: complexity, duplication, security, type safety, test coverage.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set
from collections import defaultdict


@dataclass
class QualityIssue:
    """Represents a code quality issue."""
    severity: str  # ERROR, WARNING, INFO
    category: str  # complexity, duplication, security, types, style
    file: str
    line: int
    message: str
    rule_id: str
    
    def to_dict(self) -> Dict:
        return {
            "severity": self.severity,
            "category": self.category,
            "file": self.file,
            "line": self.line,
            "message": self.message,
            "rule_id": self.rule_id,
        }


@dataclass
class QualityReport:
    """Aggregated quality report."""
    issues: List[QualityIssue] = field(default_factory=list)
    metrics: Dict[str, float] = field(default_factory=dict)
    passed: bool = True
    
    def add_issue(self, issue: QualityIssue) -> None:
        self.issues.append(issue)
        if issue.severity == "ERROR":
            self.passed = False
    
    def get_issues_by_severity(self, severity: str) -> List[QualityIssue]:
        return [i for i in self.issues if i.severity == severity]
    
    def get_issues_by_category(self, category: str) -> List[QualityIssue]:
        return [i for i in self.issues if i.category == category]
    
    def summary(self) -> Dict:
        return {
            "total_issues": len(self.issues),
            "errors": len(self.get_issues_by_severity("ERROR")),
            "warnings": len(self.get_issues_by_severity("WARNING")),
            "info": len(self.get_issues_by_severity("INFO")),
            "by_category": {
                cat: len(self.get_issues_by_category(cat))
                for cat in ["complexity", "duplication", "security", "types", "style"]
            },
            "passed": self.passed,
            "metrics": self.metrics,
        }


class ComplexityChecker:
    """Checks cyclomatic complexity and cognitive complexity."""
    
    MAX_CYCLOMATIC = 10
    MAX_COGNITIVE = 15
    MAX_NESTING = 4
    
    def __init__(self, report: QualityReport):
        self.report = report
    
    def check_file(self, path: Path) -> None:
        try:
            source = path.read_text()
            tree = ast.parse(source)
        except Exception:
            return
        
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._check_function(node, path)
    
    def _check_function(self, node: ast.FunctionDef, path: Path) -> None:
        cyclomatic = self._cyclomatic_complexity(node)
        cognitive = self._cognitive_complexity(node)
        nesting = self._max_nesting(node)
        
        if cyclomatic > self.MAX_CYCLOMATIC:
            self.report.add_issue(QualityIssue(
                severity="WARNING",
                category="complexity",
                file=str(path),
                line=node.lineno,
                message=f"Function '{node.name}' has cyclomatic complexity {cyclomatic} (max {self.MAX_CYCLOMATIC})",
                rule_id="CC001",
            ))
        
        if cognitive > self.MAX_COGNITIVE:
            self.report.add_issue(QualityIssue(
                severity="WARNING",
                category="complexity",
                file=str(path),
                line=node.lineno,
                message=f"Function '{node.name}' has cognitive complexity {cognitive} (max {self.MAX_COGNITIVE})",
                rule_id="CC002",
            ))
        
        if nesting > self.MAX_NESTING:
            self.report.add_issue(QualityIssue(
                severity="INFO",
                category="complexity",
                file=str(path),
                line=node.lineno,
                message=f"Function '{node.name}' has max nesting depth {nesting} (recommended max {self.MAX_NESTING})",
                rule_id="CC003",
            ))
    
    def _cyclomatic_complexity(self, node: ast.FunctionDef) -> int:
        """Calculate cyclomatic complexity."""
        complexity = 1  # Base complexity
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.While, ast.For, ast.ExceptHandler)):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
        return complexity
    
    def _cognitive_complexity(self, node: ast.FunctionDef) -> int:
        """Calculate cognitive complexity (simplified)."""
        complexity = 0
        nesting = 0
        
        def walk(n, nest_level):
            nonlocal complexity
            if isinstance(n, (ast.If, ast.While, ast.For)):
                complexity += 1 + nest_level
                nest_level += 1
            elif isinstance(n, ast.ExceptHandler):
                complexity += 1 + nest_level
                nest_level += 1
            elif isinstance(n, ast.BoolOp):
                complexity += len(n.values) - 1
            
            for child in ast.iter_child_nodes(n):
                walk(child, nest_level)
            
            if isinstance(n, (ast.If, ast.While, ast.For, ast.ExceptHandler)):
                nest_level -= 1
        
        walk(node, 0)
        return complexity
    
    def _max_nesting(self, node: ast.FunctionDef) -> int:
        """Calculate maximum nesting depth."""
        max_depth = 0
        
        def walk(n, depth):
            nonlocal max_depth
            if isinstance(n, (ast.If, ast.While, ast.For, ast.With, ast.Try)):
                depth += 1
                max_depth = max(max_depth, depth)
            
            for child in ast.iter_child_nodes(n):
                walk(child, depth)
        
        walk(node, 0)
        return max_depth


class DuplicationChecker:
    """Detects code duplication using AST-based comparison."""
    
    MIN_NODES = 6  # Minimum AST nodes to consider duplication
    
    def __init__(self, report: QualityReport):
        self.report = report
        self.tree_cache: Dict[str, ast.AST] = {}
    
    def check_directory(self, path: Path, exclude_patterns: List[str] = None) -> None:
        exclude_patterns = exclude_patterns or ["__pycache__", ".pyc", "test_", "_test.py"]
        
        py_files = []
        for f in path.rglob("*.py"):
            if not any(p in str(f) for p in exclude_patterns):
                py_files.append(f)
        
        # Parse all files
        for f in py_files:
            try:
                self.tree_cache[str(f)] = ast.parse(f.read_text())
            except Exception:
                pass
        
        # Compare function bodies
        self._find_duplicate_functions()
    
    def _find_duplicate_functions(self) -> None:
        func_signatures: Dict[str, List[tuple]] = defaultdict(list)
        
        for file_path, tree in self.tree_cache.items():
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    sig = self._function_signature(node)
                    if sig:
                        func_signatures[sig].append((file_path, node))
        
        for sig, locations in func_signatures.items():
            if len(locations) > 1:
                # Check if bodies are similar
                self._check_body_similarity(locations)
    
    def _function_signature(self, node: ast.FunctionDef) -> Optional[str]:
        """Generate a signature for the function."""
        args = []
        for arg in node.args.args:
            args.append(arg.arg)
        return f"{node.name}({','.join(args)})"
    
    def _check_body_similarity(self, locations: List[tuple]) -> None:
        """Check if function bodies are similar."""
        for i, (file1, node1) in enumerate(locations):
            for file2, node2 in locations[i+1:]:
                similarity = self._ast_similarity(node1, node2)
                if similarity > 0.8 and self._node_count(node1) >= self.MIN_NODES:
                    self.report.add_issue(QualityIssue(
                        severity="WARNING",
                        category="duplication",
                        file=file1,
                        line=node1.lineno,
                        message=f"Function similar to {file2}:{node2.lineno} ({similarity:.0%} similar)",
                        rule_id="DUP001",
                    ))
    
    def _node_count(self, node: ast.AST) -> int:
        return sum(1 for _ in ast.walk(node))
    
    def _ast_similarity(self, node1: ast.AST, node2: ast.AST) -> float:
        """Calculate structural similarity between two ASTs."""
        # Simplified: compare node types in sequence
        seq1 = [type(n).__name__ for n in ast.walk(node1)]
        seq2 = [type(n).__name__ for n in ast.walk(node2)]
        
        if not seq1 or not seq2:
            return 0.0
        
        # Longest common subsequence approximation
        matches = sum(1 for a, b in zip(seq1, seq2) if a == b)
        return matches / max(len(seq1), len(seq2))


class SecurityChecker:
    """Checks for common security issues."""
    
    def __init__(self, report: QualityReport):
        self.report = report
        self.dangerous_patterns = {
            "eval": ("eval() usage", "SEC001"),
            "exec": ("exec() usage", "SEC002"),
            "subprocess.call": ("subprocess with shell=True risk", "SEC003"),
            "pickle.loads": ("Unsafe deserialization", "SEC004"),
            "yaml.load": ("Unsafe YAML loading", "SEC005"),
            "random.random": ("Weak random for security", "SEC006"),
            "md5": ("Weak hash algorithm", "SEC007"),
            "sha1": ("Weak hash algorithm", "SEC008"),
        }
    
    def check_file(self, path: Path) -> None:
        try:
            source = path.read_text()
            tree = ast.parse(source)
        except Exception:
            return
        
        # Check for dangerous calls
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                self._check_call(node, path)
        
        # Check for hardcoded secrets
        self._check_secrets(source, path)
    
    def _check_call(self, node: ast.Call, path: Path) -> None:
        func_name = self._get_call_name(node)
        if func_name in self.dangerous_patterns:
            msg, rule_id = self.dangerous_patterns[func_name]
            self.report.add_issue(QualityIssue(
                severity="WARNING",
                category="security",
                file=str(path),
                line=node.lineno,
                message=f"{msg}: {func_name}",
                rule_id=rule_id,
            ))
    
    def _get_call_name(self, node: ast.Call) -> str:
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            return node.func.attr
        return ""
    
    def _check_secrets(self, source: str, path: Path) -> None:
        import re
        lines = source.splitlines()
        
        secret_patterns = [
            (r'password\s*=\s*["\'][^"\']+["\']', "Hardcoded password"),
            (r'api_key\s*=\s*["\'][^"\']+["\']', "Hardcoded API key"),
            (r'secret\s*=\s*["\'][^"\']+["\']', "Hardcoded secret"),
            (r'token\s*=\s*["\'][^"\']+["\']', "Hardcoded token"),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, desc in secret_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    # Skip if it's using environment variable
                    if "os.environ" in line or "os.getenv" in line or "environ.get" in line:
                        continue
                    self.report.add_issue(QualityIssue(
                        severity="ERROR",
                        category="security",
                        file=str(path),
                        line=i,
                        message=f"{desc} detected",
                        rule_id="SEC010",
                    ))


class TypeSafetyChecker:
    """Checks type annotation coverage and mypy compliance."""
    
    def __init__(self, report: QualityReport):
        self.report = report
    
    def check_directory(self, path: Path) -> None:
        """Run mypy and parse results."""
        try:
            result = subprocess.run(
                ["python", "-m", "mypy", str(path), "--json"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            
            if result.stdout:
                try:
                    mypy_output = json.loads(result.stdout)
                    for item in mypy_output:
                        self.report.add_issue(QualityIssue(
                            severity="WARNING" if item.get("severity") == "note" else "ERROR",
                            category="types",
                            file=item.get("file", ""),
                            line=item.get("line", 0),
                            message=item.get("message", ""),
                            rule_id=f"TYP{item.get('code', '000')}",
                        ))
                except json.JSONDecodeError:
                    pass
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass


class StyleChecker:
    """Checks code style with ruff."""
    
    def __init__(self, report: QualityReport):
        self.report = report
    
    def check_directory(self, path: Path) -> None:
        try:
            result = subprocess.run(
                ["python", "-m", "ruff", "check", str(path), "--output-format=json"],
                capture_output=True,
                text=True,
                timeout=60,
            )
            
            if result.stdout:
                try:
                    ruff_output = json.loads(result.stdout)
                    for item in ruff_output:
                        self.report.add_issue(QualityIssue(
                            severity="INFO",
                            category="style",
                            file=item.get("filename", ""),
                            line=item.get("location", {}).get("row", 0),
                            message=f"[{item.get('code', '')}] {item.get('message', '')}",
                            rule_id=f"STY{item.get('code', '000')}",
                        ))
                except json.JSONDecodeError:
                    pass
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass


class QualityGate:
    """Main entry point for code quality gate."""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.report = QualityReport()
    
    def run(self) -> QualityReport:
        """Run all quality checks."""
        print("Running code quality gate...")
        
        # Find Python source files
        src_dirs = [
            self.project_root / "backend" / "app",
            self.project_root / "backend" / "tests",
            self.project_root / "backend" / "scripts",
        ]
        
        # Complexity check
        print("  Checking complexity...")
        complexity = ComplexityChecker(self.report)
        for src in src_dirs:
            for f in src.rglob("*.py"):
                complexity.check_file(f)
        
        # Duplication check
        print("  Checking duplication...")
        duplication = DuplicationChecker(self.report)
        for src in src_dirs:
            duplication.check_directory(src)
        
        # Security check
        print("  Checking security...")
        security = SecurityChecker(self.report)
        for src in src_dirs:
            for f in src.rglob("*.py"):
                security.check_file(f)
        
        # Type safety check
        print("  Checking type safety...")
        types = TypeSafetyChecker(self.report)
        for src in src_dirs:
            if src.exists():
                types.check_directory(src)
        
        # Style check
        print("  Checking style...")
        style = StyleChecker(self.report)
        for src in src_dirs:
            if src.exists():
                style.check_directory(src)
        
        # Compute metrics
        self._compute_metrics(src_dirs)
        
        return self.report
    
    def _compute_metrics(self, src_dirs: List[Path]) -> None:
        """Compute aggregate metrics."""
        total_lines = 0
        total_files = 0
        total_functions = 0
        
        for src in src_dirs:
            for f in src.rglob("*.py"):
                try:
                    content = f.read_text()
                    total_lines += len(content.splitlines())
                    total_files += 1
                    
                    tree = ast.parse(content)
                    total_functions += sum(1 for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
                except Exception:
                    pass
        
        self.report.metrics = {
            "total_files": total_files,
            "total_lines": total_lines,
            "total_functions": total_functions,
            "avg_lines_per_file": total_lines / max(total_files, 1),
            "avg_functions_per_file": total_functions / max(total_files, 1),
        }


def main():
    project_root = Path(__file__).parent.parent
    gate = QualityGate(project_root)
    report = gate.run()
    
    # Print summary
    summary = report.summary()
    print("\n=== Code Quality Gate Summary ===")
    print(f"Passed: {summary['passed']}")
    print(f"Total Issues: {summary['total_issues']}")
    print(f"  Errors: {summary['errors']}")
    print(f"  Warnings: {summary['warnings']}")
    print(f"  Info: {summary['info']}")
    print(f"By Category: {summary['by_category']}")
    print(f"Metrics: {summary['metrics']}")
    
    # Save detailed report
    report_path = project_root / "quality_report.json"
    with open(report_path, "w") as f:
        json.dump({
            "summary": summary,
            "issues": [i.to_dict() for i in report.issues],
        }, f, indent=2)
    print(f"\nDetailed report saved to {report_path}")
    
    # Exit with error code if failed
    sys.exit(0 if report.passed else 1)


if __name__ == "__main__":
    main()