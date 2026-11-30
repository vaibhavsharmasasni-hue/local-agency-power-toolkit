"""
Dependency Management - Kilo Area 5
Provides dependency scanning, updates, and vulnerability management.
"""

from .policy import DependencyPolicy, get_dependency_policy
from .scanner import DependencyScanner, get_dependency_scanner
from .updater import DependencyUpdater, get_dependency_updater

__all__ = [
    "DependencyPolicy",
    "DependencyScanner",
    "DependencyUpdater",
    "get_dependency_policy",
    "get_dependency_scanner",
    "get_dependency_updater",
]