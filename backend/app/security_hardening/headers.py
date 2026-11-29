"""
Security Headers - Kilo Area 4
Provides secure HTTP headers middleware for FastAPI/Starlette.
"""

from typing import Dict, Optional, List
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp
import logging

logger = logging.getLogger(__name__)


class SecurityHeaders:
    """
    Manages security headers for HTTP responses.
    """

    # Default secure headers
    DEFAULT_HEADERS = {
        # Prevent clickjacking
        "X-Frame-Options": "DENY",

        # Prevent MIME type sniffing
        "X-Content-Type-Options": "nosniff",

        # Enable XSS protection (legacy but still useful)
        "X-XSS-Protection": "1; mode=block",

        # Referrer policy
        "Referrer-Policy": "strict-origin-when-cross-origin",

        # Permissions policy (feature policy)
        "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",

        # Cross-origin policies
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Cross-Origin-Embedder-Policy": "require-corp",

        # Remove server header
        "Server": "",
    }

    # HSTS header (only for HTTPS)
    HSTS_HEADER = "Strict-Transport-Security"
    HSTS_VALUE = "max-age=31536000; includeSubDomains; preload"

    # CSP header
    CSP_HEADER = "Content-Security-Policy"

    def __init__(
        self,
        custom_headers: Optional[Dict[str, str]] = None,
        csp_policy: Optional[str] = None,
        hsts_enabled: bool = True,
        hsts_max_age: int = 31536000,
        hsts_include_subdomains: bool = True,
        hsts_preload: bool = True,
    ):
        """
        Initialize security headers.

        Args:
            custom_headers: Additional custom headers
            csp_policy: Content Security Policy string
            hsts_enabled: Whether to enable HSTS
            hsts_max_age: HSTS max-age in seconds
            hsts_include_subdomains: Include subdomains in HSTS
            hsts_preload: Include preload in HSTS
        """
        self.headers = self.DEFAULT_HEADERS.copy()

        if custom_headers:
            self.headers.update(custom_headers)

        self.csp_policy = csp_policy or self._default_csp()
        self.hsts_enabled = hsts_enabled
        self.hsts_max_age = hsts_max_age
        self.hsts_include_subdomains = hsts_include_subdomains
        self.hsts_preload = hsts_preload

    def _default_csp(self) -> str:
        """Generate default CSP policy."""
        return (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self' https: wss:; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "object-src 'none';"
        )

    def get_hsts_value(self) -> str:
        """Build HSTS header value."""
        parts = [f"max-age={self.hsts_max_age}"]
        if self.hsts_include_subdomains:
            parts.append("includeSubDomains")
        if self.hsts_preload:
            parts.append("preload")
        return "; ".join(parts)

    def get_headers(self, request: Request = None, is_https: bool = True) -> Dict[str, str]:
        """Get headers for a response."""
        headers = self.headers.copy()

        # Add CSP
        headers[self.CSP_HEADER] = self.csp_policy

        # Add HSTS if HTTPS
        if is_https and self.hsts_enabled:
            headers[self.HSTS_HEADER] = self.get_hsts_value()

        # Remove empty headers
        return {k: v for k, v in headers.items() if v}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    ASGI middleware to add security headers to all responses.
    """

    def __init__(
        self,
        app: ASGIApp,
        security_headers: Optional[SecurityHeaders] = None,
        exempt_paths: List[str] = None,
    ):
        super().__init__(app)
        self.security_headers = security_headers or SecurityHeaders()
        self.exempt_paths = exempt_paths or ["/health", "/metrics", "/docs", "/openapi.json"]

    async def dispatch(self, request: Request, call_next) -> Response:
        # Check if path is exempt
        if request.url.path in self.exempt_paths:
            return await call_next(request)

        # Process request
        response = await call_next(request)

        # Determine if HTTPS
        is_https = (
            request.url.scheme == "https" or
            request.headers.get("x-forwarded-proto") == "https"
        )

        # Add security headers
        headers = self.security_headers.get_headers(request, is_https)

        for key, value in headers.items():
            response.headers[key] = value

        return response


def create_security_headers_middleware(
    csp_policy: str = None,
    hsts_enabled: bool = True,
    custom_headers: Dict[str, str] = None,
    exempt_paths: List[str] = None,
) -> type:
    """
    Factory function to create security headers middleware with custom config.

    Usage:
        app.add_middleware(create_security_headers_middleware(
            csp_policy="default-src 'self'",
            hsts_enabled=True,
        ))
    """
    headers = SecurityHeaders(
        csp_policy=csp_policy,
        hsts_enabled=hsts_enabled,
        custom_headers=custom_headers,
    )

    class ConfiguredMiddleware(SecurityHeadersMiddleware):
        def __init__(self, app: ASGIApp):
            super().__init__(app, security_headers=headers, exempt_paths=exempt_paths)

    return ConfiguredMiddleware


# Pre-configured middleware instances
def get_default_security_middleware() -> type:
    """Get middleware with default secure configuration."""
    return create_security_headers_middleware()


def get_strict_security_middleware() -> type:
    """Get middleware with strict security configuration."""
    return create_security_headers_middleware(
        csp_policy=(
            "default-src 'none'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "object-src 'none';"
        ),
        hsts_enabled=True,
    )


def get_development_security_middleware() -> type:
    """Get middleware with relaxed config for development."""
    return create_security_headers_middleware(
        csp_policy=(
            "default-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self' https: wss: http://localhost:* ws://localhost:*; "
            "frame-ancestors 'self'; "
            "base-uri 'self';"
        ),
        hsts_enabled=False,
        custom_headers={
            "X-Frame-Options": "SAMEORIGIN",
        },
    )


# Global security headers instance
_security_headers: Optional[SecurityHeaders] = None


def get_security_headers() -> SecurityHeaders:
    """Get the global security headers instance."""
    global _security_headers
    if _security_headers is None:
        _security_headers = SecurityHeaders()
    return _security_headers


def set_security_headers(headers: SecurityHeaders) -> None:
    """Set the global security headers instance."""
    global _security_headers
    _security_headers = headers