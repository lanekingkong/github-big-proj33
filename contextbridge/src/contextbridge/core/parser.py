"""Multi-language code parser using tree-sitter.

Parses source files into SymbolInfo objects with relationships.
Supports 20+ languages through tree-sitter grammars.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class SymbolKind(str, Enum):
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"
    INTERFACE = "interface"
    TYPE = "type"
    VARIABLE = "variable"
    CONSTANT = "constant"
    MODULE = "module"
    IMPORT = "import"
    ENUM = "enum"
    DECORATOR = "decorator"
    PROPERTY = "property"
    STRUCT = "struct"
    TRAIT = "trait"
    GENERIC = "generic"


class RelType(str, Enum):
    CALLS = "calls"
    IMPORTS = "imports"
    INHERITS = "inherits"
    IMPLEMENTS = "implements"
    COMPOSES = "composes"
    DECORATES = "decorates"
    REFERENCES = "references"
    OVERRIDES = "overrides"


@dataclass
class Relationship:
    target: str
    rel_type: RelType
    context: Optional[str] = None


@dataclass
class SymbolInfo:
    name: str
    kind: SymbolKind
    signature: Optional[str] = None
    start_line: int = 0
    end_line: int = 0
    docstring: Optional[str] = None
    decorators: list[str] = field(default_factory=list)
    visibility: str = "public"
    exported: bool = True
    relationships: list[Relationship] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def metadata_json(self) -> str:
        return json.dumps(self.metadata, ensure_ascii=False)


# Language extension map
EXTENSION_MAP: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".c": "c",
    ".h": "c",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".php": "php",
    ".rb": "ruby",
    ".swift": "swift",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".scala": "scala",
    ".lua": "lua",
    ".sql": "sql",
    ".sh": "bash",
    ".bash": "bash",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".toml": "toml",
    ".md": "markdown",
    ".css": "css",
    ".scss": "scss",
    ".html": "html",
    ".vue": "vue",
    ".svelte": "svelte",
}


class CodeParser:
    """Multi-language code parser using tree-sitter grammars.

    Lazy-loads language grammars on first use to minimize startup time.
    Falls back to regex-based parsing for languages without tree-sitter support.
    """

    def __init__(self):
        self._parsers: dict[str, object] = {}

    def supports(self, file_path: Path) -> bool:
        """Check if the file's language is supported."""
        ext = file_path.suffix.lower()
        return ext in EXTENSION_MAP

    def supported_extensions(self) -> list[str]:
        """Return all supported file extensions."""
        return list(EXTENSION_MAP.keys())

    def detect_language(self, file_path: Path) -> str:
        """Detect programming language from file extension."""
        ext = file_path.suffix.lower()
        return EXTENSION_MAP.get(ext, "unknown")

    def parse(self, file_path: Path) -> list[SymbolInfo]:
        """Parse a source file and extract symbols with relationships.

        Uses tree-sitter for precise AST parsing when the grammar is available;
        falls back to heuristic regex parsing otherwise.
        """
        language = self.detect_language(file_path)
        content = file_path.read_text(encoding="utf-8", errors="replace")

        try:
            return self._parse_with_treesitter(language, content, file_path)
        except Exception:
            return self._parse_heuristic(language, content, file_path)

    def _parse_with_treesitter(
        self, language: str, content: str, file_path: Path
    ) -> list[SymbolInfo]:
        """Parse using tree-sitter for precise AST analysis."""
        import tree_sitter

        if language not in self._parsers:
            try:
                grammar_module = __import__(
                    f"tree_sitter_{language.replace('-', '_')}",
                    fromlist=["language"],
                )
                ts_language = tree_sitter.Language(grammar_module.language())
            except (ImportError, AttributeError):
                raise RuntimeError(f"No tree-sitter grammar for {language}")

            self._parsers[language] = tree_sitter.Parser()
            self._parsers[language].set_language(ts_language)

        parser = self._parsers[language]
        tree = parser.parse(bytes(content, "utf-8"))
        root = tree.root_node

        symbols: list[SymbolInfo] = []
        self._walk_tree(root, content, symbols, language, set())
        return symbols

    def _walk_tree(
        self,
        node: object,
        content: str,
        symbols: list[SymbolInfo],
        language: str,
        seen_names: set,
    ) -> None:
        """Recursively walk the tree-sitter AST and extract symbols."""
        from tree_sitter import Node

        node_type = node.type if hasattr(node, "type") else ""

        # Python symbol extraction
        if language == "python":
            self._extract_python_symbol(node, content, symbols, seen_names)

        # JavaScript / TypeScript symbol extraction
        elif language in ("javascript", "typescript"):
            self._extract_js_ts_symbol(node, content, symbols, seen_names, language)

        # Go symbol extraction
        elif language == "go":
            self._extract_go_symbol(node, content, symbols, seen_names)

        # Java symbol extraction
        elif language == "java":
            self._extract_java_symbol(node, content, symbols, seen_names)

        # Rust symbol extraction
        elif language == "rust":
            self._extract_rust_symbol(node, content, symbols, seen_names)

        # Default: extract function/class declarations
        else:
            self._extract_generic_symbol(node, content, symbols, seen_names)

        # Recurse into children
        for child in node.children if hasattr(node, "children") else []:
            self._walk_tree(child, content, symbols, language, seen_names)

    def _extract_python_symbol(
        self, node, content: str, symbols: list[SymbolInfo], seen: set
    ) -> None:
        """Extract Python-specific symbols."""
        node_type = node.type if hasattr(node, "type") else ""

        if node_type == "function_definition":
            name_node = node.child_by_field_name("name")
            if name_node:
                name = self._get_text(name_node, content)
                if name not in seen:
                    seen.add(name)
                    decorators = self._extract_python_decorators(node, content)
                    symbols.append(SymbolInfo(
                        name=name,
                        kind=SymbolKind.FUNCTION,
                        signature=self._get_text(node, content).split(":")[0].split("\n")[0],
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        docstring=self._extract_python_docstring(node, content),
                        decorators=decorators,
                        exported=not name.startswith("_"),
                        visibility="private" if name.startswith("__") else "public",
                        relationships=self._extract_calls(node, content, name),
                    ))

        elif node_type == "class_definition":
            name_node = node.child_by_field_name("name")
            if name_node:
                name = self._get_text(name_node, content)
                if name not in seen:
                    seen.add(name)
                    bases = self._extract_python_bases(node, content)
                    symbols.append(SymbolInfo(
                        name=name,
                        kind=SymbolKind.CLASS,
                        signature=f"class {name}({', '.join(bases)})" if bases else f"class {name}",
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        docstring=self._extract_python_docstring(node, content),
                        decorators=self._extract_python_decorators(node, content),
                        relationships=[Relationship(base, RelType.INHERITS) for base in bases],
                    ))

    def _extract_js_ts_symbol(
        self, node, content: str, symbols: list[SymbolInfo], seen: set, language: str
    ) -> None:
        """Extract JavaScript/TypeScript symbols."""
        node_type = node.type if hasattr(node, "type") else ""
        name_node = node.child_by_field_name("name") if hasattr(node, "child_by_field_name") else None

        if node_type in ("function_declaration", "method_definition"):
            if name_node:
                name = self._get_text(name_node, content)
                if name not in seen:
                    seen.add(name)
                    symbols.append(SymbolInfo(
                        name=name, kind=SymbolKind.FUNCTION,
                        start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                        exported=not name.startswith("_"),
                    ))
        elif node_type == "class_declaration":
            if name_node:
                name = self._get_text(name_node, content)
                if name not in seen:
                    seen.add(name)
                    symbols.append(SymbolInfo(
                        name=name, kind=SymbolKind.CLASS,
                        start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                    ))
        elif language == "typescript" and node_type in ("interface_declaration", "type_alias_declaration"):
            if name_node:
                name = self._get_text(name_node, content)
                if name not in seen:
                    seen.add(name)
                    symbols.append(SymbolInfo(
                        name=name,
                        kind=SymbolKind.INTERFACE if node_type == "interface_declaration" else SymbolKind.TYPE,
                        start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                    ))

        # Extract import relationships
        if node_type == "import_statement":
            source_node = node.child_by_field_name("source") if hasattr(node, "child_by_field_name") else None
            if source_node:
                module = self._get_text(source_node, content).strip("\"'")
                # The import relationship will be attached to the file-level symbols

    def _extract_go_symbol(
        self, node, content: str, symbols: list[SymbolInfo], seen: set
    ) -> None:
        node_type = node.type if hasattr(node, "type") else ""
        name_node = node.child_by_field_name("name") if hasattr(node, "child_by_field_name") else None

        if node_type == "function_declaration" and name_node:
            name = self._get_text(name_node, content)
            if name not in seen:
                seen.add(name)
                symbols.append(SymbolInfo(
                    name=name, kind=SymbolKind.FUNCTION,
                    start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                    exported=name[0].isupper(),
                ))
        elif node_type == "type_declaration" and name_node:
            name = self._get_text(name_node, content)
            if name not in seen:
                seen.add(name)
                symbols.append(SymbolInfo(
                    name=name, kind=SymbolKind.TYPE,
                    start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                    exported=name[0].isupper(),
                ))

    def _extract_java_symbol(
        self, node, content: str, symbols: list[SymbolInfo], seen: set
    ) -> None:
        node_type = node.type if hasattr(node, "type") else ""
        name_node = node.child_by_field_name("name") if hasattr(node, "child_by_field_name") else None

        if node_type in ("class_declaration", "interface_declaration", "enum_declaration") and name_node:
            name = self._get_text(name_node, content)
            if name not in seen:
                seen.add(name)
                symbols.append(SymbolInfo(
                    name=name,
                    kind={
                        "class_declaration": SymbolKind.CLASS,
                        "interface_declaration": SymbolKind.INTERFACE,
                        "enum_declaration": SymbolKind.ENUM,
                    }.get(node_type, SymbolKind.CLASS),
                    start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                ))
        elif node_type == "method_declaration" and name_node:
            name = self._get_text(name_node, content)
            if name not in seen:
                seen.add(name)
                symbols.append(SymbolInfo(
                    name=name, kind=SymbolKind.METHOD,
                    start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                ))

    def _extract_rust_symbol(
        self, node, content: str, symbols: list[SymbolInfo], seen: set
    ) -> None:
        node_type = node.type if hasattr(node, "type") else ""
        name_node = node.child_by_field_name("name") if hasattr(node, "child_by_field_name") else None

        if node_type in ("function_item", "struct_item", "enum_item", "trait_item", "impl_item"):
            if name_node:
                name = self._get_text(name_node, content)
                if name not in seen:
                    seen.add(name)
                    kind_map = {
                        "function_item": SymbolKind.FUNCTION,
                        "struct_item": SymbolKind.STRUCT,
                        "enum_item": SymbolKind.ENUM,
                        "trait_item": SymbolKind.TRAIT,
                        "impl_item": SymbolKind.CLASS,
                    }
                    symbols.append(SymbolInfo(
                        name=name, kind=kind_map.get(node_type, SymbolKind.FUNCTION),
                        start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                        exported=name[0].is_uppercase() if name else False,
                    ))

    def _extract_generic_symbol(
        self, node, content: str, symbols: list[SymbolInfo], seen: set
    ) -> None:
        """Generic symbol extraction for unsupported languages."""
        node_type = node.type if hasattr(node, "type") else ""
        name_node = node.child_by_field_name("name") if hasattr(node, "child_by_field_name") else None

        if "function" in node_type.lower() and name_node:
            name = self._get_text(name_node, content)
            if name not in seen:
                seen.add(name)
                symbols.append(SymbolInfo(
                    name=name, kind=SymbolKind.FUNCTION,
                    start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                ))
        elif "class" in node_type.lower() and name_node:
            name = self._get_text(name_node, content)
            if name not in seen:
                seen.add(name)
                symbols.append(SymbolInfo(
                    name=name, kind=SymbolKind.CLASS,
                    start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                ))

    # ── Helper Methods ──────────────────────────────────────────────

    def _get_text(self, node, content: str) -> str:
        """Extract text from a tree-sitter node."""
        return content[node.start_byte : node.end_byte]

    def _extract_python_docstring(self, node, content: str) -> Optional[str]:
        """Extract docstring from a Python function/class definition."""
        body = node.child_by_field_name("body")
        if body and body.children:
            first = body.children[0]
            if hasattr(first, "type") and first.type == "expression_statement":
                expr_child = first.children[0] if first.children else None
                if expr_child and hasattr(expr_child, "type") and expr_child.type == "string":
                    return self._get_text(expr_child, content).strip("\"'")
        return None

    def _extract_python_decorators(self, node, content: str) -> list[str]:
        """Extract decorator names from a Python definition."""
        decs = []
        for child in node.children if hasattr(node, "children") else []:
            if hasattr(child, "type") and child.type == "decorator":
                dec_text = self._get_text(child, content).lstrip("@").strip()
                decs.append(dec_text)
        return decs

    def _extract_python_bases(self, node, content: str) -> list[str]:
        """Extract parent class names from a Python class definition."""
        bases = []
        arg_list = None
        for child in node.children if hasattr(node, "children") else []:
            if hasattr(child, "type") and child.type == "argument_list":
                arg_list = child
                break
        if arg_list:
            for child in arg_list.children:
                if hasattr(child, "type") and child.type == "identifier":
                    bases.append(self._get_text(child, content))
        return bases

    def _extract_calls(self, node, content: str, current_name: str) -> list[Relationship]:
        """Extract function calls from the body of a function/method."""
        rels = []
        body = node.child_by_field_name("body")

        def walk_calls(n):
            if hasattr(n, "type") and n.type == "call":
                func_node = n.child_by_field_name("function") if hasattr(n, "child_by_field_name") else None
                if func_node:
                    called = self._get_text(func_node, content)
                    if called != current_name:
                        rels.append(Relationship(target=called, rel_type=RelType.CALLS))
            for child in n.children if hasattr(n, "children") else []:
                walk_calls(child)

        if body:
            walk_calls(body)
        return rels

    def _parse_heuristic(
        self, language: str, content: str, file_path: Path
    ) -> list[SymbolInfo]:
        """Fallback regex-based parser for when tree-sitter is unavailable."""
        import re

        symbols: list[SymbolInfo] = []
        seen = set()

        if language == "python":
            func_pattern = re.compile(
                r'^\s*(?:async\s+)?def\s+(\w+)\s*\(', re.MULTILINE
            )
            class_pattern = re.compile(r'^\s*class\s+(\w+)\s*[(:]', re.MULTILINE)

            for match in func_pattern.finditer(content):
                name = match.group(1)
                if name not in seen:
                    seen.add(name)
                    line_no = content[:match.start()].count("\n") + 1
                    symbols.append(SymbolInfo(
                        name=name, kind=SymbolKind.FUNCTION, start_line=line_no,
                        exported=not name.startswith("_"),
                    ))

            for match in class_pattern.finditer(content):
                name = match.group(1)
                if name not in seen:
                    seen.add(name)
                    line_no = content[:match.start()].count("\n") + 1
                    symbols.append(SymbolInfo(
                        name=name, kind=SymbolKind.CLASS, start_line=line_no,
                    ))

        elif language in ("javascript", "typescript"):
            func_pattern = re.compile(
                r'(?:function\s+(\w+)|(\w+)\s*=\s*(?:async\s*)?\(|(\w+)\s*\([^)]*\)\s*{)',
                re.MULTILINE,
            )
            class_pattern = re.compile(r'class\s+(\w+)', re.MULTILINE)

            for match in class_pattern.finditer(content):
                name = match.group(1)
                if name not in seen:
                    seen.add(name)
                    line_no = content[:match.start()].count("\n") + 1
                    symbols.append(SymbolInfo(
                        name=name, kind=SymbolKind.CLASS, start_line=line_no,
                    ))

            for match in func_pattern.finditer(content):
                name = match.group(1) or match.group(2) or match.group(3)
                if name and name not in seen:
                    seen.add(name)
                    line_no = content[:match.start()].count("\n") + 1
                    symbols.append(SymbolInfo(
                        name=name, kind=SymbolKind.FUNCTION, start_line=line_no,
                    ))

        return symbols
