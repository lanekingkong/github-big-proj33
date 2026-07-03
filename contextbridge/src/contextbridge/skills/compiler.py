"""Skill Compiler — transforms knowledge graph entities into executable Agent Skills.

The compiler bridges the gap between static code knowledge graphs and
dynamic AI agent skills. It takes extracted context (business rules,
architecture constraints, symbol relationships) and compiles them into
portable Skill packages that AI agents can consume.

Compilation pipelines:
1. Business rules → business-rule-check skill
2. Architecture constraints → architecture-consistency skill
3. Code patterns → code-review skill
4. Documentation gaps → knowledge-freshness skill
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

from contextbridge.core.graph import KnowledgeGraph
from contextbridge.core.extractor import BusinessRule, ArchitectureConstraint


class SkillCompiler:
    """Compiles context knowledge into Agent Skills.

    The compiler reads the knowledge graph and extracted business rules,
    then generates structured Skill packages compatible with major AI
    agent frameworks (Claude Code, Codex, Cursor, Hermes Agent, etc.).
    """

    SKILL_TEMPLATE = """# {skill_name}

{skill_description}

## Purpose
{skill_purpose}

## Context Requirements
{context_requirements}

## Instructions

{instructions}

## Expected Output
{expected_output}

## Constraints
{constraints}
"""

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph
        self._templates_dir = Path(__file__).parent / "templates"

    def compile_business_rules_skill(self, output_dir: Path) -> Path:
        """Compile extracted business rules into a business-rule-check skill."""
        rules = self.graph.get_business_rules()
        if not rules:
            rules_summary = "No business rules extracted yet. Run `contextbridge extract` first."
        else:
            rules_summary = "\n".join(
                f"- [{r['severity'].upper()}] {r['description']} "
                f"(confidence: {r['confidence']:.0%}, file: {r.get('file', 'unknown')})"
                for r in rules[:50]  # Cap at 50 rules for prompt size
            )

        instructions = f"""When reviewing code changes, ALWAYS check against these business rules:

{rules_summary}

For each code change:
1. Identify which business rules are relevant to the changed code
2. Verify the change doesn't violate any rules
3. Flag violations with severity level and suggested fix
4. If a rule seems outdated, note it for human review

Important: NEVER assume a business rule can be ignored without explicit confirmation."""

        skill_dir = output_dir / "business-rule-check"
        skill_dir.mkdir(parents=True, exist_ok=True)

        self._write_skill(
            skill_dir,
            name="business-rule-check",
            description="Validates code changes against extracted business rules",
            instructions=instructions,
            triggers=["code_review", "pull_request", "merge_request"],
            expected_output="A checklist of rule violations with severity and fix suggestions",
            constraints="Do not modify business rules without human confirmation",
        )

        return skill_dir

    def compile_architecture_skill(self, output_dir: Path) -> Path:
        """Compile architecture constraints into an architecture-consistency skill."""
        stats = self.graph.stats()
        summary = self.graph.get_symbols_summary()

        by_layer = summary.get("by_kind", {})
        layers_desc = "\n".join(
            f"  - {kind}: {count} items" for kind, count in by_layer.items()
        )

        instructions = f"""Maintain architecture consistency by enforcing these rules:

## Codebase Structure
{layers_desc}

## Layer Dependency Rules
1. Controller → Service → Repository (allowed)
2. Repository → Controller (forbidden — violates dependency inversion)
3. View → Model (allowed via data binding)
4. Model → View (forbidden — violates separation of concerns)

## Consistency Checks
For each code change:
1. Verify new code follows existing layer patterns
2. Check imports don't violate dependency direction
3. Ensure new modules follow the same organizational structure
4. Flag any circular dependencies

## Stats
- Total files: {stats['files']}
- Total symbols: {stats['symbols']}
- Total relationships: {stats['relationships']}"""

        skill_dir = output_dir / "architecture-consistency"
        skill_dir.mkdir(parents=True, exist_ok=True)

        self._write_skill(
            skill_dir,
            name="architecture-consistency",
            description="Enforces architecture patterns and layer dependencies",
            instructions=instructions,
            triggers=["code_review", "refactor", "new_module"],
            expected_output="Architecture violation report with layer analysis",
            constraints="Only flag genuine violations; acknowledge intentional exceptions",
        )

        return skill_dir

    def compile_code_review_skill(self, output_dir: Path) -> Path:
        """Compile a general code review skill informed by project context."""
        stats = self.graph.stats()
        summary = self.graph.get_symbols_summary()

        languages = summary.get("by_language", {})
        lang_list = ", ".join(languages.keys()) if languages else "unknown"

        instructions = f"""Perform thorough code reviews informed by the project's specific context.

## Project Overview
- Languages: {lang_list}
- Files indexed: {stats['files']}
- Symbols tracked: {stats['symbols']}

## Review Checklist
1. **Business Logic**: Does the change respect existing business rules?
2. **Architecture**: Does the change follow existing patterns?
3. **Naming**: Are new symbols consistent with conventions?
4. **Documentation**: Are new public APIs documented?
5. **Error Handling**: Are edge cases handled?
6. **Performance**: Any obvious performance issues?
7. **Security**: Any potential security vulnerabilities?
8. **Testing**: Is test coverage adequate?

## Context-Aware Review
Use `contextbridge query` to look up relevant symbols, their relationships,
and existing patterns before making recommendations."""

        skill_dir = output_dir / "code-review"
        skill_dir.mkdir(parents=True, exist_ok=True)

        self._write_skill(
            skill_dir,
            name="code-review",
            description="Context-aware code review using project knowledge graph",
            instructions=instructions,
            triggers=["code_review", "pull_request"],
            expected_output="Detailed review with specific, actionable suggestions",
            constraints="Focus on project-specific issues, not generic style preferences",
        )

        return skill_dir

    def compile_freshness_skill(self, output_dir: Path) -> Path:
        """Compile a knowledge freshness monitoring skill."""
        instructions = """Monitor and maintain knowledge freshness across the project.

## Freshness Checks
1. **Documentation**: Are docstrings still accurate for changed functions?
2. **Business Rules**: Have any rules become outdated?
3. **Architecture**: Have new patterns emerged that need documentation?
4. **Dependencies**: Are imported modules still valid?
5. **Tests**: Do tests still reflect expected behavior?

## Actions
- Flag documentation that references deleted symbols
- Identify changed functions with stale docstrings
- Suggest updates for business rules affected by recent changes
- Report test files that no longer match implementation

## Schedule
Run this check after every significant code change or at minimum weekly."""

        skill_dir = output_dir / "knowledge-freshness"
        skill_dir.mkdir(parents=True, exist_ok=True)

        self._write_skill(
            skill_dir,
            name="knowledge-freshness",
            description="Monitors and prevents knowledge rot in the project",
            instructions=instructions,
            triggers=["scheduled", "post_commit", "weekly"],
            expected_output="Freshness report with outdated items and update suggestions",
            constraints="Only flag genuine staleness; don't flag intentional differences",
        )

        return skill_dir

    def compile_all(self, output_dir: Optional[Path] = None) -> list[Path]:
        """Compile all default skills."""
        output_dir = output_dir or Path.cwd() / ".contextbridge" / "generated_skills"
        output_dir.mkdir(parents=True, exist_ok=True)

        results = []
        results.append(self.compile_business_rules_skill(output_dir))
        results.append(self.compile_architecture_skill(output_dir))
        results.append(self.compile_code_review_skill(output_dir))
        results.append(self.compile_freshness_skill(output_dir))

        return results

    def _write_skill(
        self,
        skill_dir: Path,
        name: str,
        description: str,
        instructions: str,
        triggers: list[str],
        expected_output: str,
        constraints: str,
    ) -> None:
        """Write a complete skill package to disk."""
        import yaml

        # skill.yaml
        meta = {
            "name": name,
            "version": "1.0.0",
            "description": description,
            "author": "ContextBridge Auto-Generated",
            "license": "MIT",
            "status": "active",
            "triggers": triggers,
            "agent_compatibility": [
                "claude-code", "codex", "cursor", "hermes-agent",
                "opencode", "gemini-cli", "antigravity",
            ],
            "context_requirements": ["knowledge_graph"],
            "tags": ["contextbridge", "auto-generated"],
        }
        (skill_dir / "skill.yaml").write_text(
            yaml.dump(meta, default_flow_style=False, allow_unicode=True),
            encoding="utf-8",
        )

        # prompt.md
        prompt_content = self.SKILL_TEMPLATE.format(
            skill_name=name,
            skill_description=description,
            skill_purpose=f"This skill enables AI agents to perform {name.replace('-', ' ')} tasks "
                          f"with full awareness of the project's specific context.",
            context_requirements="- Knowledge graph access\n- Business rules database\n- Symbol relationships",
            instructions=instructions,
            expected_output=expected_output,
            constraints=constraints,
        )
        (skill_dir / "prompt.md").write_text(prompt_content, encoding="utf-8")
