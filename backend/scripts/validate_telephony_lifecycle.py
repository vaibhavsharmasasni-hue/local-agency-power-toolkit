#!/usr/bin/env python3
"""
Kilo Improvement #1: Reusable Telephony Lifecycle Validation (CODING)

Validates that telephony state transitions follow the correct order:
QUEUED -> PERMISSION_CHECK -> AUTHORIZED -> SIMULATED_RINGING -> SIMULATED_CONNECTED -> IN_PROGRESS
-> {COMPLETED | FAILED | ESCALATED | CANCELLED | TIMEOUT}

Detects invalid transitions that would cause CallStateError at runtime.
"""

from __future__ import annotations

import sys
from typing import Set, Tuple

# Valid state transitions per provider.py validate_transition()
VALID_TRANSITIONS: Set[Tuple[str, str]] = {
    ("QUEUED", "PERMISSION_CHECK"),
    ("QUEUED", "FAILED"),
    ("PERMISSION_CHECK", "AUTHORIZED"),
    ("PERMISSION_CHECK", "REJECTED"),
    ("AUTHORIZED", "SIMULATED_RINGING"),
    ("AUTHORIZED", "FAILED"),
    ("SIMULATED_RINGING", "SIMULATED_CONNECTED"),
    ("SIMULATED_RINGING", "FAILED"),
    ("SIMULATED_CONNECTED", "IN_PROGRESS"),
    ("SIMULATED_CONNECTED", "FAILED"),
    ("IN_PROGRESS", "COMPLETED"),
    ("IN_PROGRESS", "FAILED"),
    ("IN_PROGRESS", "ESCALATED"),
    ("IN_PROGRESS", "CANCELLED"),
    ("IN_PROGRESS", "TIMEOUT"),
    ("ESCALATED", "COMPLETED"),
    ("ESCALATED", "FAILED"),
    ("ESCALATED", "CANCELLED"),
}

TERMINAL_STATES = {"COMPLETED", "FAILED", "CANCELLED", "BLOCKED"}


def validate_transition_sequence(states: list[str]) -> list[str]:
    """
    Validate a sequence of call states follows valid transitions.

    Returns list of error messages (empty if valid).
    """
    errors = []
    for i in range(len(states) - 1):
        from_state = states[i]
        to_state = states[i + 1]

        if (from_state, to_state) not in VALID_TRANSITIONS:
            errors.append(
                f"Invalid transition at step {i}: {from_state} -> {to_state}"
            )

    return errors


def validate_lifecycle_file(filepath: str) -> list[str]:
    """
    Scan a Python file for state transition patterns and validate them.

    Looks for patterns like: _transition_state(call_id, CallState.X, ...)
    and validates the sequence.
    """
    import re

    errors = []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except OSError:
        return [f"Cannot read file: {filepath}"]

    # Find all state transitions in the file with line numbers
    # Pattern: _transition_state(call_id, CallState.STATE_NAME, ...)
    transitions = []
    for match in re.finditer(
        r"_transition_state\([^,]+,\s*CallState\.(\w+)",
        content,
    ):
        state = match.group(1)
        line_no = content[: match.start()].count("\n") + 1
        transitions.append((state, line_no))

    if not transitions:
        return []  # No transitions found, nothing to validate

    # Find all function definition line numbers to separate methods
    func_def_lines = set()
    for match in re.finditer(r"^\s*(async\s+)?def\s+\w+", content, re.MULTILINE):
        # Count newlines before this match to get line number
        line_no = content[: match.start()].count("\n") + 1
        func_def_lines.add(line_no)

    # Validate consecutive transitions within the same method
    for i in range(len(transitions) - 1):
        from_state, from_line = transitions[i]
        to_state, to_line = transitions[i + 1]

        # Skip if there's a function definition between them (different methods)
        has_func_between = any(
            from_line < fd < to_line for fd in func_def_lines
        )
        if has_func_between:
            continue

        if (from_state, to_state) not in VALID_TRANSITIONS:
            errors.append(
                f"{filepath}: Invalid transition {from_state} -> {to_state} "
                f"(lines {from_line} -> {to_line})"
            )

    return errors


def main() -> int:
    print("=== Kilo Improvement #1: Telephony Lifecycle Validation ===\n")

    files_to_check = [
        "app/services/telephony/mock_provider.py",
        "app/services/telephony/provider.py",
    ]

    total_errors = 0
    for filepath in files_to_check:
        try:
            errors = validate_lifecycle_file(filepath)
            if errors:
                print(f"[FAIL] {filepath}:")
                for e in errors:
                    print(f"  {e}")
                total_errors += len(errors)
            else:
                print(f"[PASS] {filepath}: All transitions valid")
        except FileNotFoundError:
            print(f"[SKIP] {filepath}: Not found")

    if total_errors:
        print(f"\nRESULT: {total_errors} invalid transition(s) found")
        return 1

    print("\nRESULT: All telephony lifecycle transitions valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
