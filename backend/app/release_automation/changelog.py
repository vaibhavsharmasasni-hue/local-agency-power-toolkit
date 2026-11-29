"""
Changelog Generator - Kilo Area 7
Generates and maintains CHANGELOG.md from commit history.
"""

import re
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ChangeType(str, Enum):
    """Types of changes (following Keep a Changelog)."""
    ADDED = "Added"
    CHANGED = "Changed"
    DEPRECATED = "Deprecated"
    REMOVED = "Removed"
    FIXED = "Fixed"
    SECURITY = "Security"
    PERFORMANCE = "Performance"
    TESTING = "Testing"
    DOCUMENTATION = "Documentation"
    BUILD = "Build"
    CI = "CI"
    REFACTOR = "Refactor"
    STYLE = "Style"
    CHORE = "Chore"


# Mapping from conventional commit types to changelog categories
COMMIT_TYPE_MAPPING = {
    "feat": ChangeType.ADDED,
    "feature": ChangeType.ADDED,
    "fix": ChangeType.FIXED,
    "bugfix": ChangeType.FIXED,
    "perf": ChangeType.PERFORMANCE,
    "performance": ChangeType.PERFORMANCE,
    "refactor": ChangeType.REFACTOR,
    "style": ChangeType.STYLE,
    "docs": ChangeType.DOCUMENTATION,
    "doc": ChangeType.DOCUMENTATION,
    "test": ChangeType.TESTING,
    "tests": ChangeType.TESTING,
    "chore": ChangeType.CHORE,
    "build": ChangeType.BUILD,
    "ci": ChangeType.CI,
    "security": ChangeType.SECURITY,
    "deprecate": ChangeType.DEPRECATED,
    "remove": ChangeType.REMOVED,
    "breaking": ChangeType.CHANGED,
}


@dataclass
class CommitInfo:
    """Parsed commit information."""
    hash: str
    short_hash: str
    message: str
    type: str
    scope: str = ""
    description: str = ""
    body: str = ""
    breaking: bool = False
    author: str = ""
    date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ChangelogEntry:
    """A changelog entry for a version."""
    version: str
    date: datetime
    changes: Dict[ChangeType, List[CommitInfo]] = field(default_factory=dict)


class ChangelogGenerator:
    """
    Generates CHANGELOG.md from git commit history.
    """

    def __init__(
        self,
        project_root: str = ".",
        changelog_file: str = "CHANGELOG.md",
        tag_prefix: str = "v",
    ):
        self.project_root = Path(project_root).resolve()
        self.changelog_file = self.project_root / changelog_file
        self.tag_prefix = tag_prefix

    def parse_commit(self, line: str) -> Optional[CommitInfo]:
        """Parse a git log line into CommitInfo."""
        # Format: hash|author|date|message
        parts = line.split("|", 3)
        if len(parts) < 4:
            return None

        hash_full, author, date_str, message = parts
        hash_short = hash_full[:12]

        # Parse date
        try:
            date = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except Exception:
            date = datetime.now(timezone.utc)

        # Parse conventional commit message
        # Format: type(scope): description
        # Or: type: description
        commit_type = ""
        scope = ""
        description = message
        breaking = False
        body = ""

        # Check for breaking change indicator
        if message.startswith("BREAKING CHANGE:") or "!" in message.split(":")[0]:
            breaking = True

        # Parse type and scope
        match = re.match(r"^(\w+)(?:\(([^)]+)\))?(!)?: (.+)$", message)
        if match:
            commit_type, scope, breaking_marker, description = match.groups()
            breaking = breaking or bool(breaking_marker)

        # Split description and body
        if "\n\n" in description:
            description, body = description.split("\n\n", 1)

        return CommitInfo(
            hash=hash_full,
            short_hash=hash_short,
            message=message,
            type=commit_type.lower() if commit_type else "",
            scope=scope or "",
            description=description,
            body=body,
            breaking=breaking,
            author=author,
            date=date,
        )

    def get_commits_since_tag(self, tag: str = None, limit: int = 100) -> List[CommitInfo]:
        """Get commits since a tag (or all commits if no tag)."""
        if tag:
            cmd = ["git", "log", f"{tag}..HEAD", "--pretty=format:%H|%an|%ad|%s", "--date=iso"]
        else:
            cmd = ["git", "log", "-n", str(limit), "--pretty=format:%H|%an|%ad|%s", "--date=iso"]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.project_root)
            if result.returncode != 0:
                logger.error(f"Git log failed: {result.stderr}")
                return []

            commits = []
            for line in result.stdout.strip().split("\n"):
                if line:
                    commit = self.parse_commit(line)
                    if commit:
                        commits.append(commit)

            return commits

        except Exception as e:
            logger.error(f"Error getting commits: {e}")
            return []

    def get_tags(self) -> List[str]:
        """Get all version tags."""
        try:
            result = subprocess.run(
                ["git", "tag", "-l", f"{self.tag_prefix}*", "--sort=-v:refname"],
                capture_output=True,
                text=True,
                cwd=self.project_root,
            )

            if result.returncode == 0:
                return [t.strip() for t in result.stdout.strip().split("\n") if t.strip()]

        except Exception:
            pass

        return []

    def categorize_commits(self, commits: List[CommitInfo]) -> Dict[ChangeType, List[CommitInfo]]:
        """Categorize commits by type."""
        categorized: Dict[ChangeType, List[CommitInfo]] = {}

        for commit in commits:
            # Determine change type
            change_type = COMMIT_TYPE_MAPPING.get(commit.type, ChangeType.CHORE)

            # Breaking changes go to CHANGED
            if commit.breaking:
                change_type = ChangeType.CHANGED

            if change_type not in categorized:
                categorized[change_type] = []
            categorized[change_type].append(commit)

        return categorized

    def format_commit(self, commit: CommitInfo, include_hash: bool = True) -> str:
        """Format a commit for changelog."""
        parts = []

        if commit.scope:
            parts.append(f"**{commit.scope}:**")

        parts.append(commit.description)

        if include_hash:
            parts.append(f"([{commit.short_hash}](https://github.com/commit/{commit.hash}))")

        return " ".join(parts)

    def generate_changelog_entry(self, version: str, commits: List[CommitInfo], date: datetime = None) -> str:
        """Generate changelog entry for a version."""
        date = date or datetime.now(timezone.utc)
        categorized = self.categorize_commits(commits)

        lines = [f"## [{version}] - {date.strftime('%Y-%m-%d')}", ""]

        # Order of categories in changelog
        category_order = [
            ChangeType.SECURITY,
            ChangeType.ADDED,
            ChangeType.CHANGED,
            ChangeType.DEPRECATED,
            ChangeType.REMOVED,
            ChangeType.FIXED,
            ChangeType.PERFORMANCE,
            ChangeType.TESTING,
            ChangeType.DOCUMENTATION,
            ChangeType.BUILD,
            ChangeType.CI,
            ChangeType.REFACTOR,
            ChangeType.STYLE,
            ChangeType.CHORE,
        ]

        for category in category_order:
            if category in categorized and categorized[category]:
                lines.append(f"### {category.value}")
                lines.append("")

                for commit in categorized[category]:
                    lines.append(f"- {self.format_commit(commit)}")

                lines.append("")

        return "\n".join(lines)

    def generate_full_changelog(
        self,
        unreleased: bool = True,
        max_versions: int = 10,
    ) -> str:
        """Generate complete changelog."""
        tags = self.get_tags()

        lines = [
            "# Changelog",
            "",
            "All notable changes to this project will be documented in this file.",
            "",
            "The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),",
            "and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).",
            "",
        ]

        # Unreleased section
        if unreleased:
            commits = self.get_commits_since_tag(tags[0] if tags else None)
            if commits:
                lines.append("## [Unreleased]")
                lines.append("")
                categorized = self.categorize_commits(commits)

                category_order = [
                    ChangeType.SECURITY,
                    ChangeType.ADDED,
                    ChangeType.CHANGED,
                    ChangeType.DEPRECATED,
                    ChangeType.REMOVED,
                    ChangeType.FIXED,
                    ChangeType.PERFORMANCE,
                    ChangeType.TESTING,
                    ChangeType.DOCUMENTATION,
                    ChangeType.BUILD,
                    ChangeType.CI,
                    ChangeType.REFACTOR,
                    ChangeType.STYLE,
                    ChangeType.CHORE,
                ]

                for category in category_order:
                    if category in categorized and categorized[category]:
                        lines.append(f"### {category.value}")
                        lines.append("")
                        for commit in categorized[category]:
                            lines.append(f"- {self.format_commit(commit)}")
                        lines.append("")

        # Version sections
        for i, tag in enumerate(tags[:max_versions]):
            version = tag[len(self.tag_prefix):] if tag.startswith(self.tag_prefix) else tag

            # Get commits for this version
            if i + 1 < len(tags):
                prev_tag = tags[i + 1]
                commits = self.get_commits_since_tag(prev_tag)
                # Filter to only commits after prev_tag and before current tag
                cmd = ["git", "log", f"{prev_tag}..{tag}", "--pretty=format:%H|%an|%ad|%s", "--date=iso"]
            else:
                commits = self.get_commits_since_tag(tag)
                cmd = ["git", "log", f"{tag}", "--pretty=format:%H|%an|%ad|%s", "--date=iso"]

            try:
                result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.project_root)
                if result.returncode == 0:
                    commits = []
                    for line in result.stdout.strip().split("\n"):
                        if line:
                            commit = self.parse_commit(line)
                            if commit:
                                commits.append(commit)
            except Exception:
                commits = []

            if commits:
                # Get tag date
                tag_date = datetime.now(timezone.utc)
                try:
                    result = subprocess.run(
                        ["git", "log", "-1", "--format=%ai", tag],
                        capture_output=True,
                        text=True,
                        cwd=self.project_root,
                    )
                    if result.returncode == 0:
                        tag_date = datetime.fromisoformat(result.stdout.strip().replace(" ", "T"))
                except Exception:
                    pass

                entry = self.generate_changelog_entry(version, commits, tag_date)
                lines.append(entry)

        return "\n".join(lines)

    def update_changelog(
        self,
        version: str,
        commits: List[CommitInfo] = None,
        date: datetime = None,
        prepend: bool = True,
    ) -> None:
        """Update changelog file with new version entry."""
        if commits is None:
            # Get commits since last tag
            tags = self.get_tags()
            commits = self.get_commits_since_tag(tags[0] if tags else None)

        new_entry = self.generate_changelog_entry(version, commits, date)

        if self.changelog_file.exists():
            content = self.changelog_file.read_text()

            if prepend:
                # Insert after header (find first ## [version] or end of header)
                lines = content.split("\n")
                insert_idx = 0

                # Find end of header section
                for i, line in enumerate(lines):
                    if line.startswith("## [") and "Unreleased" not in line:
                        insert_idx = i
                        break
                    elif line.startswith("## [Unreleased]"):
                        # Find next version header
                        for j in range(i + 1, len(lines)):
                            if lines[j].startswith("## [") and "Unreleased" not in lines[j]:
                                insert_idx = j
                                break
                        else:
                            insert_idx = len(lines)
                        break

                lines.insert(insert_idx, new_entry)
                content = "\n".join(lines)
            else:
                content = content + "\n\n" + new_entry
        else:
            # Create new changelog with header
            header = """# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

"""
            content = header + new_entry

        self.changelog_file.write_text(content)
        logger.info(f"Updated changelog with version {version}")

    def get_unreleased_changes(self) -> Dict[ChangeType, List[CommitInfo]]:
        """Get categorized unreleased changes."""
        tags = self.get_tags()
        commits = self.get_commits_since_tag(tags[0] if tags else None)
        return self.categorize_commits(commits)

    def validate_changelog(self) -> List[str]:
        """Validate changelog format and return issues."""
        issues = []

        if not self.changelog_file.exists():
            issues.append("Changelog file does not exist")
            return issues

        content = self.changelog_file.read_text()
        lines = content.split("\n")

        # Check for required sections
        has_header = any("Keep a Changelog" in line for line in lines)
        if not has_header:
            issues.append("Missing Keep a Changelog reference in header")

        # Check version format
        version_pattern = re.compile(r"^## \[(\d+\.\d+\.\d+(?:-[\w.]+)?)\] - (\d{4}-\d{2}-\d{2})$")
        versions_found = []
        for line in lines:
            match = version_pattern.match(line)
            if match:
                versions_found.append(match.group(1))

        if not versions_found:
            issues.append("No valid version entries found")

        # Check for duplicate versions
        if len(versions_found) != len(set(versions_found)):
            issues.append("Duplicate version entries found")

        return issues


# Global changelog generator
_changelog_generator: Optional["ChangelogGenerator"] = None


def get_changelog_generator() -> ChangelogGenerator:
    """Get the global changelog generator."""
    global _changelog_generator
    if _changelog_generator is None:
        _changelog_generator = ChangelogGenerator()
    return _changelog_generator


def set_changelog_generator(generator: ChangelogGenerator) -> None:
    """Set the global changelog generator."""
    global _changelog_generator
    _changelog_generator = generator