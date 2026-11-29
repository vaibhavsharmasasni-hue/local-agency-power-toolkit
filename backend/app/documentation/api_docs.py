"""
API Documentation Generator - Kilo Area 6
Generates OpenAPI/Swagger documentation from FastAPI routes and runtime.
"""

import inspect
from typing import Dict, Any, List, Optional, Set, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class RouteInfo:
    """Information about an API route."""
    path: str
    method: str
    name: str
    summary: str = ""
    description: str = ""
    tags: List[str] = field(default_factory=list)
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    request_body: Optional[Dict[str, Any]] = None
    responses: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    security: List[Dict[str, Any]] = field(default_factory=list)
    deprecated: bool = False


@dataclass
class SchemaInfo:
    """Information about a schema/model."""
    name: str
    type: str
    properties: Dict[str, Any] = field(default_factory=dict)
    required: List[str] = field(default_factory=list)
    description: str = ""
    example: Any = None


class APIDocGenerator:
    """
    Generates OpenAPI documentation from FastAPI application.
    """

    def __init__(self, app=None, title: str = "Telephony API", version: str = "1.0.0"):
        self.app = app
        self.title = title
        self.version = version
        self.description = "Telephony Infrastructure API"
        self._routes: List[RouteInfo] = []
        self._schemas: Dict[str, SchemaInfo] = {}
        self._security_schemes: Dict[str, Dict[str, Any]] = {}

    def set_app(self, app) -> None:
        """Set the FastAPI app."""
        self.app = app

    def extract_routes(self) -> List[RouteInfo]:
        """Extract routes from FastAPI app."""
        if not self.app:
            return []

        self._routes = []
        for route in self.app.routes:
            if hasattr(route, "methods") and hasattr(route, "path"):
                for method in route.methods:
                    if method in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
                        route_info = self._extract_route_info(route, method)
                        if route_info:
                            self._routes.append(route_info)

        return self._routes

    def _extract_route_info(self, route, method: str) -> Optional[RouteInfo]:
        """Extract information from a route."""
        try:
            # Get endpoint function
            endpoint = getattr(route, "endpoint", None)
            if not endpoint:
                return None

            # Get basic info
            path = getattr(route, "path", "")
            name = getattr(route, "name", endpoint.__name__)
            summary = getattr(route, "summary", "") or endpoint.__doc__ or ""
            description = getattr(route, "description", "") or ""
            tags = getattr(route, "tags", [])
            deprecated = getattr(route, "deprecated", False)

            # Extract parameters
            parameters = self._extract_parameters(endpoint, route)

            # Extract request body
            request_body = self._extract_request_body(endpoint)

            # Extract responses
            responses = self._extract_responses(endpoint, route)

            # Extract security
            security = self._extract_security(route)

            return RouteInfo(
                path=path,
                method=method.upper(),
                name=name,
                summary=summary.split("\n")[0] if summary else "",
                description=description,
                tags=tags,
                parameters=parameters,
                request_body=request_body,
                responses=responses,
                security=security,
                deprecated=deprecated,
            )
        except Exception as e:
            logger.debug(f"Failed to extract route info: {e}")
            return None

    def _extract_parameters(self, endpoint, route) -> List[Dict[str, Any]]:
        """Extract parameters from endpoint signature and route."""
        parameters = []

        # Get path parameters from route
        path_params = getattr(route, "path_params", {})
        for name, param_info in path_params.items():
            parameters.append({
                "name": name,
                "in": "path",
                "required": True,
                "schema": param_info.get("schema", {"type": "string"}),
                "description": param_info.get("description", ""),
            })

        # Get query parameters from signature
        sig = inspect.signature(endpoint)
        for param_name, param in sig.parameters.items():
            if param_name in ("self", "request", "response", "background_tasks"):
                continue

            # Check if already in path params
            if any(p["name"] == param_name and p["in"] == "path" for p in parameters):
                continue

            param_schema = self._get_param_schema(param)
            param_info = {
                "name": param_name,
                "in": "query",
                "required": param.default == inspect.Parameter.empty,
                "schema": param_schema,
                "description": "",
            }
            parameters.append(param_info)

        return parameters

    def _get_param_schema(self, param: inspect.Parameter) -> Dict[str, Any]:
        """Get schema for a parameter."""
        annotation = param.annotation
        if annotation == inspect.Parameter.empty:
            return {"type": "string"}

        # Handle common types
        if annotation == int:
            return {"type": "integer"}
        elif annotation == float:
            return {"type": "number"}
        elif annotation == bool:
            return {"type": "boolean"}
        elif annotation == str:
            return {"type": "string"}
        elif hasattr(annotation, "__origin__"):
            # Handle generics like List[str], Optional[int]
            origin = annotation.__origin__
            if origin == list or origin == List:
                args = annotation.__args__
                if args:
                    return {"type": "array", "items": self._get_type_schema(args[0])}
                return {"type": "array", "items": {"type": "string"}}
            elif origin == dict or origin == Dict:
                return {"type": "object"}
            elif origin == Optional or str(origin).startswith("typing.Union"):
                # Optional[T] is Union[T, None]
                args = [a for a in annotation.__args__ if a != type(None)]
                if args:
                    return self._get_type_schema(args[0])
        elif inspect.isclass(annotation):
            # Check for Pydantic models
            if hasattr(annotation, "__fields__") or hasattr(annotation, "model_fields"):
                # It's a model, reference it
                return {"$ref": f"#/components/schemas/{annotation.__name__}"}

        return {"type": "string"}

    def _get_type_schema(self, annotation) -> Dict[str, Any]:
        """Get schema for a type annotation."""
        return self._get_param_schema(type("Param", (), {"annotation": annotation, "default": inspect.Parameter.empty})())

    def _extract_request_body(self, endpoint) -> Optional[Dict[str, Any]]:
        """Extract request body schema."""
        sig = inspect.signature(endpoint)
        for param_name, param in sig.parameters.items():
            if param_name in ("self", "request", "response", "background_tasks"):
                continue

            annotation = param.annotation
            if annotation != inspect.Parameter.empty and inspect.isclass(annotation):
                if hasattr(annotation, "__fields__") or hasattr(annotation, "model_fields"):
                    # It's a Pydantic model
                    schema = self._model_to_schema(annotation)
                    return {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": f"#/components/schemas/{annotation.__name__}"}
                            }
                        }
                    }

        return None

    def _extract_responses(self, endpoint, route) -> Dict[str, Dict[str, Any]]:
        """Extract response schemas."""
        responses = {}

        # Get response model from route
        response_model = getattr(route, "response_model", None)
        if response_model:
            if hasattr(response_model, "__fields__") or hasattr(response_model, "model_fields"):
                responses["200"] = {
                    "description": "Successful response",
                    "content": {
                        "application/json": {
                            "schema": {"$ref": f"#/components/schemas/{response_model.__name__}"}
                        }
                    }
                }
            else:
                responses["200"] = {
                    "description": "Successful response",
                    "content": {
                        "application/json": {
                            "schema": {"type": "string"}
                        }
                    }
                }

        # Default responses
        if "422" not in responses:
            responses["422"] = {
                "description": "Validation Error",
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/ValidationError"}
                    }
                }
            }

        return responses

    def _extract_security(self, route) -> List[Dict[str, Any]]:
        """Extract security requirements."""
        security = getattr(route, "security", None)
        if security:
            return security
        # Check for dependencies that might be auth
        dependencies = getattr(route, "dependencies", [])
        for dep in dependencies:
            if hasattr(dep, "dependency") and "auth" in str(dep.dependency).lower():
                return [{"BearerAuth": []}]
        return []

    def _model_to_schema(self, model) -> Dict[str, Any]:
        """Convert Pydantic model to JSON schema."""
        if hasattr(model, "model_json_schema"):
            # Pydantic v2
            return model.model_json_schema()
        elif hasattr(model, "schema"):
            # Pydantic v1
            return model.schema()
        return {"type": "object"}

    def extract_schemas(self) -> Dict[str, SchemaInfo]:
        """Extract all schemas from routes."""
        self._schemas = {}

        for route_info in self._routes:
            # Extract from request body
            if route_info.request_body:
                content = route_info.request_body.get("content", {})
                for media_type, media_info in content.items():
                    schema = media_info.get("schema", {})
                    if "$ref" in schema:
                        ref = schema["$ref"]
                        name = ref.split("/")[-1]
                        if name not in self._schemas:
                            # We'd need the actual model to extract details
                            self._schemas[name] = SchemaInfo(name=name, type="object")

            # Extract from responses
            for response in route_info.responses.values():
                content = response.get("content", {})
                for media_type, media_info in content.items():
                    schema = media_info.get("schema", {})
                    if "$ref" in schema:
                        ref = schema["$ref"]
                        name = ref.split("/")[-1]
                        if name not in self._schemas:
                            self._schemas[name] = SchemaInfo(name=name, type="object")

        return self._schemas

    def add_security_scheme(self, name: str, scheme: Dict[str, Any]) -> None:
        """Add a security scheme."""
        self._security_schemes[name] = scheme

    def generate_openapi(self) -> Dict[str, Any]:
        """Generate complete OpenAPI specification."""
        # Extract routes if not done
        if not self._routes:
            self.extract_routes()

        # Extract schemas
        self.extract_schemas()

        # Build paths
        paths = {}
        for route in self._routes:
            if route.path not in paths:
                paths[route.path] = {}

            path_item = {
                "summary": route.summary,
                "description": route.description,
                "tags": route.tags,
                "parameters": route.parameters,
                "responses": route.responses,
                "deprecated": route.deprecated,
            }

            if route.request_body:
                path_item["requestBody"] = route.request_body

            if route.security:
                path_item["security"] = route.security

            paths[route.path][route.method.lower()] = path_item

        # Build components
        components = {
            "schemas": {},
            "securitySchemes": self._security_schemes,
        }

        # Add default security scheme if none
        if not self._security_schemes:
            components["securitySchemes"]["BearerAuth"] = {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
            }

        return {
            "openapi": "3.0.3",
            "info": {
                "title": self.title,
                "version": self.version,
                "description": self.description,
                "contact": {
                    "name": "Telephony Platform Team",
                },
            },
            "servers": [
                {"url": "/api/v1", "description": "API v1"},
            ],
            "paths": paths,
            "components": components,
            "tags": self._get_unique_tags(),
        }

    def _get_unique_tags(self) -> List[Dict[str, str]]:
        """Get unique tags from all routes."""
        tags_set = set()
        for route in self._routes:
            for tag in route.tags:
                tags_set.add(tag)

        return [{"name": tag, "description": f"{tag} operations"} for tag in sorted(tags_set)]

    def save_openapi(self, file_path: str, format: str = "json") -> None:
        """Save OpenAPI spec to file."""
        spec = self.generate_openapi()
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        if format.lower() == "yaml":
            import yaml
            with open(path, "w") as f:
                yaml.dump(spec, f, sort_keys=False)
        else:
            with open(path, "w") as f:
                json.dump(spec, f, indent=2)

        logger.info(f"OpenAPI spec saved to {file_path}")

    def generate_redoc_html(self, openapi_path: str = "/openapi.json") -> str:
        """Generate ReDoc HTML page."""
        return f"""<!DOCTYPE html>
<html>
<head>
    <title>{self.title} - API Documentation</title>
    <meta charset="utf-8"/>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link href="https://fonts.googleapis.com/css?family=Montserrat:300,400,700|Roboto:300,400,700" rel="stylesheet">
    <style>
        body {{ margin: 0; padding: 0; }}
    </style>
</head>
<body>
    <redoc spec-url="{openapi_path}"></redoc>
    <script src="https://cdn.redoc.ly/redoc/latest/bundles/redoc.standalone.js"></script>
</body>
</html>"""

    def generate_swagger_html(self, openapi_path: str = "/openapi.json") -> str:
        """Generate Swagger UI HTML page."""
        return f"""<!DOCTYPE html>
<html>
<head>
    <title>{self.title} - API Documentation</title>
    <link rel="stylesheet" type="text/css" href="https://unpkg.com/swagger-ui-dist@5.9.0/swagger-ui.css" />
    <style>
        html {{ box-sizing: border-box; }}
        *, *:before, *:after {{ box-sizing: inherit; }}
        body {{ margin: 0; padding: 0; }}
    </style>
</head>
<body>
    <div id="swagger-ui"></div>
    <script src="https://unpkg.com/swagger-ui-dist@5.9.0/swagger-ui-bundle.js"></script>
    <script>
        window.onload = function() {{
            window.ui = SwaggerUIBundle({{
                url: '{openapi_path}',
                dom_id: '#swagger-ui',
                deepLinking: true,
                presets: [
                    SwaggerUIBundle.presets.apis,
                    SwaggerUIBundle.SwaggerUIStandalonePreset
                ],
                layout: "StandaloneLayout"
            }});
        }};
    </script>
</body>
</html>"""


# Global API doc generator
_api_doc_generator: Optional["APIDocGenerator"] = None


def get_api_doc_generator() -> APIDocGenerator:
    """Get the global API doc generator."""
    global _api_doc_generator
    if _api_doc_generator is None:
        _api_doc_generator = APIDocGenerator()
    return _api_doc_generator


def set_api_doc_generator(generator: APIDocGenerator) -> None:
    """Set the global API doc generator."""
    global _api_doc_generator
    _api_doc_generator = generator