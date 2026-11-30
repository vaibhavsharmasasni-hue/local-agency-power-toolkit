"""
Release Manager - Kilo Area 7
Orchestrates the complete release process: versioning, changelog, tagging, building, deploying.
"""

import asyncio
import logging
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


class ReleaseStage(str, Enum):
    """Release pipeline stages."""
    PREPARE = "prepare"
    VERSION_BUMP = "version_bump"
    CHANGELOG = "changelog"
    TEST = "test"
    BUILD = "build"
    TAG = "tag"
    PUSH = "push"
    DEPLOY = "deploy"
    NOTIFY = "notify"
    COMPLETE = "complete"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class ReleaseStatus(str, Enum):
    """Release status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


@dataclass
class ReleaseConfig:
    """Release configuration."""
    version_strategy: str = "auto"  # auto, patch, minor, major, pre_release
    pre_release_id: str = "alpha"
    run_tests: bool = True
    test_command: str = "pytest"
    build_command: str = ""
    docker_build: bool = False
    docker_image: str = ""
    docker_registry: str = ""
    push_tags: bool = True
    push_branch: bool = True
    deploy: bool = False
    deploy_command: str = ""
    notify_webhooks: list[str] = field(default_factory=list)
    sign_commits: bool = False
    sign_tags: bool = False
    dry_run: bool = False


@dataclass
class ReleaseResult:
    """Result of a release operation."""
    success: bool
    version: str = ""
    tag: str = ""
    stages_completed: list[str] = field(default_factory=list)
    stages_failed: list[str] = field(default_factory=list)
    error: str = ""
    duration_seconds: float = 0.0
    artifacts: list[str] = field(default_factory=list)


@dataclass
class ReleaseContext:
    """Context for a release run."""
    config: ReleaseConfig
    version: str = ""
    previous_version: str = ""
    tag: str = ""
    commit_hash: str = ""
    start_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    current_stage: ReleaseStage = ReleaseStage.PREPARE
    status: ReleaseStatus = ReleaseStatus.PENDING
    metadata: dict[str, Any] = field(default_factory=dict)


class ReleaseManager:
    """
    Orchestrates the complete release process.
    """

    def __init__(
        self,
        project_root: str = ".",
        config: ReleaseConfig = None,
        version_manager=None,
        changelog_generator=None,
    ):
        self.project_root = Path(project_root).resolve()
        self.config = config or ReleaseConfig()
        self.version_manager = version_manager
        self.changelog_generator = changelog_generator

        # Stage handlers
        self._stage_handlers: dict[ReleaseStage, Callable] = {
            ReleaseStage.PREPARE: self._stage_prepare,
            ReleaseStage.VERSION_BUMP: self._stage_version_bump,
            ReleaseStage.CHANGELOG: self._stage_changelog,
            ReleaseStage.TEST: self._stage_test,
            ReleaseStage.BUILD: self._stage_build,
            ReleaseStage.TAG: self._stage_tag,
            ReleaseStage.PUSH: self._stage_push,
            ReleaseStage.DEPLOY: self._stage_deploy,
            ReleaseStage.NOTIFY: self._stage_notify,
        }

        # Callbacks
        self._stage_callbacks: list[Callable] = []

    def add_stage_callback(self, callback: Callable[[ReleaseStage, ReleaseContext], None]) -> None:
        """Add callback for stage transitions."""
        self._stage_callbacks.append(callback)

    async def run_release(self, version_strategy: str = None) -> ReleaseResult:
        """Run the complete release process."""
        start_time = datetime.now(timezone.utc)
        context = ReleaseContext(config=self.config)

        if version_strategy:
            context.config.version_strategy = version_strategy

        result = ReleaseResult(success=False)

        try:
            context.status = ReleaseStatus.IN_PROGRESS

            # Determine stage sequence
            stages = self._get_stage_sequence()

            for stage in stages:
                context.current_stage = stage
                logger.info(f"Starting stage: {stage.value}")

                # Run stage callbacks
                for callback in self._stage_callbacks:
                    try:
                        callback(stage, context)
                    except Exception as e:
                        logger.warning(f"Stage callback failed: {e}")

                # Execute stage
                handler = self._stage_handlers.get(stage)
                if handler:
                    await handler(context)
                    result.stages_completed.append(stage.value)
                else:
                    logger.warning(f"No handler for stage: {stage.value}")

            # Finalize
            context.status = ReleaseStatus.SUCCESS
            result.success = True
            result.version = context.version
            result.tag = context.tag

        except Exception as e:
            context.status = ReleaseStatus.FAILED
            result.success = False
            result.error = str(e)
            result.stages_failed.append(context.current_stage.value)
            logger.error(f"Release failed: {e}")

            # Attempt rollback if needed
            if context.config.dry_run:
                logger.info("Dry run - no rollback needed")
            else:
                await self._rollback(context)

        finally:
            result.duration_seconds = (datetime.now(timezone.utc) - start_time).total_seconds()
            result.stages_completed = list(set(result.stages_completed))

        return result

    def _get_stage_sequence(self) -> list[ReleaseStage]:
        """Get the sequence of stages to execute."""
        stages = [
            ReleaseStage.PREPARE,
            ReleaseStage.VERSION_BUMP,
            ReleaseStage.CHANGELOG,
        ]

        if self.config.run_tests:
            stages.append(ReleaseStage.TEST)

        if self.config.build_command or self.config.docker_build:
            stages.append(ReleaseStage.BUILD)

        stages.extend([
            ReleaseStage.TAG,
            ReleaseStage.PUSH,
        ])

        if self.config.deploy:
            stages.append(ReleaseStage.DEPLOY)

        if self.config.notify_webhooks:
            stages.append(ReleaseStage.NOTIFY)

        return stages

    async def _stage_prepare(self, context: ReleaseContext) -> None:
        """Prepare for release: check git status, get current version."""
        # Check git status
        result = await self._run_command(["git", "status", "--porcelain"])
        if result.returncode == 0 and result.stdout.strip():
            if not context.config.dry_run:
                raise RuntimeError("Working directory has uncommitted changes. Commit or stash them first.")

        # Get current version
        if self.version_manager:
            current_version = self.version_manager.get_current_version()
            context.previous_version = str(current_version)
            logger.info(f"Current version: {context.previous_version}")

        # Get current commit
        result = await self._run_command(["git", "rev-parse", "HEAD"])
        if result.returncode == 0:
            context.commit_hash = result.stdout.strip()[:12]

        # Ensure we're on a valid branch
        result = await self._run_command(["git", "rev-parse", "--abbrev-ref", "HEAD"])
        if result.returncode == 0:
            branch = result.stdout.strip()
            context.metadata["branch"] = branch
            logger.info(f"Releasing from branch: {branch}")

    async def _stage_version_bump(self, context: ReleaseContext) -> None:
        """Bump version according to strategy."""
        if not self.version_manager:
            raise RuntimeError("Version manager not configured")

        strategy_map = {
            "patch": "patch",
            "minor": "minor",
            "major": "major",
            "pre_release": "pre_release",
        }

        strategy = strategy_map.get(context.config.version_strategy, "patch")

        # Auto-detect from commits if "auto"
        if context.config.version_strategy == "auto":
            commits = await self._get_recent_commits(20)
            strategy = self.version_manager.determine_bump_strategy(commits)
            logger.info(f"Auto-detected strategy: {strategy}")

        # Bump version
        from .versioning import VersionStrategy
        new_version = self.version_manager.bump_version(
            VersionStrategy(strategy),
            context.config.pre_release_id,
        )
        context.version = str(new_version)
        context.tag = f"v{context.version}"
        logger.info(f"New version: {context.version}")

    async def _stage_changelog(self, context: ReleaseContext) -> None:
        """Update changelog."""
        if not self.changelog_generator:
            logger.warning("Changelog generator not configured, skipping")
            return

        # Get commits since last tag
        commits = await self._get_commits_since_last_tag()

        # Update changelog
        self.changelog_generator.update_changelog(
            version=context.version,
            commits=commits,
        )

        # Commit changelog
        if not context.config.dry_run:
            await self._run_command(["git", "add", "CHANGELOG.md"])
            await self._run_command([
                "git", "commit", "-m", f"chore: update changelog for {context.version}"
            ])

        logger.info("Changelog updated")

    async def _stage_test(self, context: ReleaseContext) -> None:
        """Run test suite."""
        if not context.config.test_command:
            logger.warning("No test command configured, skipping tests")
            return

        logger.info(f"Running tests: {context.config.test_command}")
        result = await self._run_command(context.config.test_command.split(), timeout=300)

        if result.returncode != 0:
            raise RuntimeError(f"Tests failed:\n{result.stdout}\n{result.stderr}")

        logger.info("Tests passed")

    async def _stage_build(self, context: ReleaseContext) -> None:
        """Build artifacts."""
        artifacts = []

        # Run custom build command
        if context.config.build_command:
            logger.info(f"Running build: {context.config.build_command}")
            result = await self._run_command(context.config.build_command.split(), timeout=300)

            if result.returncode != 0:
                raise RuntimeError(f"Build failed:\n{result.stdout}\n{result.stderr}")

            # Collect artifacts (would need configuration)
            artifacts.append("build/")

        # Docker build
        if context.config.docker_build and context.config.docker_image:
            image_tag = f"{context.config.docker_image}:{context.version}"
            latest_tag = f"{context.config.docker_image}:latest"

            logger.info(f"Building Docker image: {image_tag}")
            result = await self._run_command([
                "docker", "build", "-t", image_tag, "-t", latest_tag, "."
            ], timeout=600)

            if result.returncode != 0:
                raise RuntimeError(f"Docker build failed:\n{result.stderr}")

            artifacts.append(f"docker:{image_tag}")

            # Push to registry if configured
            if context.config.docker_registry and not context.config.dry_run:
                registry_tag = f"{context.config.docker_registry}/{image_tag}"
                await self._run_command(["docker", "tag", image_tag, registry_tag])
                await self._run_command(["docker", "push", registry_tag])
                artifacts.append(f"docker:{registry_tag}")

        context.metadata["artifacts"] = artifacts
        logger.info(f"Build complete. Artifacts: {artifacts}")

    async def _stage_tag(self, context: ReleaseContext) -> None:
        """Create git tag."""
        if not self.version_manager:
            raise RuntimeError("Version manager not configured")

        message = f"Release {context.version}"
        success = self.version_manager.create_git_tag(
            version=self.version_manager.get_current_version(),
            message=message,
        )

        if not success:
            raise RuntimeError("Failed to create git tag")

        logger.info(f"Created tag: {context.tag}")

    async def _stage_push(self, context: ReleaseContext) -> None:
        """Push commits and tags to remote."""
        if context.config.dry_run:
            logger.info("Dry run - skipping push")
            return

        # Push commits
        if context.config.push_branch:
            result = await self._run_command(["git", "push"])
            if result.returncode != 0:
                raise RuntimeError(f"Failed to push commits: {result.stderr}")

        # Push tags
        if context.config.push_tags:
            result = await self._run_command(["git", "push", "--tags"])
            if result.returncode != 0:
                raise RuntimeError(f"Failed to push tags: {result.stderr}")

        logger.info("Pushed commits and tags")

    async def _stage_deploy(self, context: ReleaseContext) -> None:
        """Deploy to target environment."""
        if not context.config.deploy_command:
            logger.warning("No deploy command configured, skipping deploy")
            return

        if context.config.dry_run:
            logger.info("Dry run - skipping deploy")
            return

        logger.info(f"Deploying: {context.config.deploy_command}")
        result = await self._run_command(context.config.deploy_command.split(), timeout=600)

        if result.returncode != 0:
            raise RuntimeError(f"Deploy failed:\n{result.stdout}\n{result.stderr}")

        logger.info("Deploy complete")

    async def _stage_notify(self, context: ReleaseContext) -> None:
        """Send notifications."""
        import aiohttp

        payload = {
            "version": context.version,
            "tag": context.tag,
            "commit": context.commit_hash,
            "branch": context.metadata.get("branch", ""),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "released",
        }

        for webhook in context.config.notify_webhooks:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(webhook, json=payload, timeout=10) as resp:
                        if resp.status >= 400:
                            logger.warning(f"Webhook notification failed: {resp.status}")
            except Exception as e:
                logger.warning(f"Failed to send webhook to {webhook}: {e}")

        logger.info(f"Sent notifications to {len(context.config.notify_webhooks)} webhooks")

    async def _rollback(self, context: ReleaseContext) -> None:
        """Rollback release changes."""
        logger.info("Starting rollback...")

        try:
            # Reset version file
            if self.version_manager and context.previous_version:
                from .versioning import VersionInfo
                self.version_manager.set_version(VersionInfo.parse(context.previous_version))

            # Delete local tag if created
            if context.tag:
                await self._run_command(["git", "tag", "-d", context.tag])

            # Reset changelog if modified
            await self._run_command(["git", "checkout", "--", "CHANGELOG.md"])

            # Reset any commits made during release
            if context.commit_hash:
                await self._run_command(["git", "reset", "--hard", context.commit_hash])

            context.status = ReleaseStatus.ROLLED_BACK
            logger.info("Rollback complete")

        except Exception as e:
            logger.error(f"Rollback failed: {e}")

    async def _run_command(
        self,
        cmd: list[str],
        timeout: int = 60,
    ) -> subprocess.CompletedProcess:
        """Run a command asynchronously."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=self.project_root,
                timeout=timeout,
            ),
        )

    async def _get_recent_commits(self, limit: int = 20) -> list[str]:
        """Get recent commit messages."""
        result = await self._run_command([
            "git", "log", f"-{limit}", "--pretty=format:%s"
        ])
        if result.returncode == 0:
            return result.stdout.strip().split("\n")
        return []

    async def _get_commits_since_last_tag(self) -> list:
        """Get commits since last tag for changelog."""
        if not self.changelog_generator:
            return []

        tags = self.changelog_generator.get_tags()
        if tags:
            return self.changelog_generator.get_commits_since_tag(tags[0])
        return self.changelog_generator.get_commits_since_tag(None)

    def create_release_plan(self, version_strategy: str = None) -> dict[str, Any]:
        """Create a release plan without executing."""
        config = self.config
        if version_strategy:
            config = ReleaseConfig(**{**config.__dict__, "version_strategy": version_strategy})

        stages = self._get_stage_sequence()

        return {
            "version_strategy": config.version_strategy,
            "stages": [s.value for s in stages],
            "dry_run": config.dry_run,
            "will_run_tests": config.run_tests,
            "will_build": bool(config.build_command or config.docker_build),
            "will_deploy": config.deploy,
            "will_notify": bool(config.notify_webhooks),
            "estimated_duration_minutes": len(stages) * 2,  # Rough estimate
        }


# Global release manager
_release_manager: Optional["ReleaseManager"] = None


def get_release_manager() -> ReleaseManager:
    """Get the global release manager."""
    global _release_manager
    if _release_manager is None:
        _release_manager = ReleaseManager()
    return _release_manager


def set_release_manager(manager: ReleaseManager) -> None:
    """Set the global release manager."""
    global _release_manager
    _release_manager = manager


# CLI entry point
async def main():
    """CLI entry point for release automation."""
    import argparse

    parser = argparse.ArgumentParser(description="Release Automation")
    parser.add_argument("command", choices=["release", "plan", "version", "changelog"])
    parser.add_argument("--strategy", choices=["auto", "patch", "minor", "major", "pre_release"], default="auto")
    parser.add_argument("--pre-release-id", default="alpha")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--deploy", action="store_true")
    parser.add_argument("--config", help="Config file path")

    args = parser.parse_args()

    config = ReleaseConfig(
        version_strategy=args.strategy,
        pre_release_id=args.pre_release_id,
        dry_run=args.dry_run,
        run_tests=not args.skip_tests,
        deploy=args.deploy,
    )

    manager = ReleaseManager(config=config)

    if args.command == "plan":
        plan = manager.create_release_plan(args.strategy)
        print(json.dumps(plan, indent=2))
    elif args.command == "release":
        result = await manager.run_release(args.strategy)
        print(json.dumps({
            "success": result.success,
            "version": result.version,
            "tag": result.tag,
            "stages_completed": result.stages_completed,
            "stages_failed": result.stages_failed,
            "error": result.error,
            "duration_seconds": result.duration_seconds,
        }, indent=2))
        if not result.success:
            exit(1)
    elif args.command == "version":
        if manager.version_manager:
            version = manager.version_manager.get_current_version()
            print(version)
    elif args.command == "changelog":
        if manager.changelog_generator:
            changelog = manager.changelog_generator.generate_full_changelog()
            print(changelog)


if __name__ == "__main__":
    import json
    asyncio.run(main())