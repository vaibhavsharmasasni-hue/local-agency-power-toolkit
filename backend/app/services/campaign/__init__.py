"""
Campaign Services Package — T-03

Simulation-only campaign configuration.
No live activation permitted.
"""

from .configuration import (
    CampaignConfig,
    CampaignConfigurationService,
    CampaignResult,
)

__all__ = [
    "CampaignConfig",
    "CampaignConfigurationService",
    "CampaignResult",
]