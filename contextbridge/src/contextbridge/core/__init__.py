"""Core module — knowledge graph, code parser, context extractor, and analyzer."""

from contextbridge.core.graph import KnowledgeGraph
from contextbridge.core.parser import CodeParser, SymbolInfo, SymbolKind, Relationship, RelType
from contextbridge.core.extractor import ContextExtractor, BusinessRule, ArchitectureConstraint, RuleSeverity, RuleType
from contextbridge.core.analyzer import ContextAnalyzer, ContextScore, ContextGap

__all__ = [
    "KnowledgeGraph",
    "CodeParser",
    "SymbolInfo",
    "SymbolKind",
    "Relationship",
    "RelType",
    "ContextExtractor",
    "BusinessRule",
    "ArchitectureConstraint",
    "RuleSeverity",
    "RuleType",
    "ContextAnalyzer",
    "ContextScore",
    "ContextGap",
]
