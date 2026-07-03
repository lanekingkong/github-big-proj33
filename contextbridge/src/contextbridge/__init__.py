"""
ContextBridge — Bridge the AI Context Debt Gap

ContextBridge automates the extraction of implicit knowledge from codebases,
builds semantic code knowledge graphs, and compiles reusable Agent Skills.

The AI context debt problem: codebases contain decades of implicit business rules,
architectural decisions, and naming conventions that AI coding tools can't see.
ContextBridge bridges this gap by making implicit knowledge explicit and consumable
by AI agents through standardized MCP protocol and portable Skill packages.

Copyright (c) 2026 ContextBridge Contributors. MIT License.
"""

__version__ = "1.0.0"
__author__ = "ContextBridge Contributors"
__license__ = "MIT"

from contextbridge.core.graph import KnowledgeGraph
from contextbridge.core.extractor import ContextExtractor
from contextbridge.skills.compiler import SkillCompiler
from contextbridge.agents.mcp_server import MCPServer
from contextbridge.agents.gate import QualityGate

__all__ = [
    "KnowledgeGraph",
    "ContextExtractor",
    "SkillCompiler",
    "MCPServer",
    "QualityGate",
]
