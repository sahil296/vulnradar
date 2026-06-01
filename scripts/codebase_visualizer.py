#!/usr/bin/env python3
"""Build an AI-review-oriented 3D codebase graph.

The scanner is intentionally dependency-free. It extracts enough structure for
architecture review without trying to become a full language server.
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import html
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "dist",
    "build",
    "coverage",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".cache",
    ".next",
    ".nuxt",
    ".turbo",
    "graphify-out",
}

GENERATED_FILE_PATTERNS = {
    "graph.json",
    "codebase-visualization.html",
    "codebase-architecture.md",
    "architecture-summary.md",
    "project-graph.md",
    "graph3d.html",
    "codebase-ai.xml",
    "repomix-output.xml",
    "scan_resp*.json",
    "structure.txt",
    "*.graph.json",
    "*.graph.html",
    "*.generated.html",
    "*.generated.json",
    "*.log",
    "*.out",
}

SOURCE_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".css",
    ".scss",
    ".html",
    ".md",
    ".sh",
    ".yml",
    ".yaml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".txt",
    ".json",
    ".xml",
    ".properties",
}

CODE_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx"}
JS_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx"}
LARGE_OUTPUT_LIMITS = {
    ".json": 160 * 1024,
    ".html": 256 * 1024,
    ".xml": 512 * 1024,
}
MAX_TEXT_READ_BYTES = 2 * 1024 * 1024

NODE_COLORS = {
    "backend": "#4e79a7",
    "frontend": "#59a14f",
    "api": "#f28e2b",
    "database": "#b07aa1",
    "service": "#e15759",
    "ai": "#edc949",
    "test": "#76b7b2",
    "config": "#af7aa1",
    "folder": "#8d99ae",
    "function": "#a0cbe8",
    "class": "#c6a0d8",
    "external": "#bab0ac",
    "asset": "#9c755f",
    "docs": "#d7b5a6",
    "other": "#6b7280",
}


@dataclass
class FileInfo:
    path: Path
    rel: str
    size: int
    ext: str
    category: str
    purpose: str
    loc: int = 0
    text: str = ""
    imports: list[dict[str, Any]] = field(default_factory=list)
    functions: list[dict[str, Any]] = field(default_factory=list)
    classes: list[dict[str, Any]] = field(default_factory=list)
    routes: list[dict[str, Any]] = field(default_factory=list)
    db_models: list[dict[str, Any]] = field(default_factory=list)
    components: list[dict[str, Any]] = field(default_factory=list)
    api_calls: list[str] = field(default_factory=list)
    parse_error: str | None = None
    complexity: int = 0
    risk_score: int = 0
    dependencies: list[str] = field(default_factory=list)


class GraphBuilder:
    def __init__(self, root: Path, output_graph: Path, output_html: Path, output_summary: Path) -> None:
        self.root = root.resolve()
        self.output_graph = output_graph
        self.output_html = output_html
        self.output_summary = output_summary
        self.nodes: dict[str, dict[str, Any]] = {}
        self.links: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.file_infos: dict[str, FileInfo] = {}
        self.module_to_file: dict[str, str] = {}
        self.route_index: dict[str, str] = {}
        self.folder_ids: set[str] = set()
        self.package_json_dependencies: set[str] = set()

    def build(self) -> dict[str, Any]:
        files = self.discover_files()
        self.index_python_modules(files)
        self.load_package_dependencies(files)

        self.add_folder(Path("."))
        for path in files:
            self.add_folder(path.parent.relative_to(self.root))

        for path in files:
            info = self.analyze_file(path)
            self.file_infos[info.rel] = info
            self.add_file_node(info)

        self.resolve_dependencies()
        self.add_folder_links()
        self.add_symbol_nodes()
        self.add_external_dependency_nodes()
        self.add_route_cross_links()
        self.annotate_connected_dependencies()

        metadata = self.build_metadata()
        return {
            "metadata": metadata,
            "nodes": sorted(self.nodes.values(), key=lambda n: (n.get("kind", ""), n.get("id", ""))),
            "links": sorted(self.links.values(), key=lambda e: (e["source"], e["target"], e["type"])),
        }

    def discover_files(self) -> list[Path]:
        files: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            current = Path(dirpath)
            dirnames[:] = [
                name
                for name in sorted(dirnames)
                if not self.should_exclude_dir(name, current / name)
            ]
            for filename in sorted(filenames):
                path = current / filename
                if self.should_exclude_file(path):
                    continue
                files.append(path)
        return files

    def should_exclude_dir(self, name: str, path: Path) -> bool:
        if name in EXCLUDED_DIRS:
            return True
        if name.endswith(".egg-info"):
            return True
        rel = self.rel_path(path)
        if rel.startswith("docs/generated"):
            return True
        return False

    def should_exclude_file(self, path: Path) -> bool:
        name = path.name
        rel = self.rel_path(path)
        if rel in {
            self.rel_path(self.output_graph),
            self.rel_path(self.output_html),
            self.rel_path(self.output_summary),
        }:
            return True
        if any(fnmatch.fnmatch(name, pattern) for pattern in GENERATED_FILE_PATTERNS):
            return True
        if any(part in EXCLUDED_DIRS for part in path.relative_to(self.root).parts[:-1]):
            return True
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".sqlite", ".db"}:
            return False
        if path.suffix.lower() not in SOURCE_EXTENSIONS and name not in {"Dockerfile", "Jenkinsfile"} and not name.startswith("Dockerfile"):
            return True
        size = path.stat().st_size
        limit = LARGE_OUTPUT_LIMITS.get(path.suffix.lower())
        if limit and size > limit:
            return True
        if size > MAX_TEXT_READ_BYTES:
            return True
        return False

    def index_python_modules(self, files: list[Path]) -> None:
        for path in files:
            if path.suffix != ".py":
                continue
            rel = self.rel_path(path)
            parts = path.relative_to(self.root).with_suffix("").parts
            if len(parts) >= 3 and parts[0] == "backend" and parts[1] == "app":
                module = ".".join(("app", *parts[2:]))
                self.module_to_file[module] = rel
            if len(parts) >= 3 and parts[0] == "tools" and parts[1] == "graphify" and parts[2] == "graphify":
                module = ".".join(("graphify", *parts[3:]))
                self.module_to_file[module] = rel
            self.module_to_file[".".join(parts)] = rel
            if parts[-1] == "__init__":
                self.module_to_file[".".join(parts[:-1])] = rel

    def load_package_dependencies(self, files: list[Path]) -> None:
        for path in files:
            if path.name != "package.json":
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            for key in ("dependencies", "devDependencies"):
                deps = data.get(key) or {}
                if isinstance(deps, dict):
                    self.package_json_dependencies.update(deps)

    def analyze_file(self, path: Path) -> FileInfo:
        rel = self.rel_path(path)
        ext = path.suffix.lower()
        size = path.stat().st_size
        category = self.categorize_file(rel, path.name)
        purpose = self.infer_file_purpose(rel, category)
        info = FileInfo(path=path, rel=rel, size=size, ext=ext, category=category, purpose=purpose)

        if self.is_binary(path):
            info.purpose = "Static asset referenced by the application."
            info.category = "asset"
            return info

        try:
            info.text = path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            info.parse_error = f"read failed: {exc}"
            return info

        info.loc = len(info.text.splitlines())
        if ext == ".py":
            self.analyze_python(info)
        elif ext in JS_EXTENSIONS:
            self.analyze_javascript(info)
        elif path.name in {"Dockerfile", "Jenkinsfile"} or path.name.startswith("Dockerfile"):
            info.imports = []
        else:
            info.complexity = self.estimate_text_complexity(info.text)

        info.risk_score = self.score_file_risk(info)
        return info

    def analyze_python(self, info: FileInfo) -> None:
        try:
            tree = ast.parse(info.text)
        except SyntaxError as exc:
            info.parse_error = f"python syntax error: {exc.msg} line {exc.lineno}"
            info.complexity = self.estimate_text_complexity(info.text)
            return

        doc = ast.get_docstring(tree)
        if doc:
            info.purpose = first_sentence(doc)

        current_module = self.module_name_for_file(info.rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    info.imports.append({"module": alias.name, "name": alias.asname or alias.name, "line": node.lineno})
            elif isinstance(node, ast.ImportFrom):
                module = self.resolve_python_import_from(current_module, node.module, node.level)
                for alias in node.names:
                    full_name = f"{module}.{alias.name}" if module else alias.name
                    info.imports.append({
                        "module": module or alias.name,
                        "name": alias.name,
                        "full_name": full_name,
                        "line": node.lineno,
                    })

        parent: dict[ast.AST, ast.AST] = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parent[child] = node

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                class_info = {
                    "name": node.name,
                    "line": node.lineno,
                    "bases": [self.expr_name(base) for base in node.bases],
                    "methods": [
                        child.name
                        for child in node.body
                        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                    ],
                }
                table_name = self.class_tablename(node)
                if table_name:
                    class_info["table"] = table_name
                info.classes.append(class_info)
                if self.is_db_model_class(node):
                    info.db_models.append(class_info)
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        info.functions.append({
                            "name": f"{node.name}.{child.name}",
                            "line": child.lineno,
                            "async": isinstance(child, ast.AsyncFunctionDef),
                            "method": True,
                            "class": node.name,
                            "args": [arg.arg for arg in child.args.args],
                        })
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_info = {
                    "name": node.name,
                    "line": node.lineno,
                    "async": isinstance(node, ast.AsyncFunctionDef),
                    "method": False,
                    "args": [arg.arg for arg in node.args.args],
                }
                route = self.route_from_decorators(node.decorator_list, node.name, node.lineno)
                if route:
                    info.routes.append(route)
                    func_info["route"] = f"{route['method']} {route['path']}"
                info.functions.append(func_info)

        info.complexity = self.python_complexity(tree)

    def analyze_javascript(self, info: FileInfo) -> None:
        text = strip_js_comments(info.text)
        for match in re.finditer(r"import\s+(?:[^'\";]+?\s+from\s+)?['\"]([^'\"]+)['\"]", text):
            info.imports.append({"module": match.group(1), "line": line_for_index(text, match.start())})
        for match in re.finditer(r"require\(\s*['\"]([^'\"]+)['\"]\s*\)", text):
            info.imports.append({"module": match.group(1), "line": line_for_index(text, match.start())})

        names: dict[str, dict[str, Any]] = {}
        for pattern in (
            r"(?:export\s+default\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(",
            r"(?:export\s+)?const\s+([A-Za-z_$][\w$]*)\s*=\s*(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>",
            r"(?:export\s+)?const\s+([A-Za-z_$][\w$]*)\s*=\s*function\s*\(",
        ):
            for match in re.finditer(pattern, text):
                name = match.group(1)
                names[name] = {
                    "name": name,
                    "line": line_for_index(text, match.start()),
                    "async": bool(re.search(r"\basync\b", text[max(0, match.start() - 20):match.start()])),
                }

        for match in re.finditer(r"class\s+([A-Za-z_$][\w$]*)", text):
            info.classes.append({"name": match.group(1), "line": line_for_index(text, match.start()), "bases": []})

        for item in sorted(names.values(), key=lambda value: value["line"]):
            info.functions.append(item)
            if is_component_name(item["name"]) or looks_like_react_file(info.rel):
                info.components.append(item)

        for match in re.finditer(r"<Route\b[^>]*\bpath\s*=\s*[\"']([^\"']+)[\"']", text):
            info.routes.append({
                "method": "UI",
                "path": match.group(1),
                "name": "React Route",
                "line": line_for_index(text, match.start()),
                "kind": "frontend_route",
            })

        for match in re.finditer(r"['\"]((?:/api|/ai|/ws)[^'\"\s)]*)['\"]", text):
            value = match.group(1)
            if "{" not in value and len(value) < 140:
                info.api_calls.append(value)

        info.complexity = self.javascript_complexity(text)

    def resolve_dependencies(self) -> None:
        for info in self.file_infos.values():
            file_id = file_node_id(info.rel)
            deps: set[str] = set()
            external: set[str] = set()
            for imp in info.imports:
                module = str(imp.get("module") or "")
                target = None
                if info.ext == ".py":
                    target = self.resolve_python_import(info.rel, imp)
                elif info.ext in JS_EXTENSIONS:
                    target = self.resolve_js_import(info.path, module)
                if target and target in self.file_infos:
                    deps.add(target)
                    self.add_link(file_id, file_node_id(target), "imports", 2)
                elif module:
                    external.add(external_package_name(module))
            info.dependencies = sorted(deps)
            for pkg in sorted(external):
                if not pkg or pkg.startswith("."):
                    continue
                self.add_link(file_id, external_node_id(pkg), "external_import", 0.5)

    def add_folder_links(self) -> None:
        for folder_id in sorted(self.folder_ids):
            rel = folder_id.removeprefix("folder:")
            if rel == ".":
                continue
            parent = str(Path(rel).parent)
            if parent == "":
                parent = "."
            self.add_link(folder_node_id(parent), folder_id, "contains", 0.2)
        for info in self.file_infos.values():
            parent = str(Path(info.rel).parent)
            if parent == "":
                parent = "."
            self.add_link(folder_node_id(parent), file_node_id(info.rel), "contains", 0.5)

    def add_symbol_nodes(self) -> None:
        for info in self.file_infos.values():
            source_id = file_node_id(info.rel)
            for route in info.routes:
                route_id = route_node_id(route["method"], route["path"], info.rel, route.get("name", "route"))
                self.route_index[normalize_route_path(route["path"])] = route_id
                self.add_node({
                    "id": route_id,
                    "label": f"{route['method']} {route['path']}",
                    "kind": "api_route" if route.get("kind") != "frontend_route" else "frontend_route",
                    "category": "api",
                    "path": info.rel,
                    "line": route.get("line"),
                    "method": route["method"],
                    "routePath": route["path"],
                    "purpose": f"Route handled by {route.get('name', 'unknown')}.",
                    "importantFunctions": [route.get("name", "unknown")],
                    "importantClasses": [],
                    "dependencies": info.dependencies,
                    "riskScore": info.risk_score,
                    "complexity": info.complexity,
                    "color": NODE_COLORS["api"],
                    "val": 5,
                })
                self.add_link(source_id, route_id, "defines_route", 2)

            for model in info.db_models:
                model_id = symbol_node_id("model", info.rel, model["name"])
                self.add_node({
                    "id": model_id,
                    "label": model["name"],
                    "kind": "db_model",
                    "category": "database",
                    "path": info.rel,
                    "line": model.get("line"),
                    "table": model.get("table"),
                    "purpose": f"SQLAlchemy model for table {model.get('table') or model['name']}.",
                    "importantFunctions": model.get("methods", []),
                    "importantClasses": [model["name"]],
                    "dependencies": info.dependencies,
                    "riskScore": info.risk_score,
                    "complexity": info.complexity,
                    "color": NODE_COLORS["database"],
                    "val": 5,
                })
                self.add_link(source_id, model_id, "defines_model", 2)

            for cls in info.classes:
                if any(cls["name"] == model["name"] for model in info.db_models):
                    continue
                class_category = "class"
                if info.category in {"service", "ai", "test"}:
                    class_category = info.category
                class_id = symbol_node_id("class", info.rel, cls["name"])
                self.add_node({
                    "id": class_id,
                    "label": cls["name"],
                    "kind": "class",
                    "category": class_category,
                    "path": info.rel,
                    "line": cls.get("line"),
                    "purpose": f"Class defined in {info.rel}.",
                    "importantFunctions": cls.get("methods", [])[:12],
                    "importantClasses": [cls["name"]],
                    "dependencies": info.dependencies,
                    "riskScore": max(1, int(info.risk_score * 0.8)),
                    "complexity": info.complexity,
                    "color": NODE_COLORS.get(class_category, NODE_COLORS["class"]),
                    "val": 3,
                })
                self.add_link(source_id, class_id, "defines_class", 1)

            for func in info.functions:
                if func.get("route"):
                    continue
                if info.category == "test":
                    # Test files remain visible and list their important
                    # functions on click. Omitting per-test function nodes
                    # keeps the review graph responsive.
                    continue
                if "." in func["name"] and not func["name"].startswith("_"):
                    # Class nodes carry method names; keeping only module-level
                    # functions keeps the graph responsive.
                    continue
                kind = "function"
                category = "function"
                if info.category == "service":
                    kind = "service_function"
                    category = "service"
                elif info.category == "ai":
                    kind = "ai_function"
                    category = "ai"
                elif info.category == "test":
                    kind = "test_function"
                    category = "test"
                func_id = symbol_node_id("function", info.rel, func["name"])
                self.add_node({
                    "id": func_id,
                    "label": f"{func['name']}()",
                    "kind": kind,
                    "category": category,
                    "path": info.rel,
                    "line": func.get("line"),
                    "purpose": f"Function defined in {info.rel}.",
                    "importantFunctions": [func["name"]],
                    "importantClasses": [],
                    "dependencies": info.dependencies,
                    "riskScore": max(1, int(info.risk_score * 0.7)),
                    "complexity": max(1, int(info.complexity * 0.7)),
                    "color": NODE_COLORS.get(category, NODE_COLORS["function"]),
                    "val": 2,
                })
                self.add_link(source_id, func_id, "defines_function", 0.8)

            for component in info.components:
                comp_id = symbol_node_id("component", info.rel, component["name"])
                self.add_node({
                    "id": comp_id,
                    "label": component["name"],
                    "kind": "frontend_component",
                    "category": "frontend",
                    "path": info.rel,
                    "line": component.get("line"),
                    "purpose": f"React component or view exported from {info.rel}.",
                    "importantFunctions": [component["name"]],
                    "importantClasses": [],
                    "dependencies": info.dependencies,
                    "riskScore": max(1, int(info.risk_score * 0.8)),
                    "complexity": info.complexity,
                    "color": NODE_COLORS["frontend"],
                    "val": 4,
                })
                self.add_link(source_id, comp_id, "defines_component", 1.5)

    def add_external_dependency_nodes(self) -> None:
        external_links = [edge for edge in self.links.values() if edge["type"] == "external_import"]
        counts = Counter(edge["target"] for edge in external_links)
        for node_id, count in counts.items():
            package = node_id.removeprefix("external:")
            self.add_node({
                "id": node_id,
                "label": package,
                "kind": "external_dependency",
                "category": "external",
                "path": None,
                "purpose": "External package imported by project code.",
                "importantFunctions": [],
                "importantClasses": [],
                "dependencies": [],
                "riskScore": min(100, 5 + count * 2),
                "complexity": count,
                "color": NODE_COLORS["external"],
                "val": min(8, 1 + count),
                "packageListed": package in self.package_json_dependencies,
            })

    def add_route_cross_links(self) -> None:
        route_paths = {normalize_route_path(path): route_id for path, route_id in self.route_index.items()}
        for info in self.file_infos.values():
            if not info.api_calls:
                continue
            source_id = file_node_id(info.rel)
            for call in sorted(set(info.api_calls)):
                normalized_call = normalize_route_path(call)
                target_id = None
                for route_path, route_id in route_paths.items():
                    if route_path and route_matches(normalized_call, route_path):
                        target_id = route_id
                        break
                if target_id:
                    self.add_link(source_id, target_id, "calls_api", 2.5)

    def annotate_connected_dependencies(self) -> None:
        adjacency: dict[str, set[str]] = defaultdict(set)
        for edge in self.links.values():
            adjacency[edge["source"]].add(edge["target"])
            adjacency[edge["target"]].add(edge["source"])
        for node_id, node in self.nodes.items():
            deps = []
            for neighbor_id in sorted(adjacency.get(node_id, set()))[:40]:
                neighbor = self.nodes.get(neighbor_id)
                if neighbor:
                    deps.append(neighbor.get("label") or neighbor_id)
            node["connectedDependencies"] = deps
            node["degree"] = len(adjacency.get(node_id, set()))

    def add_folder(self, rel: Path | str) -> str:
        rel_str = normalize_rel_path(str(rel))
        if rel_str == "":
            rel_str = "."
        node_id = folder_node_id(rel_str)
        if node_id in self.nodes:
            return node_id
        self.folder_ids.add(node_id)
        self.add_node({
            "id": node_id,
            "label": self.root.name if rel_str == "." else Path(rel_str).name,
            "kind": "folder",
            "category": "folder",
            "path": rel_str,
            "purpose": "Repository folder.",
            "importantFunctions": [],
            "importantClasses": [],
            "dependencies": [],
            "riskScore": 0,
            "complexity": 0,
            "color": NODE_COLORS["folder"],
            "val": 2 if rel_str != "." else 8,
        })
        return node_id

    def add_file_node(self, info: FileInfo) -> None:
        important_functions = [f["name"] for f in info.functions if not f["name"].startswith("_")][:16]
        important_classes = [c["name"] for c in info.classes][:16]
        node = {
            "id": file_node_id(info.rel),
            "label": Path(info.rel).name,
            "kind": "file",
            "category": info.category,
            "path": info.rel,
            "purpose": info.purpose,
            "importantFunctions": important_functions,
            "importantClasses": important_classes,
            "routes": [f"{r['method']} {r['path']}" for r in info.routes],
            "models": [m["name"] for m in info.db_models],
            "imports": sorted({str(imp.get("module") or "") for imp in info.imports if imp.get("module")})[:80],
            "dependencies": info.dependencies,
            "riskScore": info.risk_score,
            "riskLevel": risk_level(info.risk_score),
            "complexity": info.complexity,
            "loc": info.loc,
            "sizeBytes": info.size,
            "parseError": info.parse_error,
            "color": NODE_COLORS.get(info.category, NODE_COLORS["other"]),
            "val": file_node_value(info),
        }
        self.add_node(node)

    def add_node(self, node: dict[str, Any]) -> None:
        self.nodes[node["id"]] = node

    def add_link(self, source: str, target: str, link_type: str, value: float = 1.0) -> None:
        if source == target:
            return
        key = (source, target, link_type)
        if key in self.links:
            self.links[key]["value"] = max(self.links[key]["value"], value)
            return
        self.links[key] = {
            "source": source,
            "target": target,
            "type": link_type,
            "value": value,
        }

    def build_metadata(self) -> dict[str, Any]:
        categories = Counter(node.get("category", "other") for node in self.nodes.values())
        links = Counter(edge.get("type", "link") for edge in self.links.values())
        routes = [
            node
            for node in self.nodes.values()
            if node.get("kind") in {"api_route", "frontend_route"}
        ]
        models = [node for node in self.nodes.values() if node.get("kind") == "db_model"]
        top_risk = sorted(
            [node for node in self.nodes.values() if node.get("kind") == "file"],
            key=lambda node: (node.get("riskScore", 0), node.get("degree", 0)),
            reverse=True,
        )[:12]
        return {
            "repo": self.root.name,
            "generatedAt": datetime.now().isoformat(timespec="seconds"),
            "root": str(self.root),
            "scanner": "scripts/codebase_visualizer.py",
            "nodeCount": len(self.nodes),
            "linkCount": len(self.links),
            "fileCount": len(self.file_infos),
            "categoryCounts": dict(sorted(categories.items())),
            "linkTypeCounts": dict(sorted(links.items())),
            "routeCount": len(routes),
            "modelCount": len(models),
            "topRiskFiles": [
                {
                    "path": node.get("path"),
                    "riskScore": node.get("riskScore"),
                    "complexity": node.get("complexity"),
                    "loc": node.get("loc"),
                    "purpose": node.get("purpose"),
                }
                for node in top_risk
            ],
            "exclusions": {
                "directories": sorted(EXCLUDED_DIRS),
                "generatedPatterns": sorted(GENERATED_FILE_PATTERNS),
                "largeOutputLimitsBytes": LARGE_OUTPUT_LIMITS,
            },
        }

    def write_outputs(self, graph: dict[str, Any]) -> None:
        self.output_graph.parent.mkdir(parents=True, exist_ok=True)
        self.output_html.parent.mkdir(parents=True, exist_ok=True)
        self.output_summary.parent.mkdir(parents=True, exist_ok=True)
        self.output_graph.write_text(json.dumps(graph, indent=2, sort_keys=True), encoding="utf-8")
        self.output_html.write_text(render_html(graph), encoding="utf-8")
        self.output_summary.write_text(render_summary(graph), encoding="utf-8")

    def rel_path(self, path: Path) -> str:
        try:
            return normalize_rel_path(str(path.resolve().relative_to(self.root)))
        except ValueError:
            return normalize_rel_path(str(path))

    def module_name_for_file(self, rel: str) -> str | None:
        for module, mapped_rel in self.module_to_file.items():
            if mapped_rel == rel:
                return module
        return None

    def resolve_python_import_from(self, current_module: str | None, module: str | None, level: int) -> str:
        if level <= 0:
            return module or ""
        if not current_module:
            return module or ""
        parts = current_module.split(".")
        base_parts = parts[:-level]
        if module:
            base_parts.extend(module.split("."))
        return ".".join(part for part in base_parts if part)

    def resolve_python_import(self, rel: str, imp: dict[str, Any]) -> str | None:
        module = str(imp.get("module") or "")
        full_name = str(imp.get("full_name") or "")
        name = str(imp.get("name") or "")
        candidates = [full_name, f"{module}.{name}" if module and name else "", module]
        for candidate in candidates:
            if not candidate:
                continue
            target = self.find_module_file(candidate)
            if target and target != rel:
                return target
        return None

    def find_module_file(self, module: str) -> str | None:
        parts = module.split(".")
        for end in range(len(parts), 0, -1):
            candidate = ".".join(parts[:end])
            if candidate in self.module_to_file:
                return self.module_to_file[candidate]
        return None

    def resolve_js_import(self, importer: Path, module: str) -> str | None:
        if module.startswith("@/"):
            candidate = self.root / "frontend" / "src" / module[2:]
        elif module.startswith("."):
            candidate = importer.parent / module
        else:
            return None
        for path in js_candidates(candidate):
            if path.exists() and path.is_file():
                rel = self.rel_path(path)
                if rel in self.file_infos:
                    return rel
        return None

    def route_from_decorators(self, decorators: list[ast.expr], function_name: str, line: int) -> dict[str, Any] | None:
        for decorator in decorators:
            if not isinstance(decorator, ast.Call):
                continue
            target = decorator.func
            method = None
            if isinstance(target, ast.Attribute):
                method = target.attr.upper()
            if method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "WEBSOCKET"}:
                continue
            path_value = None
            if decorator.args:
                path_value = literal_string(decorator.args[0])
            for keyword in decorator.keywords:
                if keyword.arg == "path":
                    path_value = literal_string(keyword.value)
            if path_value:
                return {
                    "method": "WS" if method == "WEBSOCKET" else method,
                    "path": path_value,
                    "name": function_name,
                    "line": line,
                    "kind": "api_route",
                }
        return None

    def class_tablename(self, node: ast.ClassDef) -> str | None:
        for item in node.body:
            if isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id == "__tablename__":
                        return literal_string(item.value)
        return None

    def is_db_model_class(self, node: ast.ClassDef) -> bool:
        bases = {self.expr_name(base) for base in node.bases}
        return "Base" in bases or bool(self.class_tablename(node))

    def expr_name(self, expr: ast.AST) -> str:
        if isinstance(expr, ast.Name):
            return expr.id
        if isinstance(expr, ast.Attribute):
            parent = self.expr_name(expr.value)
            return f"{parent}.{expr.attr}" if parent else expr.attr
        if isinstance(expr, ast.Subscript):
            return self.expr_name(expr.value)
        return ""

    def python_complexity(self, tree: ast.AST) -> int:
        branch_nodes = (
            ast.If,
            ast.For,
            ast.AsyncFor,
            ast.While,
            ast.Try,
            ast.ExceptHandler,
            ast.With,
            ast.AsyncWith,
            ast.BoolOp,
            ast.IfExp,
            ast.Match if hasattr(ast, "Match") else ast.If,
        )
        return sum(1 for node in ast.walk(tree) if isinstance(node, branch_nodes))

    def javascript_complexity(self, text: str) -> int:
        return len(re.findall(r"\b(if|for|while|switch|case|catch|try)\b|&&|\|\||\?", text))

    def estimate_text_complexity(self, text: str) -> int:
        return len(re.findall(r"\b(if|for|while|switch|case|catch|try|TODO|FIXME)\b", text))

    def score_file_risk(self, info: FileInfo) -> int:
        score = 0
        score += min(30, info.loc // 80)
        score += min(25, info.complexity * 2)
        score += min(12, len(info.imports))
        score += min(15, len(info.routes) * 3)
        score += min(12, len(info.db_models) * 4)
        score += min(8, len(info.functions) // 4)
        if info.parse_error:
            score += 10
        lowered = info.text.lower()
        for word, weight in {
            "subprocess": 6,
            "shell=true": 10,
            "exec(": 8,
            "eval(": 8,
            "password": 4,
            "secret": 4,
            "token": 3,
            "todo": 2,
            "fixme": 4,
            "http://": 2,
            "cors": 2,
            "websocket": 3,
        }.items():
            if word in lowered:
                score += weight
        if info.category in {"api", "database", "service", "ai"}:
            score += 6
        if info.category == "test":
            score = max(1, score - 12)
        return max(0, min(100, score))

    def categorize_file(self, rel: str, name: str) -> str:
        parts = rel.split("/")
        lower = rel.lower()
        if is_config_file(rel, name):
            return "config"
        if "/tests/" in f"/{lower}" or name.startswith("test_") or name.endswith(".test.js") or name.endswith(".spec.js"):
            return "test"
        if lower.startswith("backend/app/models/") or "/models/" in lower:
            return "database"
        if lower.startswith("backend/app/services/") or lower.endswith("_service.py") or "/services/" in lower:
            return "service"
        if lower.startswith("backend/app/ai/") or lower.startswith("backend/app/agent/") or "/agent/" in lower or "/ai/" in lower:
            return "ai"
        if lower.startswith("frontend/"):
            return "frontend"
        if lower.startswith("backend/"):
            return "backend"
        if Path(rel).suffix.lower() in {".md", ".txt"}:
            return "docs"
        if Path(rel).suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"}:
            return "asset"
        if parts and parts[0] in {"scanner", "runner"}:
            return "service"
        return "other"

    def infer_file_purpose(self, rel: str, category: str) -> str:
        name = Path(rel).name
        lower = rel.lower()
        if name == "main.py" and lower.startswith("backend/app/"):
            return "FastAPI application entrypoint, middleware, WebSocket handlers, API endpoints, and AI endpoints."
        if name == "database.py":
            return "Database engine, session factory, declarative base, and schema initialization."
        if category == "database":
            return "Database model or schema definition used by persistence and API responses."
        if category == "service":
            return "Backend service module containing workflow and integration logic."
        if category == "ai":
            return "AI, agent, research, scoring, or orchestration module."
        if category == "frontend":
            if "/components/" in lower:
                return "React UI component used by the frontend."
            if "/views/" in lower:
                return "React route/view for a frontend page."
            if "/api/" in lower:
                return "Frontend API client or endpoint configuration."
            return "React frontend source file."
        if category == "test":
            return "Automated test coverage for project behavior."
        if category == "config":
            return "Configuration, infrastructure, build, or deployment file."
        if category == "docs":
            return "Project documentation."
        if category == "asset":
            return "Static asset referenced by frontend or documentation."
        if lower.startswith("tools/graphify/"):
            return "Graphify project tool code checked into this repository."
        return "Project source file."

    def is_binary(self, path: Path) -> bool:
        try:
            sample = path.read_bytes()[:2048]
        except Exception:
            return False
        return b"\0" in sample


def normalize_rel_path(value: str) -> str:
    normalized = value.replace("\\", "/").strip("/")
    return normalized or "."


def folder_node_id(rel: str) -> str:
    return f"folder:{normalize_rel_path(rel)}"


def file_node_id(rel: str) -> str:
    return f"file:{normalize_rel_path(rel)}"


def symbol_node_id(kind: str, rel: str, name: str) -> str:
    safe_name = re.sub(r"\s+", " ", name).strip()
    return f"{kind}:{normalize_rel_path(rel)}:{safe_name}"


def route_node_id(method: str, route_path: str, rel: str, name: str) -> str:
    return f"route:{method}:{route_path}:{normalize_rel_path(rel)}:{name}"


def external_node_id(package: str) -> str:
    return f"external:{package}"


def file_node_value(info: FileInfo) -> float:
    return min(10, 2 + len(info.routes) * 1.5 + len(info.db_models) * 1.2 + info.risk_score / 25)


def is_config_file(rel: str, name: str) -> bool:
    lower = rel.lower()
    config_names = {
        "dockerfile",
        "jenkinsfile",
        "package.json",
        "requirements.txt",
        "pyproject.toml",
        "pytest.ini",
        "prometheus.yml",
        "sonar-project.properties",
        ".env.example",
    }
    if name.lower() in config_names or name.startswith("Dockerfile"):
        return True
    if "docker-compose" in lower:
        return True
    return Path(rel).suffix.lower() in {".toml", ".ini", ".cfg", ".properties"} and "docs/" not in lower


def is_component_name(name: str) -> bool:
    return bool(name) and name[0].isupper()


def looks_like_react_file(rel: str) -> bool:
    lower = rel.lower()
    return lower.startswith("frontend/src/") and (
        "/components/" in lower or "/views/" in lower or "/layouts/" in lower or lower.endswith("app.js")
    )


def strip_js_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"//.*", "", text)


def line_for_index(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def literal_string(node: ast.AST) -> str | None:
    try:
        value = ast.literal_eval(node)
    except Exception:
        return None
    return value if isinstance(value, str) else None


def first_sentence(doc: str) -> str:
    clean = " ".join(doc.strip().split())
    match = re.match(r"(.+?[.!?])(?:\s|$)", clean)
    return (match.group(1) if match else clean[:180]).strip()


def external_package_name(module: str) -> str:
    if module.startswith("@"):
        parts = module.split("/")
        return "/".join(parts[:2]) if len(parts) >= 2 else module
    return module.split(".")[0].split("/")[0]


def js_candidates(base: Path) -> list[Path]:
    if base.suffix:
        return [base]
    candidates = [base.with_suffix(ext) for ext in JS_EXTENSIONS]
    candidates.extend([base / f"index{ext}" for ext in JS_EXTENSIONS])
    candidates.extend([base.with_suffix(".json"), base.with_suffix(".css")])
    return candidates


def normalize_route_path(path: str) -> str:
    clean = re.sub(r"\?.*$", "", path)
    clean = re.sub(r"\{[^}]+\}", "{}", clean)
    clean = re.sub(r":[A-Za-z_][\w]*", "{}", clean)
    return clean.rstrip("/") or "/"


def route_matches(call_path: str, route_path: str) -> bool:
    if call_path == route_path:
        return True
    pattern = "^" + re.escape(route_path).replace(re.escape("{}"), "[^/]+") + "(?:/|$)"
    return bool(re.match(pattern, call_path))


def risk_level(score: int) -> str:
    if score >= 70:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def render_html(graph: dict[str, Any]) -> str:
    graph_json = json.dumps(graph, separators=(",", ":"))
    safe_graph_json = (
        graph_json
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    legend = "\n".join(
        f'<label><input type="checkbox" value="{html.escape(key)}" checked> '
        f'<span class="swatch" style="background:{color}"></span>{html.escape(key)}</label>'
        for key, color in NODE_COLORS.items()
        if key not in {"other"}
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Codebase 3D Graph</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: #0b1020;
      --panel: #111827;
      --panel2: #172033;
      --text: #e5e7eb;
      --muted: #9ca3af;
      --border: #263248;
      --accent: #38bdf8;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      overflow: hidden;
      background: var(--bg);
      color: var(--text);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    #graph {{ position: fixed; inset: 0 380px 0 0; }}
    aside {{
      position: fixed;
      right: 0;
      top: 0;
      bottom: 0;
      width: 380px;
      background: var(--panel);
      border-left: 1px solid var(--border);
      overflow: auto;
      padding: 16px;
    }}
    h1, h2, h3 {{ margin: 0; letter-spacing: 0; }}
    h1 {{ font-size: 18px; line-height: 1.3; }}
    h2 {{ margin-top: 16px; font-size: 13px; color: var(--muted); text-transform: uppercase; }}
    h3 {{ font-size: 15px; margin: 10px 0 4px; }}
    p {{ color: var(--muted); line-height: 1.45; }}
    .toolbar {{
      position: fixed;
      left: 12px;
      top: 12px;
      width: min(560px, calc(100vw - 420px));
      background: rgba(17, 24, 39, 0.9);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px;
      backdrop-filter: blur(8px);
      z-index: 5;
    }}
    .toolbar-row {{ display: flex; gap: 8px; align-items: center; }}
    input[type="search"], input[type="range"] {{
      width: 100%;
      background: var(--panel2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px;
      outline: none;
    }}
    button {{
      background: var(--panel2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px 10px;
      cursor: pointer;
      white-space: nowrap;
    }}
    button:hover {{ border-color: var(--accent); }}
    .legend {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 6px 10px;
      margin-top: 10px;
      font-size: 12px;
      color: var(--muted);
    }}
    .legend label {{ display: flex; align-items: center; gap: 5px; min-width: 0; }}
    .swatch {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; flex: 0 0 auto; }}
    .stats {{
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      margin: 12px 0;
    }}
    .stat {{
      background: var(--panel2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px;
    }}
    .stat strong {{ display: block; font-size: 18px; }}
    .stat span {{ color: var(--muted); font-size: 11px; }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      margin: 3px 4px 3px 0;
      padding: 3px 6px;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: var(--panel2);
      color: var(--text);
      font-size: 12px;
      max-width: 100%;
      overflow-wrap: anywhere;
    }}
    .path {{
      word-break: break-word;
      color: #bfdbfe;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
    }}
    .detail-list {{
      padding: 0;
      margin: 6px 0 0;
      list-style: none;
    }}
    .detail-list li {{
      padding: 4px 0;
      border-bottom: 1px solid rgba(38, 50, 72, 0.6);
      color: var(--muted);
      overflow-wrap: anywhere;
    }}
    .riskbar {{
      height: 8px;
      border-radius: 999px;
      background: #253042;
      overflow: hidden;
      margin-top: 6px;
    }}
    .riskbar span {{
      display: block;
      height: 100%;
      background: linear-gradient(90deg, #22c55e, #f59e0b, #ef4444);
    }}
    .small {{ font-size: 12px; color: var(--muted); }}
    @media (max-width: 900px) {{
      #graph {{ inset: 0 0 42vh 0; }}
      aside {{ top: 58vh; left: 0; width: 100%; border-left: 0; border-top: 1px solid var(--border); }}
      .toolbar {{ width: calc(100vw - 24px); }}
      .legend {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    }}
  </style>
</head>
<body>
  <div id="graph"></div>
  <div class="toolbar">
    <div class="toolbar-row">
      <input id="search" type="search" placeholder="Search paths, functions, routes, dependencies">
      <button id="reset">Reset</button>
      <button id="focusRisk">Risk</button>
    </div>
    <div class="legend" id="legend">{legend}</div>
  </div>
  <aside>
    <h1>Codebase 3D Graph</h1>
    <p class="small">Click any node for path, purpose, symbols, dependency links, and risk.</p>
    <div class="stats">
      <div class="stat"><strong id="nodeCount">0</strong><span>nodes</span></div>
      <div class="stat"><strong id="linkCount">0</strong><span>links</span></div>
      <div class="stat"><strong>{graph["metadata"]["fileCount"]}</strong><span>files</span></div>
    </div>
    <div id="details"></div>
  </aside>
  <script src="https://unpkg.com/three@0.160.0/build/three.min.js"></script>
  <script src="https://unpkg.com/3d-force-graph@1.73.3/dist/3d-force-graph.min.js"></script>
  <script id="graph-data" type="application/json">{safe_graph_json}</script>
  <script>
    const rawGraph = JSON.parse(document.getElementById('graph-data').textContent);
    const colorByCategory = {json.dumps(NODE_COLORS, separators=(",", ":"))};
    const graphEl = document.getElementById('graph');
    const detailsEl = document.getElementById('details');
    const nodeCountEl = document.getElementById('nodeCount');
    const linkCountEl = document.getElementById('linkCount');
    const searchEl = document.getElementById('search');
    const legendEl = document.getElementById('legend');
    let selectedCategories = new Set(Object.keys(colorByCategory));
    let selectedNodeId = null;

    function sourceId(link) {{
      return typeof link.source === 'object' ? link.source.id : link.source;
    }}
    function targetId(link) {{
      return typeof link.target === 'object' ? link.target.id : link.target;
    }}
    function escapeText(value) {{
      return String(value ?? '').replace(/[&<>"']/g, ch => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[ch]));
    }}
    function listItems(values, limit = 24) {{
      const items = (values || []).slice(0, limit);
      if (!items.length) return '<p class="small">None detected.</p>';
      return '<ul class="detail-list">' + items.map(v => '<li>' + escapeText(v) + '</li>').join('') + '</ul>';
    }}
    function nodeSearchText(node) {{
      return [
        node.label, node.path, node.kind, node.category, node.purpose,
        ...(node.importantFunctions || []), ...(node.importantClasses || []),
        ...(node.routes || []), ...(node.models || []), ...(node.imports || [])
      ].join(' ').toLowerCase();
    }}
    function filteredGraph() {{
      const query = searchEl.value.trim().toLowerCase();
      let nodes = rawGraph.nodes.filter(node => selectedCategories.has(node.category || 'other'));
      if (query) nodes = nodes.filter(node => nodeSearchText(node).includes(query));
      const ids = new Set(nodes.map(node => node.id));
      const links = rawGraph.links.filter(link => ids.has(sourceId(link)) && ids.has(targetId(link)));
      return {{ nodes, links }};
    }}
    const Graph = ForceGraph3D()(graphEl)
      .backgroundColor('#0b1020')
      .nodeLabel(node => `${{node.label}}<br>${{node.path || node.kind}}<br>risk ${{node.riskScore ?? 0}}`)
      .nodeColor(node => node.id === selectedNodeId ? '#ffffff' : (node.color || colorByCategory[node.category] || '#6b7280'))
      .nodeVal(node => node.val || 1)
      .linkColor(link => link.type === 'imports' ? 'rgba(96, 165, 250, 0.55)' : link.type === 'calls_api' ? 'rgba(251, 146, 60, 0.8)' : 'rgba(148, 163, 184, 0.22)')
      .linkWidth(link => Math.max(0.3, Math.min(2.8, link.value || 1)))
      .linkOpacity(0.55)
      .onNodeClick(node => {{
        selectedNodeId = node.id;
        showNode(node);
        const distance = 80;
        const distRatio = 1 + distance / Math.hypot(node.x || 1, node.y || 1, node.z || 1);
        Graph.cameraPosition(
          {{ x: (node.x || 1) * distRatio, y: (node.y || 1) * distRatio, z: (node.z || 1) * distRatio }},
          node,
          900
        );
        Graph.nodeColor(Graph.nodeColor());
      }});

    Graph.d3Force('charge').strength(-75);
    Graph.d3Force('link').distance(link => link.type === 'contains' ? 18 : 42);

    function applyFilters() {{
      const data = filteredGraph();
      Graph.graphData(data);
      nodeCountEl.textContent = data.nodes.length;
      linkCountEl.textContent = data.links.length;
    }}

    function showNode(node) {{
      const links = rawGraph.links.filter(link => sourceId(link) === node.id || targetId(link) === node.id);
      const linked = links.map(link => {{
        const other = sourceId(link) === node.id ? targetId(link) : sourceId(link);
        const otherNode = rawGraph.nodes.find(candidate => candidate.id === other);
        return `${{link.type}}: ${{otherNode ? otherNode.label : other}}`;
      }});
      const risk = Number(node.riskScore || 0);
      detailsEl.innerHTML = `
        <h2>Selected Node</h2>
        <h3>${{escapeText(node.label)}}</h3>
        <div class="pill"><span class="swatch" style="background:${{node.color || colorByCategory[node.category] || '#6b7280'}}"></span>${{escapeText(node.category || 'other')}}</div>
        <div class="pill">${{escapeText(node.kind || 'node')}}</div>
        ${{node.path ? `<p class="path">${{escapeText(node.path)}}${{node.line ? ':' + node.line : ''}}</p>` : ''}}
        <p>${{escapeText(node.purpose || 'No purpose inferred.')}}</p>
        <h2>Risk and Complexity</h2>
        <div class="pill">risk ${{risk}}/100</div>
        <div class="pill">complexity ${{escapeText(node.complexity ?? 0)}}</div>
        <div class="pill">degree ${{escapeText(node.degree ?? 0)}}</div>
        <div class="riskbar"><span style="width:${{Math.max(0, Math.min(100, risk))}}%"></span></div>
        <h2>Important Functions</h2>
        ${{listItems(node.importantFunctions)}}
        <h2>Important Classes or Models</h2>
        ${{listItems([...(node.importantClasses || []), ...(node.models || [])])}}
        <h2>Routes</h2>
        ${{listItems(node.routes)}}
        <h2>Imports</h2>
        ${{listItems(node.imports)}}
        <h2>Connected Dependencies</h2>
        ${{listItems(linked, 40)}}
      `;
    }}

    legendEl.addEventListener('change', () => {{
      selectedCategories = new Set([...legendEl.querySelectorAll('input:checked')].map(input => input.value));
      applyFilters();
    }});
    searchEl.addEventListener('input', applyFilters);
    document.getElementById('reset').addEventListener('click', () => {{
      searchEl.value = '';
      legendEl.querySelectorAll('input').forEach(input => input.checked = true);
      selectedCategories = new Set(Object.keys(colorByCategory));
      selectedNodeId = null;
      applyFilters();
    }});
    document.getElementById('focusRisk').addEventListener('click', () => {{
      const top = [...rawGraph.nodes].filter(node => node.kind === 'file').sort((a, b) => (b.riskScore || 0) - (a.riskScore || 0))[0];
      if (top) showNode(top);
    }});

    applyFilters();
    detailsEl.innerHTML = '<p>Select a node or search for a file, class, function, route, model, or package.</p>';
  </script>
</body>
</html>
"""


def render_summary(graph: dict[str, Any]) -> str:
    meta = graph["metadata"]
    nodes = graph["nodes"]
    links = graph["links"]
    categories = meta["categoryCounts"]
    routes = sorted(
        [node for node in nodes if node.get("kind") == "api_route"],
        key=lambda node: (node.get("routePath") or "", node.get("method") or ""),
    )
    models = sorted([node for node in nodes if node.get("kind") == "db_model"], key=lambda node: node.get("label", ""))
    top_files = meta["topRiskFiles"][:8]
    imported = Counter(link["target"] for link in links if link["type"] == "imports")
    hot_files = []
    node_by_id = {node["id"]: node for node in nodes}
    for node_id, count in imported.most_common(8):
        node = node_by_id.get(node_id)
        if node and node.get("path"):
            hot_files.append((node["path"], count))

    lines = [
        "# Codebase Architecture Summary",
        "",
        f"Generated by `scripts/codebase_visualizer.py` on {meta['generatedAt']}.",
        "",
        "## Scope",
        "",
        f"- Scanned `{meta['fileCount']}` repository files into `{meta['nodeCount']}` nodes and `{meta['linkCount']}` links.",
        f"- Output artifacts: `graph.json`, `codebase-visualization.html`, and this summary.",
        f"- Excluded dependency/build/generated directories, logs, generated graph files, and large JSON/HTML/XML outputs.",
        "",
        "## Architecture",
        "",
        "- `backend/app/main.py` is the FastAPI entrypoint. It owns middleware, scan lifecycle endpoints, WebSocket endpoints, AI endpoints, agent endpoints, health, and metrics.",
        "- `backend/app/services` contains workflow services for scans, agents, runners, terminal bridging, policies, and WebSocket fanout.",
        "- `backend/app/models` and `backend/app/database.py` define SQLAlchemy persistence for scans, findings, agent sessions, actions, jobs, artifacts, tool installs, and scope policies.",
        "- `backend/app/ai` and `backend/app/agent` contain LLM integration, vulnerability research, attack-chain detection, CVE lookup, fingerprinting, exploit checks, report generation, and risk scoring.",
        "- `frontend/src` is a React/Chakra UI app with admin layout routing, dashboard/views, scanner and agent screens, findings/reports screens, and VulnRadar-specific components.",
        "- `scanner`, `runner`, Docker Compose, Prometheus, Jenkins, and Sonar files provide execution and deployment infrastructure.",
        "- `tools/graphify` is a separate checked-in Python graph-analysis tool with its own tests and CLI modules.",
        "",
        "## Counts by Category",
        "",
    ]
    for category, count in sorted(categories.items()):
        lines.append(f"- `{category}`: {count}")

    lines.extend(["", "## API Routes", ""])
    for route in routes[:40]:
        lines.append(f"- `{route.get('method')} {route.get('routePath')}` in `{route.get('path')}`")
    if len(routes) > 40:
        lines.append(f"- ...and {len(routes) - 40} more routes.")

    lines.extend(["", "## Database Models", ""])
    for model in models:
        table = f" -> `{model.get('table')}`" if model.get("table") else ""
        lines.append(f"- `{model.get('label')}`{table} in `{model.get('path')}`")

    lines.extend(["", "## Highest Risk or Complexity Files", ""])
    for item in top_files:
        lines.append(
            f"- `{item['path']}`: risk `{item['riskScore']}`, complexity `{item['complexity']}`, LOC `{item['loc']}`"
        )

    lines.extend(["", "## Dependency Hubs", ""])
    for path, count in hot_files:
        lines.append(f"- `{path}` is imported by `{count}` internal files.")

    lines.extend([
        "",
        "## Review Notes",
        "",
        "- Start review at high-risk nodes, then follow `imports`, `calls_api`, `defines_route`, and `defines_model` links.",
        "- Use the HTML search box for endpoint paths, model names, service names, and external package names.",
        "- Risk scores are heuristic signals based on size, branching, imports, routes, models, parsing errors, and security-sensitive keywords.",
        "",
    ])
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a 3D codebase visualization.")
    parser.add_argument("--root", default=".", help="Repository root to scan.")
    parser.add_argument("--graph", default="graph.json", help="Output graph JSON path.")
    parser.add_argument("--html", default="codebase-visualization.html", help="Output interactive HTML path.")
    parser.add_argument("--summary", default="codebase-architecture.md", help="Output architecture summary path.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(args.root).resolve()
    builder = GraphBuilder(
        root=root,
        output_graph=(root / args.graph).resolve(),
        output_html=(root / args.html).resolve(),
        output_summary=(root / args.summary).resolve(),
    )
    graph = builder.build()
    builder.write_outputs(graph)
    meta = graph["metadata"]
    print(
        f"Wrote {builder.output_graph}, {builder.output_html}, {builder.output_summary} "
        f"({meta['nodeCount']} nodes, {meta['linkCount']} links, {meta['fileCount']} files)"
    )


if __name__ == "__main__":
    main()
