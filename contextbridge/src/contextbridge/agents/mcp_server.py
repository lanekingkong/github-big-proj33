"""MCP (Model Context Protocol) Server for ContextBridge.

Exposes the knowledge graph, business rules, and skill execution as MCP tools
that AI agents (Claude Code, Codex, Cursor, etc.) can discover and invoke.

The MCP server is the primary integration point — it's how AI agents consume
ContextBridge's context intelligence. It implements the standard MCP protocol
so any MCP-compatible agent can connect without custom integration.

Tools exposed:
- contextbridge.search_symbols: Full-text search across the knowledge graph
- contextbridge.get_call_graph: Trace function call relationships
- contextbridge.get_business_rules: Retrieve extracted business rules
- contextbridge.analyze_context: Run context debt analysis
- contextbridge.execute_skill: Run a registered Agent Skill
- contextbridge.quality_gate: Run AI code quality checks
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from contextbridge.core.graph import KnowledgeGraph
from contextbridge.skills.registry import SkillRegistry
from contextbridge.skills.runtime import SkillRuntime
from contextbridge.agents.gate import QualityGate


class MCPServer:
    """MCP protocol server that exposes ContextBridge tools to AI agents.

    Implements the standard MCP server interface:
    - tools/list: Returns available tools with JSON Schema
    - tools/call: Executes a tool with arguments
    """

    PROTOCOL_VERSION = "2024-11-05"

    def __init__(self, project_root: str | Path):
        self.project_root = Path(project_root).resolve()
        self.graph = KnowledgeGraph(self.project_root)
        self.registry = SkillRegistry(self.project_root)
        self.runtime = SkillRuntime(self.graph, self.registry)
        self.gate = QualityGate(self.graph)

        # Ensure the graph is initialized
        self.graph.initialize()

    # ── MCP Protocol Methods ───────────────────────────────────────

    def list_tools(self) -> list[dict]:
        """Return the list of available tools (MCP tools/list)."""
        return [
            {
                "name": "contextbridge.search_symbols",
                "description": "Full-text search across the code knowledge graph. "
                               "Find functions, classes, methods by name or description.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"},
                        "kind": {"type": "string", "description": "Filter by symbol kind (function, class, etc.)"},
                        "limit": {"type": "integer", "default": 20},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "contextbridge.get_call_graph",
                "description": "Trace the call graph for a symbol — who calls it and what it calls.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "symbol_name": {"type": "string", "description": "Function or method name"},
                        "direction": {"type": "string", "enum": ["callers", "callees", "both"], "default": "both"},
                        "depth": {"type": "integer", "default": 3, "minimum": 1, "maximum": 10},
                    },
                    "required": ["symbol_name"],
                },
            },
            {
                "name": "contextbridge.get_business_rules",
                "description": "Retrieve extracted business rules with severity filtering.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "severity": {"type": "string", "enum": ["critical", "high", "medium", "low", "info"]},
                    },
                },
            },
            {
                "name": "contextbridge.analyze_context",
                "description": "Run a comprehensive context debt analysis on the project. "
                               "Returns scores, gaps, and actionable recommendations.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
            {
                "name": "contextbridge.list_skills",
                "description": "List all installed Agent Skills.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
            {
                "name": "contextbridge.execute_skill",
                "description": "Execute a registered Agent Skill with input data.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "skill_name": {"type": "string", "description": "Name of the skill to execute"},
                        "input": {"type": "object", "description": "Input data for the skill"},
                    },
                    "required": ["skill_name"],
                },
            },
            {
                "name": "contextbridge.quality_gate",
                "description": "Run AI code quality gate — checks if generated code respects "
                               "business rules and architecture constraints.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string", "description": "Code snippet to check"},
                        "file_path": {"type": "string", "description": "Target file path for context"},
                        "language": {"type": "string", "description": "Programming language"},
                    },
                    "required": ["code"],
                },
            },
            {
                "name": "contextbridge.stats",
                "description": "Get knowledge graph statistics.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
        ]

    def call_tool(self, tool_name: str, arguments: dict) -> dict:
        """Execute a tool call (MCP tools/call).

        Returns:
            dict with 'content' (list of content blocks) per MCP spec.
        """
        try:
            result = self._dispatch(tool_name, arguments)
            return {
                "content": [{"type": "text", "text": json.dumps(result, indent=2, ensure_ascii=False)}],
            }
        except Exception as e:
            return {
                "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                "isError": True,
            }

    def _dispatch(self, tool_name: str, args: dict) -> dict:
        """Route tool calls to the appropriate handler."""
        handlers = {
            "contextbridge.search_symbols": self._handle_search,
            "contextbridge.get_call_graph": self._handle_call_graph,
            "contextbridge.get_business_rules": self._handle_rules,
            "contextbridge.analyze_context": self._handle_analyze,
            "contextbridge.list_skills": self._handle_list_skills,
            "contextbridge.execute_skill": self._handle_execute_skill,
            "contextbridge.quality_gate": self._handle_quality_gate,
            "contextbridge.stats": self._handle_stats,
        }

        handler = handlers.get(tool_name)
        if not handler:
            raise ValueError(f"Unknown tool: {tool_name}")
        return handler(args)

    # ── Tool Handlers ──────────────────────────────────────────────

    def _handle_search(self, args: dict) -> dict:
        results = self.graph.search_symbols(
            query=args["query"],
            kind=args.get("kind"),
            limit=args.get("limit", 20),
        )
        return {"count": len(results), "results": results}

    def _handle_call_graph(self, args: dict) -> dict:
        return self.graph.get_call_graph(
            symbol_name=args["symbol_name"],
            direction=args.get("direction", "both"),
            depth=args.get("depth", 3),
        )

    def _handle_rules(self, args: dict) -> dict:
        rules = self.graph.get_business_rules(severity=args.get("severity"))
        return {"count": len(rules), "rules": rules}

    def _handle_analyze(self, args: dict) -> dict:
        score = self.graph.analyze_context()
        return score.to_dict()

    def _handle_list_skills(self, args: dict) -> dict:
        skills = self.registry.list()
        return {
            "count": len(skills),
            "skills": [s.to_dict() for s in skills],
        }

    def _handle_execute_skill(self, args: dict) -> dict:
        return self.runtime.execute(
            skill_name=args["skill_name"],
            input_data=args.get("input", {}),
        )

    def _handle_quality_gate(self, args: dict) -> dict:
        result = self.gate.check(
            code=args["code"],
            file_path=args.get("file_path", "unknown"),
            language=args.get("language", "python"),
        )
        return result

    def _handle_stats(self, args: dict) -> dict:
        return self.graph.stats()

    # ── Server Lifecycle ───────────────────────────────────────────

    def initialize(self) -> dict:
        """MCP initialize response."""
        return {
            "protocolVersion": self.PROTOCOL_VERSION,
            "serverInfo": {
                "name": "contextbridge",
                "version": "1.0.0",
            },
            "capabilities": {
                "tools": {},
            },
        }

    def shutdown(self) -> None:
        """Gracefully shut down the MCP server."""
        self.graph.close()
