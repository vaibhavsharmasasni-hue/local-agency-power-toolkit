"""
Release Automation - Kilo Area 7
Provides automated release management, versioning, and deployment.
"""

from .changelog import ChangelogGenerator, get_changelog_generator
from .release import ReleaseConfig, ReleaseManager, get_release_manager
from .versioning import VersionManager, VersionStrategy, get_version_manager

__all__ = [
    "ChangelogGenerator",
    "ReleaseConfig",
    "ReleaseManager",
    "VersionManager",
    "VersionStrategy",
    "get_changelog_generator",
    "get_release_manager",
    "get_version_manager",
]