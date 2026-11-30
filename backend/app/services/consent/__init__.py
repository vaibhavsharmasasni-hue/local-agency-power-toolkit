"""
Consent Services Package — T-02

Centralized deny-by-default communication permission engine.
No regulatory compliance claims - technical controls only.
"""

from .authorization import AuthorizationResult, ConsentAuthorizationService

__all__ = [
    "AuthorizationResult",
    "ConsentAuthorizationService",
]