"""Canonical rate limiter module — single ownership for all rate-limited routes.

All rate-limited endpoints import the same Limiter instance from this module,
so @limiter.limit() decorators capture one shared object in their closures.
This eliminates duplicate limiter ownership and closure-binding drift.

No TESTING/disable logic lives here — environment-based overrides belong in
the application factory (main.py), not in route modules.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
