"""
Telephony Services Package — T-01 through T-04

Simulation-only telephony infrastructure.
No live provider activation permitted.
"""

from .provider import (
    AudioStreamConfig,
    CallEvent,
    CallRequest,
    CallResult,
    CallState,
    CallStateError,
    TelephonyProvider,
    validate_transition,
    VALID_TRANSITIONS,
)
from .mock_provider import MockTelephonyProvider


class TelephonyProviderFactory:
    """Factory for creating telephony provider instances."""

    _providers: dict[str, type[TelephonyProvider]] = {
        "mock": MockTelephonyProvider,
    }

    @classmethod
    def register_provider(cls, name: str, provider_class: type[TelephonyProvider]) -> None:
        """Register a new provider implementation."""
        cls._providers[name] = provider_class

    @classmethod
    def create_provider(cls, name: str, **kwargs) -> TelephonyProvider:
        """Create a provider instance by name."""
        if name not in cls._providers:
            raise ValueError(f"Unknown provider: {name}. Available: {list(cls._providers.keys())}")
        return cls._providers[name](**kwargs)

    @classmethod
    def get_available_providers(cls) -> list[str]:
        """Get list of available provider names."""
        return list(cls._providers.keys())


# Default provider for simulation-only operation
DEFAULT_PROVIDER = "mock"


def get_default_provider(**kwargs) -> TelephonyProvider:
    """Get the default simulation-only provider."""
    return TelephonyProviderFactory.create_provider(DEFAULT_PROVIDER, **kwargs)


__all__ = [
    # Provider interface
    "TelephonyProvider",
    "TelephonyProviderFactory",
    "get_default_provider",
    "DEFAULT_PROVIDER",
    # Core types
    "CallState",
    "CallEvent",
    "CallRequest",
    "CallResult",
    "AudioStreamConfig",
    "CallStateError",
    "validate_transition",
    "VALID_TRANSITIONS",
    # Implementations
    "MockTelephonyProvider",
]