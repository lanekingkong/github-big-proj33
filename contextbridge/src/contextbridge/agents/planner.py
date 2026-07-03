"""Agent task planner — decomposes complex tasks informed by project context.

The Planner helps AI agents break down complex software engineering tasks
into context-aware subtasks. Unlike generic task planners, it uses the
knowledge graph to understand code relationships, business rules, and
architecture constraints before planning.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from contextbridge.core.graph import KnowledgeGraph


class TaskPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"


@dataclass
class PlannedTask:
    """A single planned task with context bindings."""
    id: str
    title: str
    description: str
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.PENDING
    estimated_effort: str = "unknown"
    related_symbols: list[str] = field(default_factory=list)
    related_rules: list[str] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority.value,
            "status": self.status.value,
            "estimated_effort": self.estimated_effort,
            "related_symbols": self.related_symbols,
            "related_rules": self.related_rules,
            "dependencies": self.dependencies,
        }


class AgentPlanner:
    """Context-aware task planner for AI agents."""

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph
        self.tasks: list[PlannedTask] = []

    def plan_feature(self, feature_description: str) -> list[PlannedTask]:
        """Plan tasks for implementing a new feature.

        Uses the knowledge graph to identify affected symbols, relevant business
        rules, and potential architecture impacts.
        """
        tasks: list[PlannedTask] = []
        counter = 0

        # Search for related symbols
        keywords = feature_description.lower().split()
        related_symbols = set()
        for kw in keywords[:5]:
            results = self.graph.search_symbols(kw, limit=5)
            for r in results:
                related_symbols.add(r["name"])

        # Phase 1: Context gathering
        counter += 1
        tasks.append(PlannedTask(
            id=f"T{counter:03d}",
            title="Context Gathering",
            description=f"Search knowledge graph for symbols related to: {feature_description}",
            priority=TaskPriority.HIGH,
            related_symbols=list(related_symbols)[:5],
            estimated_effort="5-15 min",
        ))

        # Phase 2: Impact analysis
        counter += 1
        tasks.append(PlannedTask(
            id=f"T{counter:03d}",
            title="Impact Analysis",
            description="Analyze which existing symbols and rules would be affected by this change",
            priority=TaskPriority.HIGH,
            related_symbols=list(related_symbols)[:5],
            estimated_effort="10-20 min",
        ))

        # Phase 3: Design
        counter += 1
        tasks.append(PlannedTask(
            id=f"T{counter:03d}",
            title="Architecture Design",
            description="Design the implementation approach respecting existing architecture constraints",
            priority=TaskPriority.HIGH,
            estimated_effort="20-40 min",
        ))

        # Phase 4: Implementation
        counter += 1
        tasks.append(PlannedTask(
            id=f"T{counter:03d}",
            title="Implementation",
            description=f"Implement the feature: {feature_description}",
            priority=TaskPriority.MEDIUM,
            estimated_effort="1-4 hours",
            dependencies=[f"T{counter-1:03d}"],
        ))

        # Phase 5: Quality gate
        counter += 1
        tasks.append(PlannedTask(
            id=f"T{counter:03d}",
            title="Quality Gate Check",
            description="Run ContextBridge quality gate on all changed files",
            priority=TaskPriority.HIGH,
            estimated_effort="5-10 min",
            dependencies=[f"T{counter-1:03d}"],
        ))

        # Phase 6: Context update
        counter += 1
        tasks.append(PlannedTask(
            id=f"T{counter:03d}",
            title="Update Knowledge Graph",
            description="Re-index changed files to keep the knowledge graph fresh",
            priority=TaskPriority.MEDIUM,
            estimated_effort="2-5 min",
            dependencies=[f"T{counter-1:03d}"],
        ))

        self.tasks = tasks
        return tasks

    def plan_refactor(self, target: str) -> list[PlannedTask]:
        """Plan tasks for refactoring a specific symbol or module."""
        tasks: list[PlannedTask] = []
        counter = 0

        # Get call graph to understand impact
        call_graph = self.graph.get_call_graph(target, direction="both", depth=2)

        # Phase 1: Understand current state
        counter += 1
        tasks.append(PlannedTask(
            id=f"R{counter:03d}",
            title=f"Analyze {target}",
            description=f"Get full call graph and business rules for {target}",
            priority=TaskPriority.CRITICAL,
            related_symbols=[target] + [c["name"] for c in call_graph.get("callers", [])[:5]],
            estimated_effort="10-15 min",
        ))

        # Phase 2: Create safety net
        counter += 1
        tasks.append(PlannedTask(
            id=f"R{counter:03d}",
            title="Create Safety Net",
            description="Write/update tests for the current behavior before refactoring",
            priority=TaskPriority.HIGH,
            estimated_effort="20-30 min",
        ))

        # Phase 3: Execute refactor
        counter += 1
        tasks.append(PlannedTask(
            id=f"R{counter:03d}",
            title=f"Refactor {target}",
            description="Execute the refactoring while maintaining business rule compliance",
            priority=TaskPriority.MEDIUM,
            dependencies=[f"R{counter-1:03d}"],
            estimated_effort="30-90 min",
        ))

        # Phase 4: Verify
        counter += 1
        tasks.append(PlannedTask(
            id=f"R{counter:03d}",
            title="Verification",
            description="Run tests, quality gate, and verify callers still work",
            priority=TaskPriority.HIGH,
            dependencies=[f"R{counter-1:03d}"],
            estimated_effort="10-15 min",
        ))

        self.tasks = tasks
        return tasks
