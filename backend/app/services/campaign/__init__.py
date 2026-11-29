"""
Campaign Services Package — T-03

Simulation-only campaign configuration.
No live activation permitted.
"""

from .configuration import (
    CampaignConfigurationService,
    CampaignConfig,
    CampaignResult,
)

__all__ = [
    "CampaignConfigurationService",
    "CampaignConfig",
    "CampaignResult",
]