"""
Input Validation - Kilo Area 4
Provides comprehensive input validation and sanitization.
"""

import re
import html
import json
from typing import Any, Dict, List, Optional, Union, Callable
from dataclasses import dataclass
from urllib.parse import urlparse
import phonenumbers
from email_validator import validate_email, EmailNotValidError
import logging

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of input validation."""
    valid: bool
    value: Any = None
    errors: List[str] = None
    sanitized: Any = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class InputValidator:
    """
    Comprehensive input validator with built-in rules for common types.
    """

    def __init__(self):
        self._custom_validators: Dict[str, Callable] = {}

    def register_validator(self, name: str, validator: Callable[[Any], ValidationResult]) -> None:
        """Register a custom validator."""
        self._custom_validators[name] = validator

    def validate(self, value: Any, rules: List[str], **kwargs) -> ValidationResult:
        """
        Validate a value against a list of rules.

        Args:
            value: Value to validate
            rules: List of rule names (e.g., ["required", "email", "max_length:100"])
            **kwargs: Additional arguments for rules

        Returns:
            ValidationResult
        """
        errors = []
        sanitized = value

        for rule in rules:
            if ":" in rule:
                rule_name, rule_arg = rule.split(":", 1)
            else:
                rule_name, rule_arg = rule, None

            result = self._apply_rule(sanitized, rule_name, rule_arg, **kwargs)
            if not result.valid:
                errors.extend(result.errors)
            if result.sanitized is not None:
                sanitized = result.sanitized

        return ValidationResult(
            valid=len(errors) == 0,
            value=value,
            errors=errors,
            sanitized=sanitized if errors == [] else None,
        )

    def _apply_rule(
        self,
        value: Any,
        rule: str,
        arg: str = None,
        **kwargs
    ) -> ValidationResult:
        """Apply a single validation rule."""

        # Required
        if rule == "required":
            if value is None or (isinstance(value, str) and not value.strip()):
                return ValidationResult(valid=False, errors=["This field is required"])
            return ValidationResult(valid=True, value=value)

        # Type checks
        if rule == "string":
            if not isinstance(value, str):
                return ValidationResult(valid=False, errors=["Must be a string"])
            return ValidationResult(valid=True, value=value)

        if rule == "integer":
            try:
                return ValidationResult(valid=True, value=int(value), sanitized=int(value))
            except (ValueError, TypeError):
                return ValidationResult(valid=False, errors=["Must be an integer"])

        if rule == "float":
            try:
                return ValidationResult(valid=True, value=float(value), sanitized=float(value))
            except (ValueError, TypeError):
                return ValidationResult(valid=False, errors=["Must be a number"])

        if rule == "boolean":
            if isinstance(value, bool):
                return ValidationResult(valid=True, value=value)
            if isinstance(value, str):
                if value.lower() in ("true", "1", "yes", "on"):
                    return ValidationResult(valid=True, value=True, sanitized=True)
                if value.lower() in ("false", "0", "no", "off"):
                    return ValidationResult(valid=True, value=False, sanitized=False)
            return ValidationResult(valid=False, errors=["Must be a boolean"])

        if rule == "json":
            if isinstance(value, str):
                try:
                    parsed = json.loads(value)
                    return ValidationResult(valid=True, value=parsed, sanitized=parsed)
                except json.JSONDecodeError:
                    return ValidationResult(valid=False, errors=["Invalid JSON"])
            return ValidationResult(valid=False, errors=["Must be a JSON string"])

        # String length
        if rule == "min_length":
            length = int(arg) if arg else 0
            if isinstance(value, str) and len(value) < length:
                return ValidationResult(valid=False, errors=[f"Must be at least {length} characters"])
            return ValidationResult(valid=True, value=value)

        if rule == "max_length":
            length = int(arg) if arg else 10000
            if isinstance(value, str) and len(value) > length:
                return ValidationResult(valid=False, errors=[f"Must be at most {length} characters"])
            return ValidationResult(valid=True, value=value)

        # Pattern matching
        if rule == "pattern":
            pattern = arg or kwargs.get("pattern")
            if pattern and isinstance(value, str):
                if not re.match(pattern, value):
                    return ValidationResult(valid=False, errors=[f"Does not match required pattern"])
            return ValidationResult(valid=True, value=value)

        if rule == "regex":
            return self._apply_rule(value, "pattern", arg, **kwargs)

        # Format validators
        if rule == "email":
            if not isinstance(value, str):
                return ValidationResult(valid=False, errors=["Must be a string"])
            try:
                valid = validate_email(value)
                return ValidationResult(valid=True, value=valid.email, sanitized=valid.email)
            except EmailNotValidError as e:
                return ValidationResult(valid=False, errors=[str(e)])

        if rule == "phone":
            if not isinstance(value, str):
                return ValidationResult(valid=False, errors=["Must be a string"])
            try:
                parsed = phonenumbers.parse(value, None)
                if phonenumbers.is_valid_number(parsed):
                    formatted = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
                    return ValidationResult(valid=True, value=formatted, sanitized=formatted)
                else:
                    return ValidationResult(valid=False, errors=["Invalid phone number"])
            except phonenumbers.NumberParseException:
                return ValidationResult(valid=False, errors=["Invalid phone number format"])

        if rule == "url":
            if not isinstance(value, str):
                return ValidationResult(valid=False, errors=["Must be a string"])
            parsed = urlparse(value)
            if parsed.scheme in ("http", "https") and parsed.netloc:
                return ValidationResult(valid=True, value=value)
            return ValidationResult(valid=False, errors=["Invalid URL"])

        if rule == "uuid":
            if not isinstance(value, str):
                return ValidationResult(valid=False, errors=["Must be a string"])
            uuid_pattern = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
            if re.match(uuid_pattern, value, re.IGNORECASE):
                return ValidationResult(valid=True, value=value)
            return ValidationResult(valid=False, errors=["Invalid UUID format"])

        # Numeric ranges
        if rule == "min":
            min_val = float(arg) if arg else 0
            try:
                num = float(value)
                if num < min_val:
                    return ValidationResult(valid=False, errors=[f"Must be at least {min_val}"])
                return ValidationResult(valid=True, value=num, sanitized=num)
            except (ValueError, TypeError):
                return ValidationResult(valid=False, errors=["Must be a number"])

        if rule == "max":
            max_val = float(arg) if arg else 1000000
            try:
                num = float(value)
                if num > max_val:
                    return ValidationResult(valid=False, errors=[f"Must be at most {max_val}"])
                return ValidationResult(valid=True, value=num, sanitized=num)
            except (ValueError, TypeError):
                return ValidationResult(valid=False, errors=["Must be a number"])

        # Enum/choice
        if rule == "in" or rule == "choices":
            choices = arg.split(",") if arg else kwargs.get("choices", [])
            choices = [c.strip() for c in choices]
            if value not in choices:
                return ValidationResult(valid=False, errors=[f"Must be one of: {', '.join(choices)}"])
            return ValidationResult(valid=True, value=value)

        # Sanitization rules
        if rule == "strip":
            if isinstance(value, str):
                return ValidationResult(valid=True, value=value.strip(), sanitized=value.strip())
            return ValidationResult(valid=True, value=value)

        if rule == "lower":
            if isinstance(value, str):
                return ValidationResult(valid=True, value=value.lower(), sanitized=value.lower())
            return ValidationResult(valid=True, value=value)

        if rule == "upper":
            if isinstance(value, str):
                return ValidationResult(valid=True, value=value.upper(), sanitized=value.upper())
            return ValidationResult(valid=True, value=value)

        if rule == "no_html":
            if isinstance(value, str):
                sanitized = html.escape(value)
                return ValidationResult(valid=True, value=value, sanitized=sanitized)
            return ValidationResult(valid=True, value=value)

        if rule == "no_script":
            if isinstance(value, str):
                # Remove script tags
                sanitized = re.sub(r"<script[^>]*>.*?</script>", "", value, flags=re.IGNORECASE | re.DOTALL)
                sanitized = re.sub(r"javascript:", "", sanitized, flags=re.IGNORECASE)
                sanitized = re.sub(r"on\w+\s*=", "", sanitized, flags=re.IGNORECASE)
                return ValidationResult(valid=True, value=value, sanitized=sanitized)
            return ValidationResult(valid=True, value=value)

        if rule == "sql_safe":
            if isinstance(value, str):
                # Basic SQL injection prevention
                dangerous = ["'", '"', ";", "--", "/*", "*/", "xp_", "sp_", "exec", "execute"]
                sanitized = value
                for d in dangerous:
                    sanitized = sanitized.replace(d, "")
                return ValidationResult(valid=True, value=value, sanitized=sanitized)
            return ValidationResult(valid=True, value=value)

        # Custom validators
        if rule in self._custom_validators:
            return self._custom_validators[rule](value)

        # Unknown rule
        return ValidationResult(valid=True, value=value, errors=[f"Unknown validation rule: {rule}"])

    def validate_dict(
        self,
        data: Dict[str, Any],
        schema: Dict[str, List[str]],
        **kwargs
    ) -> Dict[str, ValidationResult]:
        """
        Validate a dictionary against a schema.

        Args:
            data: Input data
            schema: Field -> rules mapping
            **kwargs: Additional arguments passed to validate()

        Returns:
            Dict of field -> ValidationResult
        """
        results = {}
        for field, rules in schema.items():
            value = data.get(field)
            results[field] = self.validate(value, rules, **kwargs)
        return results

    def is_valid(self, data: Dict[str, Any], schema: Dict[str, List[str]]) -> bool:
        """Check if all fields in schema are valid."""
        results = self.validate_dict(data, schema)
        return all(r.valid for r in results.values())

    def get_errors(self, data: Dict[str, Any], schema: Dict[str, List[str]]) -> Dict[str, List[str]]:
        """Get validation errors for all fields."""
        results = self.validate_dict(data, schema)
        return {field: r.errors for field, r in results.items() if r.errors}

    def sanitize_dict(
        self,
        data: Dict[str, Any],
        schema: Dict[str, List[str]],
    ) -> Dict[str, Any]:
        """Sanitize a dictionary according to schema."""
        results = self.validate_dict(data, schema)
        sanitized = {}
        for field, result in results.items():
            if result.valid:
                sanitized[field] = result.sanitized if result.sanitized is not None else result.value
            else:
                sanitized[field] = data.get(field)
        return sanitized


# Pre-built schemas for common use cases
SCHEMAS = {
    "campaign_create": {
        "name": ["required", "string", "min_length:1", "max_length:200", "strip", "no_script"],
        "description": ["string", "max_length:2000", "strip", "no_script"],
        "status": ["in:ACTIVE,PAUSED,DRAFT,COMPLETED"],
    },
    "consent_record": {
        "contact_id": ["required", "uuid"],
        "channel": ["required", "in:EMAIL,VOICE,SMS,LINKEDIN,WHATSAPP,MANUAL"],
        "contact_value": ["required", "string", "max_length:500", "strip"],
        "consent_type": ["required", "in:IMPLICIT,EXPLICIT,DOUBLE_OPT_IN"],
        "status": ["required", "in:GRANTED,REVOKED,EXPIRED,DNC,OPTED_OUT"],
    },
    "scheduler_job": {
        "job_type": ["required", "string", "max_length:100", "strip"],
        "campaign_id": ["required", "uuid"],
        "contact_id": ["uuid"],
        "priority": ["integer", "min:0", "max:1000"],
        "max_retries": ["integer", "min:0", "max:20"],
    },
    "followup_template": {
        "name": ["required", "string", "min_length:1", "max_length:200", "strip", "no_script"],
        "template_type": ["required", "in:INITIAL,NURTURE,OBJECTION,PROPOSAL,CLOSING,REENGAGEMENT,CUSTOM"],
        "channel": ["required", "in:EMAIL,VOICE,SMS,LINKEDIN,WHATSAPP,MANUAL"],
        "subject_template": ["string", "max_length:500", "strip", "no_script"],
        "body_template": ["required", "string", "max_length:10000", "strip", "no_script"],
        "delay_hours": ["integer", "min:0", "max:8760"],
        "priority": ["integer", "min:0", "max:1000"],
    },
    "webhook_endpoint": {
        "name": ["required", "string", "min_length:1", "max_length:200", "strip", "no_script"],
        "url": ["required", "url"],
        "events": ["json"],
        "secret": ["string", "max_length:500"],
    },
    "simulation_call": {
        "campaign_id": ["required", "uuid"],
        "from_number": ["required", "phone"],
        "to_number": ["required", "phone"],
        "contact_id": ["uuid"],
        "direction": ["required", "in:INBOUND,OUTBOUND"],
        "simulate_duration_seconds": ["integer", "min:10", "max:3600"],
    },
}


def validate_request(data: Dict[str, Any], schema_name: str) -> ValidationResult:
    """Convenience function to validate against a pre-built schema."""
    validator = get_input_validator()
    schema = SCHEMAS.get(schema_name)
    if not schema:
        return ValidationResult(valid=False, errors=[f"Unknown schema: {schema_name}"])

    results = validator.validate_dict(data, schema)
    errors = {}
    for field, result in results.items():
        if result.errors:
            errors[field] = result.errors

    return ValidationResult(
        valid=len(errors) == 0,
        value=data,
        errors=[f"{k}: {', '.join(v)}" for k, v in errors.items()],
    )


# Global input validator
_input_validator: Optional[InputValidator] = None


def get_input_validator() -> InputValidator:
    """Get the global input validator."""
    global _input_validator
    if _input_validator is None:
        _input_validator = InputValidator()
    return _input_validator


def set_input_validator(validator: InputValidator) -> None:
    """Set the global input validator."""
    global _input_validator
    _input_validator = validator