"""
Dependency Updater - Kilo Area 5
Provides automated dependency updates with safety checks.
"""

import asyncio
import json
import subprocess
import tempfile
import os
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


@dataclass
class UpdatePlan:
    """Plan for updating dependencies."""
    package: str
    current_version: str
    target_version: str
    update_type: str  # patch, minor, major
    breaking_changes: bool = False
    requires_migration: bool = False
    test_command: str = ""
    rollback_command: str = ""


@dataclass
class UpdateResult:
    """Result of a dependency update."""
    package: str
    success: bool
    old_version: str
    new_version: str
    error: str = ""
    test_passed: bool = False
    duration_seconds: float = 0.0


class DependencyUpdater:
    """
    Safely updates dependencies with testing and rollback.
    """

    def __init__(
        self,
        project_root: str = ".",
        test_command: str = "pytest",
        backup_dir: str = ".dependency_backups",
    ):
        self.project_root = Path(project_root).resolve()
        self.test_command = test_command
        self.backup_dir = self.project_root / backup_dir
        self.backup_dir.mkdir(exist_ok=True)

    async def create_update_plan(
        self,
        packages: List[str] = None,
        strategy: str = "patch",  # patch, minor, major, latest
        dry_run: bool = True,
    ) -> List[UpdatePlan]:
        """Create a plan for updating dependencies."""
        # Get current versions
        current = await self._get_current_versions()

        # Filter packages if specified
        if packages:
            current = {k: v for k, v in current.items() if k in packages}

        plans = []
        for package, version in current.items():
            latest = await self._get_latest_version(package, strategy)
            if latest and latest != version:
                update_type = self._determine_update_type(version, latest)
                plans.append(UpdatePlan(
                    package=package,
                    current_version=version,
                    target_version=latest,
                    update_type=update_type,
                    breaking_changes=update_type == "major",
                ))

        return plans

    async def execute_update_plan(
        self,
        plans: List[UpdatePlan],
        run_tests: bool = True,
        auto_rollback: bool = True,
    ) -> List[UpdateResult]:
        """Execute an update plan."""
        results = []

        # Backup current state
        backup_path = await self._backup_environment()

        for plan in plans:
            start = datetime.now(timezone.utc)
            result = await self._update_package(plan, run_tests)
            result.duration_seconds = (datetime.now(timezone.utc) - start).total_seconds()
            results.append(result)

            # Rollback on failure
            if not result.success and auto_rollback:
                logger.warning(f"Update failed for {plan.package}, rolling back")
                await self._rollback(backup_path)
                break

        return results

    async def _get_current_versions(self) -> Dict[str, str]:
        """Get currently installed package versions."""
        result = subprocess.run(
            ["pip", "list", "--format=json"],
            capture_output=True,
            text=True,
            cwd=self.project_root,
        )

        versions = {}
        if result.returncode == 0:
            try:
                packages = json.loads(result.stdout)
                for pkg in packages:
                    versions[pkg["name"].lower()] = pkg["version"]
            except json.JSONDecodeError:
                pass

        return versions

    async def _get_latest_version(self, package: str, strategy: str) -> Optional[str]:
        """Get latest version based on strategy."""
        try:
            result = await asyncio.create_subprocess_exec(
                "pip", "index", "versions", package, "--format=json",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.project_root,
            )
            stdout, _ = await result.communicate()

            if result.returncode == 0 and stdout:
                data = json.loads(stdout.decode())
                info = data.get(package, {})

                if strategy == "latest":
                    return info.get("latest_version")
                elif strategy == "patch":
                    return info.get("latest_patch_version") or info.get("latest_version")
                elif strategy == "minor":
                    return info.get("latest_minor_version") or info.get("latest_version")
                elif strategy == "major":
                    return info.get("latest_version")
        except Exception:
            pass

        return None

    def _determine_update_type(self, current: str, target: str) -> str:
        """Determine if update is patch, minor, or major."""
        try:
            curr_parts = [int(x) for x in current.split(".")]
            targ_parts = [int(x) for x in target.split(".")]

            # Pad to same length
            while len(curr_parts) < 3:
                curr_parts.append(0)
            while len(targ_parts) < 3:
                targ_parts.append(0)

            if targ_parts[0] > curr_parts[0]:
                return "major"
            elif targ_parts[1] > curr_parts[1]:
                return "minor"
            else:
                return "patch"
        except Exception:
            return "unknown"

    async def _update_package(self, plan: UpdatePlan, run_tests: bool) -> UpdateResult:
        """Update a single package."""
        logger.info(f"Updating {plan.package} from {plan.current_version} to {plan.target_version}")

        # Install new version
        cmd = ["pip", "install", f"{plan.package}=={plan.target_version}"]
        result = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.project_root,
        )
        stdout, stderr = await result.communicate()

        if result.returncode != 0:
            return UpdateResult(
                package=plan.package,
                success=False,
                old_version=plan.current_version,
                new_version=plan.target_version,
                error=stderr.decode()[:500],
            )

        # Run tests if requested
        test_passed = True
        if run_tests:
            test_passed = await self._run_tests()

        return UpdateResult(
            package=plan.package,
            success=True,
            old_version=plan.current_version,
            new_version=plan.target_version,
            test_passed=test_passed,
        )

    async def _run_tests(self) -> bool:
        """Run test suite."""
        try:
            result = await asyncio.create_subprocess_shell(
                self.test_command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.project_root,
            )
            _, _ = await result.communicate()
            return result.returncode == 0
        except Exception:
            return False

    async def _backup_environment(self) -> Path:
        """Backup current environment."""
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_file = self.backup_dir / f"backup-{timestamp}.json"

        # Get current state
        result = subprocess.run(
            ["pip", "freeze"],
            capture_output=True,
            text=True,
            cwd=self.project_root,
        )

        if result.returncode == 0:
            with open(backup_file, "w") as f:
                f.write(result.stdout)

        return backup_file

    async def _rollback(self, backup_path: Path) -> bool:
        """Rollback to backup."""
        try:
            # Create temporary requirements file
            with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
                with open(backup_path, "r") as bf:
                    f.write(bf.read())
                temp_req = f.name

            # Install from backup
            result = await asyncio.create_subprocess_exec(
                "pip", "install", "-r", temp_req,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.project_root,
            )
            _, _ = await result.communicate()

            os.unlink(temp_req)
            return result.returncode == 0
        except Exception:
            return False

    async def check_compatibility(self, plans: List[UpdatePlan]) -> Dict[str, Any]:
        """Check compatibility of planned updates."""
        # This would check for known breaking changes, conflicts, etc.
        # For now, return basic info
        return {
            "plans": [
                {
                    "package": p.package,
                    "current": p.current_version,
                    "target": p.target_version,
                    "type": p.update_type,
                    "breaking": p.breaking_changes,
                }
                for p in plans
            ],
            "warnings": [
                f"{p.package}: Major version update may have breaking changes"
                for p in plans if p.breaking_changes
            ],
        }


# Global dependency updater
_dependency_updater: Optional["DependencyUpdater"] = None


def get_dependency_updater() -> DependencyUpdater:
    """Get the global dependency updater."""
    global _dependency_updater
    if _dependency_updater is None:
        _dependency_updater = DependencyUpdater()
    return _dependency_updater


def set_dependency_updater(updater: DependencyUpdater) -> None:
    """Set the global dependency updater."""
    global _dependency_updater
    _dependency_updater = updater