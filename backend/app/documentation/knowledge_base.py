"""
Knowledge Base - Kilo Area 6
Provides a searchable knowledge base for the telephony platform.
"""

import asyncio
import json
import hashlib
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ArticleStatus(str, Enum):
    """Article status."""
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class ArticleCategory(str, Enum):
    """Article categories."""
    GETTING_STARTED = "getting_started"
    CONFIGURATION = "configuration"
    API_REFERENCE = "api_reference"
    TROUBLESHOOTING = "troubleshooting"
    BEST_PRACTICES = "best_practices"
    SECURITY = "security"
    CHAOS_ENGINEERING = "chaos_engineering"
    OBSERVABILITY = "observability"
    PROFILING = "profiling"
    DEPENDENCY_MANAGEMENT = "dependency_management"


@dataclass
class KnowledgeArticle:
    """A knowledge base article."""
    id: str
    title: str
    content: str
    category: ArticleCategory
    status: ArticleStatus = ArticleStatus.DRAFT
    tags: List[str] = field(default_factory=list)
    author: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "category": self.category.value,
            "status": self.status.value,
            "tags": self.tags,
            "author": self.author,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "version": self.version,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KnowledgeArticle":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            title=data["title"],
            content=data["content"],
            category=ArticleCategory(data["category"]),
            status=ArticleStatus(data["status"]),
            tags=data.get("tags", []),
            author=data.get("author", ""),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            version=data.get("version", 1),
            metadata=data.get("metadata", {}),
        )


@dataclass
class SearchResult:
    """Search result."""
    article: KnowledgeArticle
    score: float
    matched_terms: List[str] = field(default_factory=list)


class KnowledgeBase:
    """
    Manages a knowledge base of articles with search capabilities.
    """

    def __init__(self, storage_path: str = ".knowledge_base"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(exist_ok=True)
        self._articles: Dict[str, KnowledgeArticle] = {}
        self._index: Dict[str, Set[str]] = {}  # term -> article_ids
        self._load()

    def _load(self) -> None:
        """Load articles from storage."""
        for file_path in self.storage_path.glob("*.json"):
            try:
                with open(file_path, "r") as f:
                    data = json.load(f)
                article = KnowledgeArticle.from_dict(data)
                self._articles[article.id] = article
                self._index_article(article)
            except Exception as e:
                logger.error(f"Failed to load article {file_path}: {e}")

    def _save_article(self, article: KnowledgeArticle) -> None:
        """Save article to storage."""
        file_path = self.storage_path / f"{article.id}.json"
        with open(file_path, "w") as f:
            json.dump(article.to_dict(), f, indent=2)

    def _index_article(self, article: KnowledgeArticle) -> None:
        """Add article to search index."""
        # Index title, content, tags
        text = f"{article.title} {article.content} {' '.join(article.tags)}".lower()
        # Simple tokenization
        terms = set(text.split())
        for term in terms:
            if len(term) > 2:  # Skip very short terms
                if term not in self._index:
                    self._index[term] = set()
                self._index[term].add(article.id)

    def _remove_from_index(self, article: KnowledgeArticle) -> None:
        """Remove article from search index."""
        text = f"{article.title} {article.content} {' '.join(article.tags)}".lower()
        terms = set(text.split())
        for term in terms:
            if term in self._index:
                self._index[term].discard(article.id)
                if not self._index[term]:
                    del self._index[term]

    def _generate_id(self, title: str) -> str:
        """Generate unique ID from title."""
        base = title.lower().replace(" ", "-")
        base = "".join(c for c in base if c.isalnum() or c == "-")
        hash_suffix = hashlib.md5(title.encode()).hexdigest()[:8]
        return f"{base}-{hash_suffix}"

    def create_article(
        self,
        title: str,
        content: str,
        category: ArticleCategory,
        tags: List[str] = None,
        author: str = "",
        status: ArticleStatus = ArticleStatus.DRAFT,
        metadata: Dict[str, Any] = None,
    ) -> KnowledgeArticle:
        """Create a new article."""
        article_id = self._generate_id(title)

        # Ensure unique ID
        counter = 1
        original_id = article_id
        while article_id in self._articles:
            article_id = f"{original_id}-{counter}"
            counter += 1

        article = KnowledgeArticle(
            id=article_id,
            title=title,
            content=content,
            category=category,
            status=status,
            tags=tags or [],
            author=author,
            metadata=metadata or {},
        )

        self._articles[article_id] = article
        self._index_article(article)
        self._save_article(article)

        logger.info(f"Created article: {article_id}")
        return article

    def get_article(self, article_id: str) -> Optional[KnowledgeArticle]:
        """Get article by ID."""
        return self._articles.get(article_id)

    def update_article(
        self,
        article_id: str,
        title: str = None,
        content: str = None,
        category: ArticleCategory = None,
        tags: List[str] = None,
        status: ArticleStatus = None,
        metadata: Dict[str, Any] = None,
    ) -> Optional[KnowledgeArticle]:
        """Update an existing article."""
        article = self._articles.get(article_id)
        if not article:
            return None

        # Remove from index
        self._remove_from_index(article)

        # Update fields
        if title is not None:
            article.title = title
        if content is not None:
            article.content = content
        if category is not None:
            article.category = category
        if tags is not None:
            article.tags = tags
        if status is not None:
            article.status = status
        if metadata is not None:
            article.metadata.update(metadata)

        article.updated_at = datetime.now(timezone.utc)
        article.version += 1

        # Re-index and save
        self._index_article(article)
        self._save_article(article)

        logger.info(f"Updated article: {article_id}")
        return article

    def delete_article(self, article_id: str) -> bool:
        """Delete an article."""
        article = self._articles.get(article_id)
        if not article:
            return False

        self._remove_from_index(article)
        del self._articles[article_id]

        # Delete file
        file_path = self.storage_path / f"{article_id}.json"
        if file_path.exists():
            file_path.unlink()

        logger.info(f"Deleted article: {article_id}")
        return True

    def list_articles(
        self,
        category: ArticleCategory = None,
        status: ArticleStatus = None,
        tags: List[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[KnowledgeArticle]:
        """List articles with filters."""
        articles = list(self._articles.values())

        # Apply filters
        if category:
            articles = [a for a in articles if a.category == category]
        if status:
            articles = [a for a in articles if a.status == status]
        if tags:
            articles = [a for a in articles if any(t in a.tags for t in tags)]

        # Sort by updated_at descending
        articles.sort(key=lambda a: a.updated_at, reverse=True)

        return articles[offset:offset + limit]

    def search(
        self,
        query: str,
        category: ArticleCategory = None,
        status: ArticleStatus = ArticleStatus.PUBLISHED,
        limit: int = 20,
    ) -> List[SearchResult]:
        """Search articles."""
        query_terms = query.lower().split()
        if not query_terms:
            return []

        # Find matching article IDs
        matching_ids: Dict[str, int] = {}  # article_id -> match count
        matched_terms_map: Dict[str, List[str]] = {}

        for term in query_terms:
            if term in self._index:
                for article_id in self._index[term]:
                    matching_ids[article_id] = matching_ids.get(article_id, 0) + 1
                    if article_id not in matched_terms_map:
                        matched_terms_map[article_id] = []
                    matched_terms_map[article_id].append(term)

        # Score and filter results
        results = []
        for article_id, score in matching_ids.items():
            article = self._articles.get(article_id)
            if not article:
                continue

            if status and article.status != status:
                continue
            if category and article.category != category:
                continue

            # Normalize score by query length
            normalized_score = score / len(query_terms)

            results.append(SearchResult(
                article=article,
                score=normalized_score,
                matched_terms=matched_terms_map.get(article_id, []),
            ))

        # Sort by score descending
        results.sort(key=lambda r: r.score, reverse=True)

        return results[:limit]

    def get_categories(self) -> Dict[ArticleCategory, int]:
        """Get count of articles per category."""
        counts = {}
        for article in self._articles.values():
            counts[article.category] = counts.get(article.category, 0) + 1
        return counts

    def get_tags(self) -> Dict[str, int]:
        """Get count of articles per tag."""
        counts = {}
        for article in self._articles.values():
            for tag in article.tags:
                counts[tag] = counts.get(tag, 0) + 1
        return counts

    def export_articles(self, file_path: str, format: str = "json") -> None:
        """Export all articles."""
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        articles_data = [a.to_dict() for a in self._articles.values()]

        if format.lower() == "json":
            with open(path, "w") as f:
                json.dump(articles_data, f, indent=2)
        elif format.lower() == "markdown":
            with open(path, "w") as f:
                for article in self._articles.values():
                    f.write(f"# {article.title}\n\n")
                    f.write(f"**Category:** {article.category.value}\n")
                    f.write(f"**Status:** {article.status.value}\n")
                    f.write(f"**Tags:** {', '.join(article.tags)}\n")
                    f.write(f"**Created:** {article.created_at.isoformat()}\n")
                    f.write(f"**Updated:** {article.updated_at.isoformat()}\n\n")
                    f.write(f"{article.content}\n\n")
                    f.write("---\n\n")

        logger.info(f"Exported {len(articles_data)} articles to {file_path}")

    def import_articles(self, file_path: str, format: str = "json") -> int:
        """Import articles from file."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        count = 0
        if format.lower() == "json":
            with open(path, "r") as f:
                articles_data = json.load(f)

            for data in articles_data:
                try:
                    article = KnowledgeArticle.from_dict(data)
                    # Check if exists
                    if article.id not in self._articles:
                        self._articles[article.id] = article
                        self._index_article(article)
                        self._save_article(article)
                        count += 1
                except Exception as e:
                    logger.error(f"Failed to import article: {e}")

        logger.info(f"Imported {count} articles from {file_path}")
        return count

    def get_stats(self) -> Dict[str, Any]:
        """Get knowledge base statistics."""
        status_counts = {}
        for article in self._articles.values():
            status_counts[article.status.value] = status_counts.get(article.status.value, 0) + 1

        return {
            "total_articles": len(self._articles),
            "by_status": status_counts,
            "by_category": {k.value: v for k, v in self.get_categories().items()},
            "unique_tags": len(self.get_tags()),
            "indexed_terms": len(self._index),
            "storage_path": str(self.storage_path),
        }


# Global knowledge base
_knowledge_base: Optional["KnowledgeBase"] = None


def get_knowledge_base() -> KnowledgeBase:
    """Get the global knowledge base."""
    global _knowledge_base
    if _knowledge_base is None:
        _knowledge_base = KnowledgeBase()
    return _knowledge_base


def set_knowledge_base(kb: KnowledgeBase) -> None:
    """Set the global knowledge base."""
    global _knowledge_base
    _knowledge_base = kb


# Pre-populate with common telephony platform articles
def initialize_default_articles(kb: KnowledgeBase = None) -> None:
    """Initialize knowledge base with default articles."""
    kb = kb or get_knowledge_base()

    defaults = [
        {
            "title": "Getting Started with Telephony Platform",
            "content": """# Getting Started with Telephony Platform

Welcome to the Telephony Platform! This guide will help you set up and run the platform.

## Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- Docker (optional, for containerized deployment)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd telephony-platform

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\\Scripts\\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your configuration

# Run database migrations
alembic upgrade head

# Start the application
uvicorn app.main:app --reload
```

## Configuration

Key environment variables:

- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string
- `SECRET_KEY` - Application secret key
- `SIMULATION_MODE` - Set to "true" for simulation-only mode

## Running Tests

```bash
# Run all tests
pytest

# Run specific test suites
pytest tests/test_security_acceptance.py -v
pytest tests/test_chaos_engineering.py -v
```

## Next Steps

- Review the [API Reference](api-reference)
- Configure [Webhooks](webhook-configuration)
- Set up [Monitoring](observability-setup)
""",
            "category": ArticleCategory.GETTING_STARTED,
            "tags": ["getting-started", "installation", "setup"],
            "status": ArticleStatus.PUBLISHED,
        },
        {
            "title": "Simulation-Only Mode Configuration",
            "content": """# Simulation-Only Mode Configuration

The Telephony Platform runs in simulation-only mode by default. This ensures no live calls, SMS, or external communications are made during development and testing.

## Enabling Simulation Mode

Set the environment variable:

```bash
SIMULATION_MODE=true
```

Or in your `.env` file:

```
SIMULATION_MODE=true
```

## What Simulation Mode Disables

- Live Twilio/Vonage/Telnyx API calls
- Real SMS delivery
- Actual phone call placement
- External webhook delivery to production URLs
- Real customer data access

## What Simulation Mode Enables

- Mock provider responses
- In-memory call simulation
- Simulated webhook delivery to test endpoints
- Test data generation
- Chaos engineering injection points

## Testing with Simulation Mode

```python
# All telephony operations return simulated results
from app.simulation import simulate_call

result = await simulate_call(
    to="+15551234567",
    from_="+15559876543",
    script="Hello, this is a test call."
)

# Result contains simulated call data
print(result.call_sid)  # Simulated Call SID
print(result.duration)  # Simulated duration
print(result.status)    # "completed" or "failed"
```

## Overriding for Specific Tests

Individual tests can override simulation mode:

```python
@pytest.fixture
def live_mode(monkeypatch):
    monkeypatch.setenv("SIMULATION_MODE", "false")
    # Note: Requires valid credentials
```
""",
            "category": ArticleCategory.CONFIGURATION,
            "tags": ["simulation", "configuration", "testing"],
            "status": ArticleStatus.PUBLISHED,
        },
        {
            "title": "Security Best Practices",
            "content": """# Security Best Practices

This document outlines security best practices for the Telephony Platform.

## Authentication & Authorization

### JWT Tokens
- Use RS256 algorithm for token signing
- Set appropriate expiration times (15min access, 7d refresh)
- Store refresh tokens securely (httpOnly cookies or secure storage)
- Implement token rotation

### API Keys
- Generate cryptographically secure keys (32+ bytes)
- Hash keys before storage (bcrypt or argon2)
- Implement key scoping (read-only, admin, etc.)
- Rotate keys periodically

### Consent Management
- Default-deny for all consent states except EXPLICIT_GRANTED
- Log all consent changes with audit trail
- Implement consent expiration and renewal workflows
- Respect DNC (Do Not Call) lists

## Input Validation

### All User Inputs
- Validate on both client and server side
- Use allow-lists for enums and known values
- Sanitize HTML/script content
- Implement rate limiting per endpoint

### SQL Injection Prevention
- Use parameterized queries (SQLAlchemy ORM)
- Never concatenate user input into SQL
- Validate and sanitize all query parameters

### XSS Prevention
- Set Content-Security-Policy headers
- Escape all dynamic content in templates
- Use HttpOnly and Secure cookie flags

## Data Protection

### Encryption
- TLS 1.3 for all communications
- AES-256-GCM for data at rest
- Encrypt PII (phone numbers, recordings, transcripts)
- Use hardware security modules (HSM) for key management

### Data Retention
- Define retention policies per data type
- Automated deletion of expired data
- Secure deletion (cryptographic erasure)
- Audit logs retained for compliance period

## Infrastructure Security

### Network
- Private networks for internal services
- WAF for public endpoints
- DDoS protection
- Regular penetration testing

### Secrets Management
- Never commit secrets to version control
- Use vault/secrets manager
- Rotate secrets automatically
- Audit secret access

## Monitoring & Incident Response

### Security Monitoring
- Log all authentication attempts
- Alert on anomalous patterns
- Monitor for credential stuffing
- Track consent violations

### Incident Response
- Defined escalation procedures
- Automated containment for known threats
- Post-incident review process
- Regular tabletop exercises
""",
            "category": ArticleCategory.SECURITY,
            "tags": ["security", "best-practices", "authentication", "encryption"],
            "status": ArticleStatus.PUBLISHED,
        },
        {
            "title": "Chaos Engineering Guide",
            "content": """# Chaos Engineering Guide

This guide covers running chaos experiments on the Telephony Platform.

## Overview

Chaos engineering helps validate system resilience by injecting controlled failures. The platform includes a built-in chaos engine with five injection types:

1. **Latency Injection** - Add delays to operations
2. **Error Injection** - Return errors for specific operations
3. **Network Partition** - Simulate network failures
4. **Resource Exhaustion** - Simulate CPU/memory/disk pressure
5. **Dependency Failure** - Simulate downstream service failures

## Running Experiments

### Using the CLI

```bash
# List available experiments
python -m app.chaos.experiments list

# Run a specific experiment
python -m app.chaos.experiments run latency_injection --duration 60 --intensity 0.3

# Run telephony-specific suite
python -m app.chaos.experiments run-suite telephony_resilience
```

### Using the API

```python
from app.chaos.engine import ChaosEngine, InjectionConfig, InjectionType

engine = ChaosEngine()

# Configure latency injection
config = InjectionConfig(
    injection_type=InjectionType.LATENCY,
    target="database",
    intensity=0.3,  # 30% of requests
    parameters={"min_ms": 100, "max_ms": 5000},
    duration_seconds=60,
)

experiment_id = await engine.start_experiment(config)
# ... run your tests ...
await engine.stop_experiment(experiment_id)
```

## Pre-built Experiments

### Telephony Resilience Suite

Tests the platform's ability to handle:
- Provider API failures
- Webhook delivery failures
- Database contention during high call volume
- Redis cache failures during scheduling
- Consent service unavailability

```python
from app.chaos.experiments import TelephonyChaosSuite

suite = TelephonyChaosSuite()
results = await suite.run_all()
```

## Safety Guidelines

1. **Always run in simulation mode** - Never run chaos experiments against production
2. **Start small** - Low intensity, short duration
3. **Monitor closely** - Watch metrics and logs during experiments
4. **Have rollback ready** - Know how to stop experiments quickly
5. **Document findings** - Record what broke and why

## Integration with CI/CD

```yaml
# .github/workflows/chaos.yml
name: Chaos Engineering
on:
  schedule:
    - cron: '0 2 * * 1'  # Weekly on Monday 2AM
jobs:
  chaos:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run chaos experiments
        run: |
          python -m app.chaos.experiments run-suite ci_smoke_test
```
""",
            "category": ArticleCategory.CHAOS_ENGINEERING,
            "tags": ["chaos-engineering", "resilience", "testing", "reliability"],
            "status": ArticleStatus.PUBLISHED,
        },
        {
            "title": "Observability Setup Guide",
            "content": """# Observability Setup Guide

This guide covers setting up logging, metrics, tracing, and health checks.

## Structured Logging

The platform uses JSON-structured logging with correlation IDs:

```python
from app.observability.logging import get_logger, LogContext

logger = get_logger(__name__)

# Automatic correlation ID propagation
with LogContext(correlation_id="req-123", user_id="user-456"):
    logger.info("Processing call", extra={"call_sid": "CA123", "duration": 30})
```

### Log Format

```json
{
  "timestamp": "2024-01-15T10:30:00.123Z",
  "level": "INFO",
  "logger": "app.telephony.calls",
  "message": "Processing call",
  "correlation_id": "req-123",
  "user_id": "user-456",
  "call_sid": "CA123",
  "duration": 30
}
```

### Configuration

```python
from app.observability.logging import configure_logging

configure_logging(
    level="INFO",
    json_format=True,
    include_correlation_id=True,
    output_file="logs/app.jsonl",
)
```

## Metrics (Prometheus)

### Built-in Metrics

- `telephony_calls_total` - Counter of calls by status
- `telephony_call_duration_seconds` - Histogram of call durations
- `telephony_scheduler_jobs_total` - Scheduler job counter
- `telephony_consent_checks_total` - Consent check counter
- `telephony_webhook_deliveries_total` - Webhook delivery counter

### Custom Metrics

```python
from app.observability.metrics import get_metrics

metrics = get_metrics()

# Counter
metrics.increment("my_operation_total", tags={"status": "success"})

# Histogram
metrics.observe("my_operation_duration_seconds", 0.5)

# Gauge
metrics.gauge("active_connections", 42)

# Timer context manager
with metrics.timer("operation_duration"):
    do_work()
```

### Prometheus Export

```python
from app.observability.metrics import PrometheusMetricsExporter

exporter = PrometheusMetricsExporter(port=9090)
exporter.start()
```

## Distributed Tracing

```python
from app.observability.tracing import get_tracer, trace

tracer = get_tracer(__name__)

# Manual span
with tracer.start_span("process_call") as span:
    span.set_attribute("call_sid", "CA123")
    span.set_attribute("direction", "outbound")
    do_work()

# Decorator
@trace("process_webhook")
async def handle_webhook(payload):
    ...
```

### Export to Jaeger/Zipkin

```python
from app.observability.tracing import configure_tracing

configure_tracing(
    service_name="telephony-api",
    jaeger_endpoint="http://jaeger:14268/api/traces",
)
```

## Health Checks

```python
from app.observability.health import HealthChecker, HealthStatus

checker = HealthChecker()

# Register custom checks
checker.register_check("database", check_database)
checker.register_check("redis", check_redis)
checker.register_check("scheduler", check_scheduler)

# Run all checks
results = await checker.run_all()
```

### Kubernetes Probe Endpoint

```python
from fastapi import FastAPI
from app.observability.health import create_health_router

app = FastAPI()
app.include_router(create_health_router())

# Endpoints:
# GET /health/live   - Liveness probe
# GET /health/ready  - Readiness probe
# GET /health        - Full health check
```
""",
            "category": ArticleCategory.OBSERVABILITY,
            "tags": ["observability", "logging", "metrics", "tracing", "health"],
            "status": ArticleStatus.PUBLISHED,
        },
        {
            "title": "Profiling and Performance Analysis",
            "content": """# Profiling and Performance Analysis

This guide covers CPU, async, and memory profiling for the Telephony Platform.

## CPU Profiling

```python
from app.profiling.profiler import Profiler

profiler = Profiler()

# Profile a function
@profiler.profile
def expensive_operation():
    ...

# Or use context manager
with profiler.profile("operation_name"):
    do_work()

# Get results
stats = profiler.get_stats()
profiler.print_stats(sort_by="cumulative", limit=20)

# Generate flame graph data
flame_data = profiler.get_flame_graph_data()
```

### Sampling Profiler (Production)

```python
from app.profiling.profiler import SamplingProfiler

sampler = SamplingProfiler(interval=0.001)  # 1ms intervals
sampler.start()
# ... run workload ...
sampler.stop()

flame_data = sampler.get_flame_graph_data()
```

## Async Profiling

```python
from app.profiling.async_profiler import AsyncProfiler

profiler = AsyncProfiler()

# Profile async function
@profiler.profile_async
async def async_operation():
    ...

# Track specific tasks
async with profiler.track_task("task_name") as task_id:
    await do_async_work()

# Analyze await times
stats = profiler.get_stats()
for task in stats.tasks:
    print(f"{task.name}: {task.total_await_time:.3f}s await, {task.cpu_time:.3f}s CPU")
```

### Event Loop Analysis

```python
from app.profiling.async_profiler import EventLoopAnalyzer

analyzer = EventLoopAnalyzer()
analyzer.start()
# ... run workload ...
analyzer.stop()

# Get blocked time analysis
blocked = analyzer.get_blocked_time()
print(f"Event loop blocked: {blocked.percentage:.1f}%")
print(f"Longest block: {blocked.longest_block:.3f}s")
```

## Memory Profiling

```python
from app.profiling.memory_profiler import MemoryProfiler

profiler = MemoryProfiler()

# Take snapshot
snapshot1 = profiler.take_snapshot()

# ... do work ...

snapshot2 = profiler.take_snapshot()

# Compare snapshots
diff = profiler.compare_snapshots(snapshot1, snapshot2)
for stat in diff.top_stats(10):
    print(f"{stat.size_diff/1024/1024:.1f} MB - {stat.traceback}")
```

### Leak Detection

```python
from app.profiling.memory_profiler import LeakDetector

detector = LeakDetector()

# Start monitoring
detector.start_monitoring(interval=60)  # Check every minute

# ... run long-running workload ...

# Get potential leaks
leaks = detector.get_potential_leaks()
for leak in leaks:
    print(f"Potential leak: {leak.count} objects, {leak.size_mb:.1f} MB")
    print(f"  Traceback: {leak.traceback}")
```

### Object Tracking

```python
from app.profiling.memory_profiler import ObjectTracker

tracker = ObjectTracker()

# Track specific class instances
tracker.track_class("app.models.CallRecord")

# Get instance count over time
counts = tracker.get_instance_counts()
for cls, count in counts.items():
    print(f"{cls}: {count} instances")
```

## Continuous Profiling in CI

```yaml
# .github/workflows/profile.yml
name: Performance Profiling
on: [push, pull_request]
jobs:
  profile:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run CPU profile
        run: |
          python -m app.profiling.profiler --target tests/load_test.py --output profile.prof
      - name: Upload profile
        uses: actions/upload-artifact@v3
        with:
          name: cpu-profile
          path: profile.prof
```
""",
            "category": ArticleCategory.PROFILING,
            "tags": ["profiling", "performance", "cpu", "memory", "async"],
            "status": ArticleStatus.PUBLISHED,
        },
        {
            "title": "Dependency Management Guide",
            "content": """# Dependency Management Guide

This guide covers scanning, updating, and enforcing dependency policies.

## Vulnerability Scanning

```python
from app.dependency_management.scanner import DependencyScanner

scanner = DependencyScanner()

# Scan current environment
result = await scanner.scan_environment()

print(f"Packages scanned: {result.total_packages}")
print(f"Vulnerabilities found: {result.vulnerabilities_found}")
for vuln in result.vulnerabilities:
    print(f"  {vuln.package} {vuln.version}: {vuln.severity} - {vuln.description}")

# Scan requirements file
result = await scanner.scan_requirements("requirements.txt")
```

### CI Integration

```yaml
# .github/workflows/dependency-scan.yml
name: Dependency Scan
on: [push, pull_request]
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Scan dependencies
        run: |
          python -m app.dependency_management.scanner scan --fail-on high
```

## Safe Dependency Updates

```python
from app.dependency_management.updater import DependencyUpdater

updater = DependencyUpdater()

# Create update plan (patch only)
plans = await updater.create_update_plan(strategy="patch")

# Check compatibility
compat = await updater.check_compatibility(plans)
print(f"Warnings: {compat['warnings']}")

# Execute with testing
results = await updater.execute_update_plan(plans, run_tests=True, auto_rollback=True)

for result in results:
    print(f"{result.package}: {'✓' if result.success else '✗'} {result.old_version} -> {result.new_version}")
```

### Update Strategies

- `patch` - Only patch version updates (safe)
- `minor` - Minor version updates (may have new features)
- `major` - Major version updates (breaking changes likely)
- `latest` - Latest available version

## Policy Enforcement

```python
from app.dependency_management.policy import DependencyPolicy, create_strict_policy

# Use strict policy for production
policy = create_strict_policy()

# Check a package
violations = policy.check_package(
    name="requests",
    version="2.28.0",
    license="Apache-2.0",
    vulnerabilities=[],  # From scanner
)

for v in violations:
    print(f"{v.severity.upper()}: {v.message} (action: {v.action.value})")

# Check entire requirements
violations = policy.check_requirements("requirements.txt")

# Check current environment
violations = policy.check_environment()
```

### Policy Configuration

```python
from app.dependency_management.policy import DependencyPolicy, PolicyAction

policy = DependencyPolicy(
    allowed_licenses={"MIT", "Apache-2.0", "BSD-3-Clause"},
    blocked_licenses={"GPL-3.0", "AGPL-3.0"},
    blocked_packages={
        "python-memcached": "Security issues",
        "pycrypto": "Unmaintained",
    },
    max_vulnerability_severity="high",  # Block high/critical
    require_pinned_versions=True,  # Require == for direct deps
    allow_prereleases=False,
    custom_rules=[
        # Custom rule example
    ],
)
```

## License Compliance

The scanner identifies license types:

- **Permissive** (allowed by default): MIT, Apache-2.0, BSD, ISC
- **Copyleft** (blocked by default): GPL, LGPL, AGPL
- **Proprietary** (blocked by default): Commercial licenses
- **Unknown** (warn): Unrecognized licenses

### Generating License Report

```python
from app.dependency_management.scanner import DependencyScanner

scanner = DependencyScanner()
result = await scanner.scan_environment()

# Generate license report
report = scanner.generate_license_report(result)
with open("LICENSE_REPORT.md", "w") as f:
    f.write(report)
```
""",
            "category": ArticleCategory.DEPENDENCY_MANAGEMENT,
            "tags": ["dependencies", "security", "vulnerabilities", "updates", "licenses"],
            "status": ArticleStatus.PUBLISHED,
        },
    ]

    for article_data in defaults:
        # Check if already exists
        existing = None
        for article in kb._articles.values():
            if article.title == article_data["title"]:
                existing = article
                break

        if not existing:
            kb.create_article(**article_data)