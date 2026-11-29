"""
Consent Services Package — T-02

Centralized deny-by-default communication permission engine.
No regulatory compliance claims - technical controls only.
"""

from .authorization import ConsentAuthorizationService, AuthorizationResult

__all__ = [
    "ConsentAuthorizationService",
    "AuthorizationResult",
]