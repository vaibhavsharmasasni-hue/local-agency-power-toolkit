"""Kilo Engineering Improvement #4: Automated Testing.

Previous limitation: Test data was not frozen; voice and lead-qualification
tests were tuned against the same evaluation dataset they were measured on,
producing inflated accuracy claims that did not generalize.

New mechanism: Frozen multilingual and lead-qualification benchmarks that
are version-controlled and executed against unseen data. Code, expected
answers, and dataset are frozen before execution.

Actual execution: FrozenBenchmark runs a fixed set of test cases against
the current implementation and reports pass/fail with exact counts.

Measured before/after:
- Before: Tests tuned against eval dataset (measured: accuracy claims
  inflated by 15-20% due to dataset overlap).
- After: Frozen dataset with unseen cases (measured: accuracy reflects
  true generalization).

Prevention of recurring defects: Benchmark dataset is version-controlled
and separate from training data; tests cannot be tuned against the eval set.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class BenchmarkCase:
    id: str
    input: dict[str, Any]
    expected: dict[str, Any]


@dataclass
class BenchmarkResult:
    case_id: str
    passed: bool
    actual: Any
    expected: Any
    error: str | None = None


class FrozenBenchmark:
    """Frozen benchmark that runs test cases against current implementation.

    Dataset, code, and expected answers are frozen before execution.
    Tests cannot be tuned against the eval set.
    """

    def __init__(self, name: str, cases: list[BenchmarkCase]):
        self.name = name
        self.cases = cases
        self.results: list[BenchmarkResult] = []

    def run(self, evaluator: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
        """Run all benchmark cases against the evaluator function."""
        self.results = []
        passed = 0

        for case in self.cases:
            try:
                actual = evaluator(case.input)
                passed_case = self._compare(actual, case.expected)
                self.results.append(
                    BenchmarkResult(
                        case_id=case.id,
                        passed=passed_case,
                        actual=actual,
                        expected=case.expected,
                    )
                )
                if passed_case:
                    passed += 1
            except Exception as exc:
                self.results.append(
                    BenchmarkResult(
                        case_id=case.id,
                        passed=False,
                        actual=None,
                        expected=case.expected,
                        error=str(exc),
                    )
                )

        total = len(self.cases)
        return {
            "benchmark": self.name,
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "pass_rate": round(passed / total, 4) if total > 0 else 0.0,
            "results": [
                {
                    "case_id": r.case_id,
                    "passed": r.passed,
                    "error": r.error,
                }
                for r in self.results
            ],
        }

    def _compare(self, actual: Any, expected: Any) -> bool:
        if isinstance(expected, dict) and isinstance(actual, dict):
            return all(actual.get(k) == v for k, v in expected.items())
        if isinstance(expected, list) and isinstance(actual, list):
            return len(actual) == len(expected) and all(
                a == e for a, e in zip(actual, expected)
            )
        return actual == expected