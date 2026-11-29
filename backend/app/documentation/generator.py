"""
Documentation Generator - Kilo Area 6
Generates documentation from code, configs, and runtime information.
"""

import ast
import inspect
import asyncio
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


@dataclass
class DocSection:
    """A section of generated documentation."""
    title: str
    content: str
    level: int = 1
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModuleDoc:
    """Documentation for a module."""
    name: str
    file_path: str
    docstring: str
    classes: List[Dict[str, Any]] = field(default_factory=list)
    functions: List[Dict[str, Any]] = field(default_factory=list)
    constants: List[Dict[str, Any]] = field(default_factory=list)


class DocGenerator:
    """
    Generates documentation from Python source code.
    """

    def __init__(self, project_root: str = "."):
        self.project_root = Path(project_root).resolve()
        self._modules: Dict[str, ModuleDoc] = {}

    def scan_project(
        self,
        include_patterns: List[str] = None,
        exclude_patterns: List[str] = None,
    ) -> Dict[str, ModuleDoc]:
        """Scan project for Python modules and extract documentation."""
        include_patterns = include_patterns or ["**/*.py"]
        exclude_patterns = exclude_patterns or ["**/__pycache__/**", "**/test_*.py", "**/*_test.py"]

        for pattern in include_patterns:
            for file_path in self.project_root.glob(pattern):
                if any(file_path.match(exc) for exc in exclude_patterns):
                    continue

                if file_path.is_file():
                    module_doc = self._parse_module(file_path)
                    if module_doc:
                        self._modules[module_doc.name] = module_doc

        return self._modules

    def _parse_module(self, file_path: Path) -> Optional[ModuleDoc]:
        """Parse a Python module for documentation."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            tree = ast.parse(content)
            module_name = self._get_module_name(file_path)

            # Extract module docstring
            docstring = ast.get_docstring(tree) or ""

            # Extract classes, functions, constants
            classes = []
            functions = []
            constants = []

            for node in ast.iter_child_nodes(tree):
                if isinstance(node, ast.ClassDef):
                    classes.append(self._parse_class(node, content))
                elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                    functions.append(self._parse_function(node, content))
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id.isupper():
                            constants.append({
                                "name": target.id,
                                "value": ast.unparse(node.value) if hasattr(ast, 'unparse') else "complex",
                                "lineno": node.lineno,
                            })

            return ModuleDoc(
                name=module_name,
                file_path=str(file_path.relative_to(self.project_root)),
                docstring=docstring,
                classes=classes,
                functions=functions,
                constants=constants,
            )

        except Exception as e:
            logger.debug(f"Failed to parse {file_path}: {e}")
            return None

    def _get_module_name(self, file_path: Path) -> str:
        """Get module name from file path."""
        relative = file_path.relative_to(self.project_root)
        parts = list(relative.parts)
        if parts[-1] == "__init__.py":
            parts = parts[:-1]
        else:
            parts[-1] = parts[-1].replace(".py", "")
        return ".".join(parts)

    def _parse_class(self, node: ast.ClassDef, content: str) -> Dict[str, Any]:
        """Parse a class definition."""
        methods = []
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                methods.append(self._parse_function(item, content))

        return {
            "name": node.name,
            "docstring": ast.get_docstring(node) or "",
            "lineno": node.lineno,
            "methods": methods,
            "bases": [ast.unparse(base) if hasattr(ast, 'unparse') else str(base) for base in node.bases],
            "decorators": [ast.unparse(d) if hasattr(ast, 'unparse') else str(d) for d in node.decorator_list],
        }

    def _parse_function(self, node: ast.FunctionDef, content: str) -> Dict[str, Any]:
        """Parse a function definition."""
        args = []
        for arg in node.args.args:
            arg_info = {"name": arg.arg}
            if arg.annotation:
                arg_info["type"] = ast.unparse(arg.annotation) if hasattr(ast, 'unparse') else str(arg.annotation)
            args.append(arg_info)

        returns = None
        if node.returns:
            returns = ast.unparse(node.returns) if hasattr(ast, 'unparse') else str(node.returns)

        return {
            "name": node.name,
            "docstring": ast.get_docstring(node) or "",
            "lineno": node.lineno,
            "args": args,
            "returns": returns,
            "is_async": isinstance(node, ast.AsyncFunctionDef),
            "decorators": [ast.unparse(d) if hasattr(ast, 'unparse') else str(d) for d in node.decorator_list],
        }

    def generate_markdown(self, output_dir: str = "docs") -> Dict[str, str]:
        """Generate Markdown documentation."""
        output_path = self.project_root / output_dir
        output_path.mkdir(exist_ok=True)

        files = {}

        # Generate index
        index_content = self._generate_index()
        files["index.md"] = index_content
        (output_path / "index.md").write_text(index_content)

        # Generate module docs
        for module_name, module in self._modules.items():
            content = self._generate_module_markdown(module)
            file_name = f"{module_name.replace('.', '_')}.md"
            files[file_name] = content
            (output_path / file_name).write_text(content)

        return files

    def _generate_index(self) -> str:
        """Generate index page."""
        lines = [
            "# Project Documentation",
            "",
            f"Generated: {datetime.now(timezone.utc).isoformat()}",
            "",
            "## Modules",
            "",
        ]

        for module_name, module in sorted(self._modules.items()):
            first_line = module.docstring.split("\n")[0] if module.docstring else ""
            lines.append(f"- [{module_name}]({module_name.replace('.', '_')}.md) - {first_line}")

        return "\n".join(lines)

    def _generate_module_markdown(self, module: ModuleDoc) -> str:
        """Generate markdown for a module."""
        lines = [
            f"# {module.name}",
            "",
            f"File: `{module.file_path}`",
            "",
        ]

        if module.docstring:
            lines.extend([module.docstring, ""])

        if module.constants:
            lines.append("## Constants")
            lines.append("")
            for const in module.constants:
                lines.append(f"- **{const['name']}** = `{const['value']}` (line {const['lineno']})")
            lines.append("")

        if module.classes:
            lines.append("## Classes")
            lines.append("")
            for cls in module.classes:
                lines.append(f"### {cls['name']}")
                lines.append("")
                if cls['docstring']:
                    lines.append(cls['docstring'])
                    lines.append("")

                if cls['bases']:
                    lines.append(f"**Inherits from:** {', '.join(cls['bases'])}")
                    lines.append("")

                if cls['methods']:
                    lines.append("**Methods:**")
                    for method in cls['methods']:
                        lines.append(f"- `{method['name']}` (line {method['lineno']})")
                        if method['docstring']:
                            first_line = method['docstring'].split("\n")[0]
                            lines.append(f"  - {first_line}")
                    lines.append("")

        if module.functions:
            lines.append("## Functions")
            lines.append("")
            for func in module.functions:
                lines.append(f"### {func['name']}")
                lines.append("")
                if func['is_async']:
                    lines.append("*Async function*")
                    lines.append("")

                if func['args']:
                    lines.append("**Arguments:**")
                    for arg in func['args']:
                        type_str = f": {arg['type']}" if arg.get('type') else ""
                        lines.append(f"- `{arg['name']}`{type_str}")
                    lines.append("")

                if func['returns']:
                    lines.append(f"**Returns:** `{func['returns']}`")
                    lines.append("")

                if func['docstring']:
                    lines.append(func['docstring'])
                    lines.append("")

        return "\n".join(lines)

    def generate_openapi(self, routes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate OpenAPI spec from routes."""
        return {
            "openapi": "3.0.0",
            "info": {
                "title": "Telephony API",
                "version": "1.0.0",
                "description": "Auto-generated API documentation",
            },
            "paths": self._routes_to_paths(routes),
        }

    def _routes_to_paths(self, routes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Convert routes to OpenAPI paths."""
        paths = {}
        for route in routes:
            path = route.get("path", "")
            method = route.get("method", "GET").lower()

            if path not in paths:
                paths[path] = {}

            paths[path][method] = {
                "summary": route.get("summary", ""),
                "description": route.get("description", ""),
                "parameters": route.get("parameters", []),
                "responses": route.get("responses", {"200": {"description": "Success"}}),
            }

        return paths


# Global doc generator
_doc_generator: Optional["DocGenerator"] = None


def get_doc_generator() -> DocGenerator:
    """Get the global doc generator."""
    global _doc_generator
    if _doc_generator is None:
        _doc_generator = DocGenerator()
    return _doc_generator


def set_doc_generator(generator: DocGenerator) -> None:
    """Set the global doc generator."""
    global _doc_generator
    _doc_generator = generator