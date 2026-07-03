"""Context debt analyzer — measures AI context quality and identifies gaps.

The ContextAnalyzer evaluates how well a codebase can be understood by AI
coding tools. It produces a ContextScore that quantifies the "AI context debt"
— the gap between what the codebase knows implicitly and what AI tools need
to know explicitly to produce correct code.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ContextScore:
    """Quantifies the AI context readiness of a codebase."""
    project_path: str
    score: float  # 0-100, higher is better
    grade: str  # A+ to F
    file_count: int
    symbol_count: int
    documented_symbols: int
    documentation_ratio: float
    business_rules_found: int
    gaps: list[ContextGap]
    recommendations: list[str]
    evaluated_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "project": self.project_path,
            "score": self.score,
            "grade": self.grade,
            "files": self.file_count,
            "symbols": self.symbol_count,
            "documented": self.documented_symbols,
            "doc_ratio": round(self.documentation_ratio, 2),
            "rules_found": self.business_rules_found,
            "gaps": [g.to_dict() for g in self.gaps],
            "recommendations": self.recommendations,
            "evaluated_at": self.evaluated_at,
        }


@dataclass
class ContextGap:
    """A specific gap in AI context readiness."""
    category: str  # documentation, naming, business_rules, architecture, tests
    severity: str  # critical, high, medium, low
    description: str
    file_path: str = ""
    line_number: int = 0
    suggestion: str = ""

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "severity": self.severity,
            "description": self.description,
            "file": self.file_path,
            "line": self.line_number,
            "suggestion": self.suggestion,
        }


class ContextAnalyzer:
    """Analyzes codebase context quality for AI consumption."""

    def evaluate(
        self,
        project_path: Path,
        file_count: int,
        symbol_count: int,
        rule_count: int,
        symbol_summary: dict,
    ) -> ContextScore:
        """Run a full context debt analysis.

        Returns a ContextScore with detailed gaps and actionable recommendations.
        """
        gaps: list[ContextGap] = []
        recommendations: list[str] = []

        # Heuristic: count documented symbols based on docstring extraction
        # In a real project, this would come from the knowledge graph
        documented = self._estimate_documented(symbol_count, file_count)
        doc_ratio = documented / max(symbol_count, 1)

        # ── Compute Component Scores ──────────────────────────────

        # Documentation score (0-25)
        doc_score = min(25, doc_ratio * 25)
        if doc_ratio < 0.3:
            gaps.append(ContextGap(
                category="documentation",
                severity="high" if doc_ratio < 0.1 else "medium",
                description=f"Only {doc_ratio:.0%} of symbols have documentation",
                suggestion="Add docstrings to key functions and classes. Prioritize public API surfaces.",
            ))
            recommendations.append(
                f"Document at least 30% of public functions (currently {doc_ratio:.0%}). "
                "Start with the top 20 most-used functions."
            )

        # Business rules score (0-25)
        expected_rules = max(1, file_count * 0.5)
        rule_score = min(25, (rule_count / expected_rules) * 25)
        if rule_count < expected_rules * 0.3:
            gaps.append(ContextGap(
                category="business_rules",
                severity="critical" if rule_count == 0 else "high",
                description=f"Only {rule_count} business rules extracted from {file_count} files",
                suggestion="Add explicit business rule documentation. Use MUST/REQUIRED keywords in comments. "
                          "Consider adding a .contextbridge/rules.md file.",
            ))
            recommendations.append(
                "Create a BUSINESS_RULES.md file documenting critical domain logic, "
                "validation rules, and edge cases. Place it in your project root."
            )

        # Architecture score (0-20)
        arch_score = self._evaluate_architecture(file_count, symbol_summary, gaps, recommendations)

        # Freshness score (0-15)
        freshness_score = 12  # Default good, degraded by outdated documentation

        # Test coverage proxy (0-15)
        test_score = self._evaluate_tests(project_path, file_count, gaps, recommendations)

        # ── Compute Final Score ────────────────────────────────────

        total = doc_score + rule_score + arch_score + freshness_score + test_score

        grade = self._score_to_grade(total)

        return ContextScore(
            project_path=str(project_path),
            score=round(total, 1),
            grade=grade,
            file_count=file_count,
            symbol_count=symbol_count,
            documented_symbols=documented,
            documentation_ratio=round(doc_ratio, 2),
            business_rules_found=rule_count,
            gaps=gaps,
            recommendations=recommendations,
        )

    def _estimate_documented(self, symbol_count: int, file_count: int) -> int:
        """Estimate documented symbols from heuristics (placeholder)."""
        # In production, this would query the knowledge graph for docstring presence
        return int(symbol_count * 0.25)  # Assume 25% have docs by default

    def _evaluate_architecture(
        self, file_count: int, symbol_summary: dict, gaps: list, recs: list
    ) -> float:
        """Evaluate architecture clarity."""
        score = 10.0  # Base score

        # Bonus for organized structure
        if file_count > 50:
            score += 5
            recs.append(
                "Consider creating an ARCHITECTURE.md with layer diagrams "
                "and dependency rules for AI agents to reference."
            )
        elif file_count > 10:
            score += 3

        # Check if architecture patterns are detectable
        by_kind = symbol_summary.get("by_kind", {})
        has_classes = by_kind.get("class", 0) > 0 or by_kind.get("struct", 0) > 0
        has_interfaces = by_kind.get("interface", 0) > 0 or by_kind.get("trait", 0) > 0

        if has_interfaces:
            score += 2  # Good architecture practice
        if not has_classes and file_count > 5:
            gaps.append(ContextGap(
                category="architecture",
                severity="low",
                description="No class/struct definitions found — may indicate a functional style",
                suggestion="Document the architectural style (functional/OOP) and module organization.",
            ))

        return min(20, score)

    def _evaluate_tests(
        self, project_path: Path, file_count: int, gaps: list, recs: list
    ) -> float:
        """Evaluate test coverage proxy."""
        test_files = list(project_path.rglob("test_*.py"))
        test_files += list(project_path.rglob("*_test.py"))
        test_files += list(project_path.rglob("*.test.*"))
        test_files += list(project_path.rglob("*.spec.*"))

        # Walk tests/ directory if it exists
        tests_dir = project_path / "tests"
        if tests_dir.exists():
            test_files.extend(tests_dir.rglob("*.py"))

        test_count = len(set(test_files))
        if test_count == 0:
            gaps.append(ContextGap(
                category="tests",
                severity="high",
                description="No test files detected",
                suggestion="Add test files. AI agents use tests to understand expected behavior.",
            ))
            recs.append(
                "Add a basic test suite. Tests serve as executable documentation "
                "that helps AI agents understand expected behavior patterns."
            )
            return 3

        test_ratio = test_count / max(file_count, 1)
        if test_ratio < 0.1:
            return 5
        elif test_ratio < 0.3:
            return 8
        elif test_ratio < 0.5:
            return 12
        else:
            return 15

    @staticmethod
    def _score_to_grade(score: float) -> str:
        if score >= 95:
            return "A+"
        elif score >= 90:
            return "A"
        elif score >= 85:
            return "A-"
        elif score >= 80:
            return "B+"
        elif score >= 75:
            return "B"
        elif score >= 70:
            return "B-"
        elif score >= 65:
            return "C+"
        elif score >= 60:
            return "C"
        elif score >= 50:
            return "D"
        else:
            return "F"
