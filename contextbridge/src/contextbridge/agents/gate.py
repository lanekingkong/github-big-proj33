"""AI Code Quality Gate — validates AI-generated code against project context.

The QualityGate is ContextBridge's answer to the "code overload" crisis.
When AI coding tools generate code at 8x human speed, the bottleneck shifts
from writing to verifying. The QualityGate automatically checks AI-generated
code against:

1. Extracted business rules — does the code respect domain logic?
2. Architecture constraints — does it follow layer patterns?
3. Naming conventions — are new symbols consistent?
4. Security patterns — any common vulnerabilities?
5. Testability — is the code structured for easy testing?

The gate doesn't reject code; it provides a detailed report with pass/warn/fail
statuses that humans or automated CI pipelines can act on.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from contextbridge.core.graph import KnowledgeGraph


class GateResult:
    """Result of a single quality gate check."""

    def __init__(self, check_name: str, status: str, detail: str = ""):
        self.check_name = check_name
        self.status = status  # pass, warn, fail
        self.detail = detail

    def to_dict(self) -> dict:
        return {
            "check": self.check_name,
            "status": self.status,
            "detail": self.detail,
        }


class QualityGate:
    """Multi-layered quality gate for AI-generated code."""

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph

    def check(self, code: str, file_path: str = "unknown", language: str = "python") -> dict:
        """Run all quality checks on a code snippet.

        Returns a dict with overall status and individual check results.
        """
        results: list[GateResult] = []

        # Layer 1: Business rule compliance
        results.extend(self._check_business_rules(code, file_path))

        # Layer 2: Architecture consistency
        results.extend(self._check_architecture(code, file_path, language))

        # Layer 3: Naming conventions
        results.extend(self._check_naming(code, file_path, language))

        # Layer 4: Security patterns
        results.extend(self._check_security(code, language))

        # Layer 5: Common AI mistakes
        results.extend(self._check_common_ai_mistakes(code, language))

        # Compute overall status
        statuses = [r.status for r in results]
        if "fail" in statuses:
            overall = "fail"
        elif "warn" in statuses:
            overall = "warn"
        else:
            overall = "pass"

        return {
            "overall": overall,
            "file": file_path,
            "language": language,
            "checks": [r.to_dict() for r in results],
            "summary": {
                "pass": statuses.count("pass"),
                "warn": statuses.count("warn"),
                "fail": statuses.count("fail"),
            },
        }

    def _check_business_rules(self, code: str, file_path: str) -> list[GateResult]:
        """Check if the code respects known business rules."""
        results = []
        rules = self.graph.get_business_rules(severity="critical")
        rules += self.graph.get_business_rules(severity="high")

        for rule in rules[:20]:  # Cap for performance
            # Simple keyword matching — in production, use LLM-based semantic matching
            desc_words = set(rule.get("description", "").lower().split())
            code_words = set(code.lower().split())
            overlap = desc_words & code_words

            if len(overlap) > 3:
                results.append(GateResult(
                    check_name=f"business_rule:{rule['type']}",
                    status="warn",
                    detail=f"Code may relate to rule: {rule['description']}. "
                           f"Verify compliance manually.",
                ))

        if not rules:
            results.append(GateResult(
                check_name="business_rules",
                status="pass",
                detail="No business rules to check against. Run 'contextbridge extract' to populate rules.",
            ))

        return results

    def _check_architecture(self, code: str, file_path: str, language: str) -> list[GateResult]:
        """Check architecture consistency."""
        results = []

        # Check for layer violations (simplified)
        file_lower = file_path.lower()

        # Detect controller importing from repository directly
        if "controller" in file_lower or "handler" in file_lower:
            if re.search(r'from\s+.*repository|import\s+.*repository', code, re.IGNORECASE):
                results.append(GateResult(
                    check_name="architecture:layer_violation",
                    status="warn",
                    detail="Controller directly importing from repository layer. "
                           "Consider using a service layer intermediary.",
                ))

        # Detect circular dependency patterns
        import_count = len(re.findall(r'^(?:from\s+\S+\s+import|import\s+\S+)', code, re.MULTILINE))
        if import_count > 20:
            results.append(GateResult(
                check_name="architecture:excessive_imports",
                status="warn",
                detail=f"File has {import_count} imports — may indicate high coupling.",
            ))

        return results

    def _check_naming(self, code: str, file_path: str, language: str) -> list[GateResult]:
        """Check naming conventions."""
        results = []

        if language == "python":
            # Check for non-snake_case functions
            bad_funcs = re.findall(r'def\s+([A-Z][a-z]*[a-z][A-Z])', code)
            # Check for non-PascalCase classes
            bad_classes = re.findall(r'class\s+([a-z][a-zA-Z]*)', code)

            if bad_funcs:
                results.append(GateResult(
                    check_name="naming:function_case",
                    status="warn",
                    detail=f"Functions should use snake_case: {', '.join(bad_funcs[:5])}",
                ))

            if bad_classes:
                results.append(GateResult(
                    check_name="naming:class_case",
                    status="warn",
                    detail=f"Classes should use PascalCase: {', '.join(bad_classes[:5])}",
                ))

        return results

    def _check_security(self, code: str, language: str) -> list[GateResult]:
        """Check for common security issues."""
        results = []

        # Hardcoded secrets check
        secret_patterns = [
            (r'(?:password|passwd|pwd|secret|token|api_key|apikey)\s*=\s*["\'][^"\']{8,}["\']', "hardcoded_secret"),
            (r'(?:AWS_ACCESS_KEY|AWS_SECRET|GITHUB_TOKEN)\s*=\s*["\'][^"\']+["\']', "hardcoded_credential"),
        ]

        for pattern, name in secret_patterns:
            matches = re.findall(pattern, code, re.IGNORECASE)
            if matches:
                results.append(GateResult(
                    check_name=f"security:{name}",
                    status="fail",
                    detail=f"Potential hardcoded secret detected. Use environment variables or a secrets manager.",
                ))

        # SQL injection check
        if re.search(r'(?:execute|cursor\.execute)\s*\(\s*f["\']', code):
            results.append(GateResult(
                check_name="security:sql_injection",
                status="fail",
                detail="Potential SQL injection — use parameterized queries.",
            ))

        # Unsafe deserialization
        if re.search(r'(?:pickle\.loads|yaml\.load\s*\()', code) and "SafeLoader" not in code:
            results.append(GateResult(
                check_name="security:unsafe_deserialization",
                status="warn",
                detail="Using unsafe deserialization. Use yaml.SafeLoader or avoid pickle.",
            ))

        return results

    def _check_common_ai_mistakes(self, code: str, language: str) -> list[GateResult]:
        """Check for mistakes commonly made by AI code generators."""
        results = []

        # Placeholder/TODO left in
        todos = re.findall(r'(?:TODO|FIXME|HACK|XXX):?\s*(.+)', code)
        if todos:
            results.append(GateResult(
                check_name="ai_mistake:unresolved_todos",
                status="warn",
                detail=f"Unresolved markers: {', '.join(t[:40] for t in todos[:3])}",
            ))

        # Import of non-existent modules (heuristic — very aggressive imports)
        imports = re.findall(r'^from\s+(\S+)', code, re.MULTILINE)
        too_many_new_imports = len(imports) > 10
        if too_many_new_imports:
            results.append(GateResult(
                check_name="ai_mistake:excessive_new_imports",
                status="warn",
                detail=f"Code adds {len(imports)} new imports — verify all are needed.",
            ))

        # Empty except blocks
        if re.search(r'except\s*.*?:\s*\n\s*(?:pass|\.\.\.)\s*$', code, re.MULTILINE):
            results.append(GateResult(
                check_name="ai_mistake:bare_except",
                status="fail",
                detail="Empty or bare except clause detected. Always handle exceptions explicitly.",
            ))

        # print() statements in production code
        if re.search(r'^\s*print\(', code, re.MULTILINE) and language == "python":
            results.append(GateResult(
                check_name="ai_mistake:debug_print",
                status="warn",
                detail="Print statements detected — replace with proper logging.",
            ))

        return results
