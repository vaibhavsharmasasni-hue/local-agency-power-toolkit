"""
Release Automation - Kilo Area 7
Provides automated release management, versioning, and deployment.
"""

from .versioning import VersionManager, VersionStrategy, get_version_manager
from .changelog import ChangelogGenerator, get_changelog_generator
from .release import ReleaseManager, ReleaseConfig, get_release_manager

__all__ = [
    "VersionManager",
    "VersionStrategy",
    "get_version_manager",
    "ChangelogGenerator",
    "get_changelog_generator",
    "ReleaseManager",
    "ReleaseConfig",
    "get_release_manager",
]