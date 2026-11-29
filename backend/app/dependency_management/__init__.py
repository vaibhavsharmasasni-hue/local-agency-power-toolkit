"""
Dependency Management - Kilo Area 5
Provides dependency scanning, updates, and vulnerability management.
"""

from .scanner import DependencyScanner, get_dependency_scanner
from .updater import DependencyUpdater, get_dependency_updater
from .policy import DependencyPolicy, get_dependency_policy

__all__ = [
    "DependencyScanner",
    "get_dependency_scanner",
    "DependencyUpdater",
    "get_dependency_updater",
    "DependencyPolicy",
    "get_dependency_policy",
]