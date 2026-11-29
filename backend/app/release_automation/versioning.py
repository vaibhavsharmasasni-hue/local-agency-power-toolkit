"""
Version Management - Kilo Area 7
Handles semantic versioning, version bumping, and version metadata.
"""

import re
import subprocess
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)


class VersionStrategy(str, Enum):
    """Version bump strategy."""
    PATCH = "patch"
    MINOR = "minor"
    MAJOR = "major"
    PRE_RELEASE = "pre_release"
    BUILD = "build"


@dataclass
class VersionInfo:
    """Complete version information."""
    major: int
    minor: int
    patch: int
    pre_release: str = ""
    build: str = ""

    def __str__(self) -> str:
        version = f"{self.major}.{self.minor}.{self.patch}"
        if self.pre_release:
            version += f"-{self.pre_release}"
        if self.build:
            version += f"+{self.build}"
        return version

    def to_tuple(self) -> Tuple[int, int, int, str, str]:
        """Convert to tuple for comparison."""
        return (self.major, self.minor, self.patch, self.pre_release, self.build)

    @classmethod
    def parse(cls, version_string: str) -> "VersionInfo":
        """Parse version string (semver)."""
        # Remove leading 'v' if present
        version_string = version_string.lstrip("v")

        # Parse semver: major.minor.patch[-pre_release][+build]
        pattern = r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?$"
        match = re.match(pattern, version_string)

        if not match:
            raise ValueError(f"Invalid version string: {version_string}")

        major, minor, patch, pre_release, build = match.groups()
        return cls(
            major=int(major),
            minor=int(minor),
            patch=int(patch),
            pre_release=pre_release or "",
            build=build or "",
        )

    def bump(self, strategy: VersionStrategy, pre_release_id: str = "") -> "VersionInfo":
        """Create new version with bump applied."""
        if strategy == VersionStrategy.MAJOR:
            return VersionInfo(self.major + 1, 0, 0)
        elif strategy == VersionStrategy.MINOR:
            return VersionInfo(self.major, self.minor + 1, 0)
        elif strategy == VersionStrategy.PATCH:
            return VersionInfo(self.major, self.minor, self.patch + 1)
        elif strategy == VersionStrategy.PRE_RELEASE:
            if self.pre_release:
                # Increment pre-release
                match = re.match(r"^(.+?)\.(\d+)$", self.pre_release)
                if match:
                    base, num = match.groups()
                    return VersionInfo(self.major, self.minor, self.patch, f"{base}.{int(num) + 1}")
                else:
                    return VersionInfo(self.major, self.minor, self.patch, f"{self.pre_release}.1")
            else:
                # Start pre-release from next patch
                return VersionInfo(self.major, self.minor, self.patch + 1, pre_release_id or "alpha.1")
        elif strategy == VersionStrategy.BUILD:
            # Increment build metadata
            if self.build:
                match = re.match(r"^(.+?)\.(\d+)$", self.build)
                if match:
                    base, num = match.groups()
                    return VersionInfo(self.major, self.minor, self.patch, self.pre_release, f"{base}.{int(num) + 1}")
            return VersionInfo(self.major, self.minor, self.patch, self.pre_release, "build.1")


@dataclass
class VersionConfig:
    """Configuration for version management."""
    version_file: str = "VERSION"
    changelog_file: str = "CHANGELOG.md"
    tag_prefix: str = "v"
    branch_pattern: str = r"^(main|master|release/.*|hotfix/.*)$"
    pre_release_branches: List[str] = field(default_factory=lambda: ["develop", "feature/*"])
    auto_tag: bool = True
    sign_tags: bool = False


class VersionManager:
    """
    Manages project versioning with semantic versioning support.
    """

    def __init__(self, project_root: str = ".", config: VersionConfig = None):
        self.project_root = Path(project_root).resolve()
        self.config = config or VersionConfig()
        self._current_version: Optional[VersionInfo] = None

    def get_current_version(self) -> VersionInfo:
        """Get current version from VERSION file or git tags."""
        if self._current_version:
            return self._current_version

        # Try VERSION file first
        version_file = self.project_root / self.config.version_file
        if version_file.exists():
            content = version_file.read_text().strip()
            try:
                self._current_version = VersionInfo.parse(content)
                return self._current_version
            except ValueError:
                pass

        # Fall back to git tags
        self._current_version = self._get_version_from_git()
        return self._current_version

    def _get_version_from_git(self) -> VersionInfo:
        """Get latest version from git tags."""
        try:
            result = subprocess.run(
                ["git", "tag", "-l", f"{self.config.tag_prefix}*"],
                capture_output=True,
                text=True,
                cwd=self.project_root,
            )

            if result.returncode == 0 and result.stdout.strip():
                tags = result.stdout.strip().split("\n")
                versions = []
                for tag in tags:
                    tag = tag.strip()
                    if tag.startswith(self.config.tag_prefix):
                        version_str = tag[len(self.config.tag_prefix):]
                        try:
                            versions.append(VersionInfo.parse(version_str))
                        except ValueError:
                            pass

                if versions:
                    # Sort by version tuple
                    versions.sort(key=lambda v: v.to_tuple())
                    return versions[-1]

        except Exception as e:
            logger.debug(f"Failed to get version from git: {e}")

        # Default to 0.1.0
        return VersionInfo(0, 1, 0)

    def set_version(self, version: VersionInfo) -> None:
        """Set current version and update VERSION file."""
        self._current_version = version
        version_file = self.project_root / self.config.version_file
        version_file.write_text(str(version))
        logger.info(f"Version set to {version}")

    def bump_version(
        self,
        strategy: VersionStrategy,
        pre_release_id: str = "",
    ) -> VersionInfo:
        """Bump version according to strategy."""
        current = self.get_current_version()
        new_version = current.bump(strategy, pre_release_id)
        self.set_version(new_version)
        return new_version

    def create_git_tag(self, version: VersionInfo = None, message: str = None) -> bool:
        """Create git tag for version."""
        version = version or self.get_current_version()
        tag = f"{self.config.tag_prefix}{version}"

        try:
            cmd = ["git", "tag"]
            if self.config.sign_tags:
                cmd.append("-s")
            cmd.extend(["-a", tag])

            if message:
                cmd.extend(["-m", message])
            else:
                cmd.extend(["-m", f"Release {tag}"])

            result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.project_root)

            if result.returncode == 0:
                logger.info(f"Created git tag: {tag}")
                return True
            else:
                logger.error(f"Failed to create tag: {result.stderr}")
                return False

        except Exception as e:
            logger.error(f"Error creating git tag: {e}")
            return False

    def push_tags(self) -> bool:
        """Push tags to remote."""
        try:
            result = subprocess.run(
                ["git", "push", "--tags"],
                capture_output=True,
                text=True,
                cwd=self.project_root,
            )
            return result.returncode == 0
        except Exception:
            return False

    def get_version_metadata(self) -> Dict[str, Any]:
        """Get comprehensive version metadata."""
        version = self.get_current_version()

        # Get git info
        git_info = self._get_git_info()

        return {
            "version": str(version),
            "major": version.major,
            "minor": version.minor,
            "patch": version.patch,
            "pre_release": version.pre_release,
            "build": version.build,
            "is_pre_release": bool(version.pre_release),
            "is_stable": not version.pre_release,
            "git": git_info,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _get_git_info(self) -> Dict[str, Any]:
        """Get git repository information."""
        info = {}

        try:
            # Current commit
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                cwd=self.project_root,
            )
            if result.returncode == 0:
                info["commit"] = result.stdout.strip()[:12]

            # Current branch
            result = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                capture_output=True,
                text=True,
                cwd=self.project_root,
            )
            if result.returncode == 0:
                info["branch"] = result.stdout.strip()

            # Dirty status
            result = subprocess.run(
                ["git", "status", "--porcelain"],
                capture_output=True,
                text=True,
                cwd=self.project_root,
            )
            info["dirty"] = bool(result.stdout.strip())

            # Tag info
            result = subprocess.run(
                ["git", "describe", "--tags", "--always"],
                capture_output=True,
                text=True,
                cwd=self.project_root,
            )
            if result.returncode == 0:
                info["describe"] = result.stdout.strip()

        except Exception:
            pass

        return info

    def determine_bump_strategy(self, commit_messages: List[str] = None) -> VersionStrategy:
        """Determine version bump strategy from commit messages (Conventional Commits)."""
        if not commit_messages:
            # Get recent commits
            try:
                result = subprocess.run(
                    ["git", "log", "--oneline", "-20", "--pretty=format:%s"],
                    capture_output=True,
                    text=True,
                    cwd=self.project_root,
                )
                if result.returncode == 0:
                    commit_messages = result.stdout.strip().split("\n")
            except Exception:
                return VersionStrategy.PATCH

        # Conventional commit patterns
        has_breaking = False
        has_feature = False
        has_fix = False

        for msg in commit_messages:
            msg_lower = msg.lower()

            # Breaking change
            if "breaking change" in msg_lower or msg_lower.startswith("feat!") or msg_lower.startswith("fix!"):
                has_breaking = True

            # Features
            if msg_lower.startswith("feat") or msg_lower.startswith("feature"):
                has_feature = True

            # Fixes
            if msg_lower.startswith("fix") or msg_lower.startswith("bugfix"):
                has_fix = True

        if has_breaking:
            return VersionStrategy.MAJOR
        elif has_feature:
            return VersionStrategy.MINOR
        elif has_fix:
            return VersionStrategy.PATCH
        else:
            return VersionStrategy.PATCH

    def is_release_branch(self, branch: str = None) -> bool:
        """Check if current branch is a release branch."""
        if not branch:
            branch = self._get_git_info().get("branch", "")

        import re
        return bool(re.match(self.config.branch_pattern, branch))

    def is_pre_release_branch(self, branch: str = None) -> bool:
        """Check if current branch is a pre-release branch."""
        if not branch:
            branch = self._get_git_info().get("branch", "")

        for pattern in self.config.pre_release_branches:
            if pattern.endswith("*"):
                prefix = pattern[:-1]
                if branch.startswith(prefix):
                    return True
            elif branch == pattern:
                return True

        return False


# Global version manager
_version_manager: Optional["VersionManager"] = None


def get_version_manager() -> VersionManager:
    """Get the global version manager."""
    global _version_manager
    if _version_manager is None:
        _version_manager = VersionManager()
    return _version_manager


def set_version_manager(manager: VersionManager) -> None:
    """Set the global version manager."""
    global _version_manager
    _version_manager = manager