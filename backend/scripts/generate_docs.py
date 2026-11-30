#!/usr/bin/env python3
"""
Kilo Improvement #14 (022-R1): Automated Documentation Generator

Generates API documentation, architecture diagrams, and runbooks from code.
Ensures documentation stays in sync with implementation.
"""

from __future__ import annotations

import ast
import inspect
import json
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict

from fastapi import FastAPI
from pydantic import BaseModel


@dataclass
class APIEndpoint:
    """Represents an API endpoint."""
    path: str
    method: str
    summary: str
    description: str
    tags: List[str]
    parameters: List[Dict]
    request_body: Optional[Dict]
    responses: Dict[str, Dict]
    deprecated: bool = False


@dataclass
class DataModel:
    """Represents a data model."""
    name: str
    module: str
    fields: List[Dict]
    relationships: List[Dict]
    docstring: str
    is_pydantic: bool = False


@dataclass
class ArchitectureComponent:
    """Represents an architecture component."""
    name: str
    type: str  # service, database, queue, cache, external
    description: str
    dependencies: List[str]
    technology: str


@dataclass
class DocumentationReport:
    """Generated documentation report."""
    api_endpoints: List[APIEndpoint] = field(default_factory=list)
    data_models: List[DataModel] = field(default_factory=list)
    architecture: List[ArchitectureComponent] = field(default_factory=list)
    runbooks: List[Dict] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    version: str = "0.2.0"


class APIDocumentationGenerator:
    """Generates API documentation from FastAPI app."""
    
    def __init__(self, app: FastAPI):
        self.app = app
    
    def generate(self) -> List[APIEndpoint]:
        """Extract API endpoints from FastAPI app."""
        endpoints = []
        
        for route in self.app.routes:
            if not hasattr(route, 'methods') or not hasattr(route, 'path'):
                continue
            
            # Get endpoint info
            endpoint = APIEndpoint(
                path=route.path,
                method=",".join(route.methods) if route.methods else "UNKNOWN",
                summary=getattr(route, 'summary', '') or '',
                description=getattr(route, 'description', '') or '',
                tags=getattr(route, 'tags', []) or [],
                parameters=[],
                request_body=None,
                responses={},
                deprecated=getattr(route, 'deprecated', False),
            )
            
            # Extract parameters from route dependencies
            if hasattr(route, 'dependant') and route.dependant:
                for param in route.dependant.path_params:
                    endpoint.parameters.append({
                        "name": param.name,
                        "in": "path",
                        "required": True,
                        "schema": {"type": "string"},
                    })
                for param in route.dependant.query_params:
                    endpoint.parameters.append({
                        "name": param.name,
                        "in": "query",
                        "required": param.required,
                        "schema": {"type": "string"},
                    })
            
            # Extract response model
            if hasattr(route, 'response_model') and route.response_model:
                endpoint.responses["200"] = {
                    "description": "Successful response",
                    "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{route.response_model.__name__}"}}}
                }
            
            endpoints.append(endpoint)
        
        return endpoints
    
    def to_openapi(self, endpoints: List[APIEndpoint]) -> Dict:
        """Convert to OpenAPI specification."""
        paths = {}
        for ep in endpoints:
            if ep.path not in paths:
                paths[ep.path] = {}
            
            paths[ep.path][ep.method.lower()] = {
                "summary": ep.summary,
                "description": ep.description,
                "tags": ep.tags,
                "parameters": ep.parameters,
                "responses": ep.responses,
                "deprecated": ep.deprecated,
            }
            
            if ep.request_body:
                paths[ep.path][ep.method.lower()]["requestBody"] = ep.request_body
        
        return {
            "openapi": "3.0.2",
            "info": {
                "title": "AI Sales Agency API",
                "version": "0.2.0",
                "description": "CRM backend foundation for the AI Sales Agency project.",
            },
            "paths": paths,
            "components": {
                "schemas": {},
                "securitySchemes": {
                    "BearerAuth": {
                        "type": "http",
                        "scheme": "bearer",
                        "bearerFormat": "JWT",
                    }
                }
            },
            "security": [{"BearerAuth": []}],
        }


class DataModelExtractor:
    """Extracts data model definitions from SQLAlchemy and Pydantic models."""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
    
    def extract_sqlalchemy_models(self, models_module) -> List[DataModel]:
        """Extract SQLAlchemy model definitions."""
        models = []
        
        for name in dir(models_module):
            obj = getattr(models_module, name)
            if inspect.isclass(obj) and hasattr(obj, '__tablename__'):
                fields = []
                relationships = []
                
                # Get columns
                for col in obj.__table__.columns:
                    fields.append({
                        "name": col.name,
                        "type": str(col.type),
                        "nullable": col.nullable,
                        "primary_key": col.primary_key,
                        "default": str(col.default) if col.default else None,
                    })
                
                # Get relationships
                for rel in obj.__mapper__.relationships:
                    relationships.append({
                        "name": rel.key,
                        "target": rel.mapper.class_.__name__,
                        "type": rel.direction.name,
                        "foreign_keys": [str(fk) for fk in rel.foreign_keys],
                    })
                
                models.append(DataModel(
                    name=name,
                    module=obj.__module__,
                    fields=fields,
                    relationships=relationships,
                    docstring=obj.__doc__ or "",
                    is_pydantic=False,
                ))
        
        return models
    
    def extract_pydantic_models(self, schemas_module) -> List[DataModel]:
        """Extract Pydantic model definitions."""
        models = []
        
        for name in dir(schemas_module):
            obj = getattr(schemas_module, name)
            if inspect.isclass(obj) and issubclass(obj, BaseModel) and obj is not BaseModel:
                fields = []
                
                for field_name, field_info in obj.model_fields.items():
                    fields.append({
                        "name": field_name,
                        "type": str(field_info.annotation),
                        "required": field_info.is_required(),
                        "default": str(field_info.default) if field_info.default is not None else None,
                        "description": field_info.description,
                    })
                
                models.append(DataModel(
                    name=name,
                    module=obj.__module__,
                    fields=fields,
                    relationships=[],
                    docstring=obj.__doc__ or "",
                    is_pydantic=True,
                ))
        
        return models


class ArchitectureDiagramGenerator:
    """Generates architecture diagrams from code analysis."""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
    
    def analyze(self) -> List[ArchitectureComponent]:
        """Analyze codebase to identify architecture components."""
        components = []
        
        # Core services
        components.append(ArchitectureComponent(
            name="FastAPI Application",
            type="service",
            description="Main API server handling HTTP requests",
            dependencies=["PostgreSQL", "Redis"],
            technology="Python 3.10, FastAPI, Uvicorn",
        ))
        
        components.append(ArchitectureComponent(
            name="PostgreSQL Database",
            type="database",
            description="Primary data store for all entities",
            dependencies=[],
            technology="PostgreSQL 15",
        ))
        
        components.append(ArchitectureComponent(
            name="Redis Cache",
            type="cache",
            description="Session storage and rate limiting",
            dependencies=[],
            technology="Redis 7",
        ))
        
        # Detect from code
        self._detect_services(components)
        self._detect_external_apis(components)
        
        return components
    
    def _detect_services(self, components: List[ArchitectureComponent]) -> None:
        """Detect internal services from code structure."""
        backend_dir = self.project_root / "backend" / "app"
        if not backend_dir.exists():
            return
        
        # Check for service modules
        service_dirs = [
            "api/v1",
            "models",
            "services",
            "core",
        ]
        
        for sd in service_dirs:
            path = backend_dir / sd
            if path.exists():
                components.append(ArchitectureComponent(
                    name=f"Service Layer: {sd}",
                    type="service",
                    description=f"Internal service module: {sd}",
                    dependencies=[],
                    technology="Python",
                ))
    
    def _detect_external_apis(self, components: List[ArchitectureComponent]) -> None:
        """Detect external API integrations."""
        # Check for common external API patterns
        external_apis = {
            "openai": "OpenAI API",
            "anthropic": "Anthropic API",
            "twilio": "Twilio",
            "sendgrid": "SendGrid",
            "stripe": "Stripe",
            "razorpay": "Razorpay",
        }
        
        # Scan imports
        for py_file in self.project_root.rglob("*.py"):
            if "__pycache__" in str(py_file):
                continue
            try:
                content = py_file.read_text()
                for key, name in external_apis.items():
                    if key in content.lower():
                        if not any(c.name == name for c in components):
                            components.append(ArchitectureComponent(
                                name=name,
                                type="external",
                                description=f"External API integration: {name}",
                                dependencies=[],
                                technology="REST/GraphQL",
                            ))
            except Exception:
                pass


class RunbookGenerator:
    """Generates operational runbooks from code patterns."""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
    
    def generate(self) -> List[Dict]:
        """Generate runbooks for common operations."""
        runbooks = []
        
        # Database migration runbook
        runbooks.append({
            "title": "Database Migration",
            "category": "database",
            "description": "Apply database migrations",
            "steps": [
                "Verify DATABASE_URL is set correctly",
                "Run: python -m app.migrations.manager",
                "Verify migration applied: SELECT * FROM schema_migrations;",
                "Check application health: curl /health",
            ],
            "rollback": "Manual SQL rollback required - no auto-rollback",
            "prerequisites": ["Database backup", "Maintenance window"],
        })
        
        # Deployment runbook
        runbooks.append({
            "title": "Application Deployment",
            "category": "deployment",
            "description": "Deploy application to environment",
            "steps": [
                "Run deployment checker: python scripts/deployment_check.py --env production",
                "Build frontend: cd frontend && npm run build",
                "Run database migrations",
                "Restart application server",
                "Verify health endpoint: curl /health",
                "Run smoke tests: python -m pytest tests/smoke/ -v",
            ],
            "rollback": "Revert to previous Docker image / git commit",
            "prerequisites": ["CI/CD pipeline passed", "Database backup"],
        })
        
        # Incident response runbook
        runbooks.append({
            "title": "High Error Rate Incident",
            "category": "incident",
            "description": "Respond to elevated error rates",
            "steps": [
                "Check health endpoint: curl /health",
                "Check application logs: journalctl -u app -f",
                "Check database connectivity",
                "Check external API status (OpenAI, Twilio, etc.)",
                "Scale up workers if resource exhaustion",
                "Enable circuit breakers if external API failing",
            ],
            "escalation": "Page on-call engineer if not resolved in 15 minutes",
            "prerequisites": ["Monitoring alerts configured", "Log access"],
        })
        
        # Performance degradation runbook
        runbooks.append({
            "title": "Performance Degradation",
            "category": "performance",
            "description": "Investigate and resolve performance issues",
            "steps": [
                "Run profiler: python scripts/profiler.py",
                "Check database slow query log",
                "Check connection pool exhaustion",
                "Check Redis memory usage",
                "Review recent deployments for regressions",
                "Scale horizontally if CPU/memory saturated",
            ],
            "escalation": "Engage platform team if database optimization needed",
            "prerequisites": ["Profiling baseline established", "Metrics dashboard access"],
        })
        
        return runbooks


class DocumentationGenerator:
    """Main documentation generator orchestrator."""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.report = DocumentationReport()
    
    def generate_all(self) -> DocumentationReport:
        """Generate all documentation artifacts."""
        print("Generating documentation...")
        
        # Generate API docs
        print("  Generating API documentation...")
        self._generate_api_docs()
        
        # Generate data model docs
        print("  Generating data model documentation...")
        self._generate_data_models()
        
        # Generate architecture diagram
        print("  Generating architecture diagram...")
        self._generate_architecture()
        
        # Generate runbooks
        print("  Generating runbooks...")
        self._generate_runbooks()
        
        return self.report
    
    def _generate_api_docs(self):
        """Generate API documentation."""
        try:
            from app.main import app
            generator = APIDocumentationGenerator(app)
            endpoints = generator.generate()
            self.report.api_endpoints = endpoints
            
            # Save OpenAPI spec
            openapi_spec = generator.to_openapi(endpoints)
            output_path = self.project_root / "docs" / "openapi.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(openapi_spec, indent=2))
            print(f"    OpenAPI spec saved to {output_path}")
        except Exception as e:
            print(f"    Warning: Could not generate API docs: {e}")
    
    def _generate_data_models(self):
        """Generate data model documentation."""
        try:
            import app.models as models_module
            import app.schemas as schemas_module
            
            extractor = DataModelExtractor(self.project_root)
            sqlalchemy_models = extractor.extract_sqlalchemy_models(models_module)
            pydantic_models = extractor.extract_pydantic_models(schemas_module)
            
            self.report.data_models = sqlalchemy_models + pydantic_models
            
            # Save model docs
            output_path = self.project_root / "docs" / "data_models.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps([
                {
                    "name": m.name,
                    "module": m.module,
                    "is_pydantic": m.is_pydantic,
                    "fields": m.fields,
                    "relationships": m.relationships,
                    "docstring": m.docstring,
                }
                for m in self.report.data_models
            ], indent=2))
            print(f"    Data models saved to {output_path}")
        except Exception as e:
            print(f"    Warning: Could not generate data models: {e}")
    
    def _generate_architecture(self):
        """Generate architecture documentation."""
        try:
            generator = ArchitectureDiagramGenerator(self.project_root)
            components = generator.analyze()
            self.report.architecture = components
            
            # Save architecture
            output_path = self.project_root / "docs" / "architecture.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps([
                {
                    "name": c.name,
                    "type": c.type,
                    "description": c.description,
                    "dependencies": c.dependencies,
                    "technology": c.technology,
                }
                for c in components
            ], indent=2))
            print(f"    Architecture saved to {output_path}")
            
            # Generate Mermaid diagram
            self._generate_mermaid_diagram(components)
        except Exception as e:
            print(f"    Warning: Could not generate architecture: {e}")
    
    def _generate_mermaid_diagram(self, components: List[ArchitectureComponent]):
        """Generate Mermaid architecture diagram."""
        lines = [
            "graph TB",
            "    subgraph Client",
            "    FE[Frontend React App]",
            "    end",
            "",
            "    subgraph API",
            "    API[FastAPI Backend]",
            "    end",
            "",
            "    subgraph Data",
            "    DB[(PostgreSQL)]",
            "    REDIS[(Redis Cache)]",
            "    end",
            "",
            "    FE --> API",
            "    API --> DB",
            "    API --> REDIS",
        ]
        
        # Add external services
        external = [c for c in components if c.type == "external"]
        for ext in external:
            lines.append(f"    EXT_{ext.name.replace(' ', '_')}[{ext.name}]")
            lines.append(f"    API --> EXT_{ext.name.replace(' ', '_')}")
        
        output_path = self.project_root / "docs" / "architecture.mmd"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines))
        print(f"    Mermaid diagram saved to {output_path}")
    
    def _generate_runbooks(self):
        """Generate operational runbooks."""
        generator = RunbookGenerator(self.project_root)
        runbooks = generator.generate()
        self.report.runbooks = runbooks
        
        # Save runbooks
        output_path = self.project_root / "docs" / "runbooks.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(runbooks, indent=2))
        print(f"    Runbooks saved to {output_path}")
        
        # Generate markdown runbooks
        self._generate_markdown_runbooks(runbooks)
    
    def _generate_markdown_runbooks(self, runbooks: List[Dict]):
        """Generate markdown runbook files."""
        runbook_dir = self.project_root / "docs" / "runbooks"
        runbook_dir.mkdir(parents=True, exist_ok=True)
        
        for rb in runbooks:
            safe_title = rb["title"].lower().replace(" ", "_").replace("/", "_")
            md_path = runbook_dir / f"{safe_title}.md"
            
            lines = [
                f"# {rb['title']}",
                f"**Category:** {rb['category']}",
                f"**Description:** {rb['description']}",
                "",
                "## Prerequisites",
            ]
            for prereq in rb.get("prerequisites", []):
                lines.append(f"- {prereq}")
            
            lines.extend(["", "## Steps"])
            for i, step in enumerate(rb.get("steps", []), 1):
                lines.append(f"{i}. {step}")
            
            if "rollback" in rb:
                lines.extend(["", "## Rollback", rb["rollback"]])
            
            if "escalation" in rb:
                lines.extend(["", "## Escalation", rb["escalation"]])
            
            md_path.write_text("\n".join(lines))
        
        print(f"    Markdown runbooks saved to {runbook_dir}")


def main():
    project_root = Path(__file__).parent.parent
    generator = DocumentationGenerator(project_root)
    report = generator.generate_all()
    
    # Save comprehensive report
    output_path = project_root / "docs" / "documentation_report.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps({
        "api_endpoints_count": len(report.api_endpoints),
        "data_models_count": len(report.data_models),
        "architecture_components_count": len(report.architecture),
        "runbooks_count": len(report.runbooks),
        "generated_at": report.generated_at,
        "version": report.version,
    }, indent=2))
    
    print(f"\n=== Documentation Generation Complete ===")
    print(f"API Endpoints: {len(report.api_endpoints)}")
    print(f"Data Models: {len(report.data_models)}")
    print(f"Architecture Components: {len(report.architecture)}")
    print(f"Runbooks: {len(report.runbooks)}")
    print(f"Report saved to {output_path}")


if __name__ == "__main__":
    main()