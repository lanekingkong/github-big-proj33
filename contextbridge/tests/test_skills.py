"""Tests for the ContextBridge skill system."""

import pytest
from pathlib import Path

from contextbridge.skills.registry import SkillRegistry, SkillMetadata, SkillStatus
from contextbridge.skills.compiler import SkillCompiler
from contextbridge.core.graph import KnowledgeGraph


class TestSkillRegistry:
    """Test the Skill Registry."""

    @pytest.fixture
    def registry(self, tmp_path: Path):
        return SkillRegistry(tmp_path)

    def test_empty_registry(self, registry):
        """New registry should have no skills."""
        skills = registry.list()
        assert len(skills) == 0

    def test_search_empty_returns_nothing(self, registry):
        """Search on empty registry."""
        results = registry.search("anything")
        assert len(results) == 0

    def test_get_nonexistent_returns_none(self, registry):
        """Getting a nonexistent skill returns None."""
        assert registry.get("nonexistent") is None

    def test_uninstall_nonexistent_returns_false(self, registry):
        """Uninstalling nonexistent skill returns False."""
        assert registry.uninstall("nonexistent") is False


class TestSkillCompiler:
    """Test the Skill Compiler."""

    @pytest.fixture
    def compiler(self, tmp_path: Path):
        graph = KnowledgeGraph(tmp_path)
        graph.initialize()
        return SkillCompiler(graph)

    def test_compile_business_rules_skill(self, compiler, tmp_path: Path):
        """Test compiling business rules skill."""
        output_dir = tmp_path / "output"
        skill_dir = compiler.compile_business_rules_skill(output_dir)

        assert skill_dir.exists()
        assert (skill_dir / "skill.yaml").exists()
        assert (skill_dir / "prompt.md").exists()

    def test_compile_architecture_skill(self, compiler, tmp_path: Path):
        """Test compiling architecture skill."""
        output_dir = tmp_path / "output"
        skill_dir = compiler.compile_architecture_skill(output_dir)

        assert skill_dir.exists()
        assert (skill_dir / "skill.yaml").exists()
        assert (skill_dir / "prompt.md").exists()

    def test_compile_code_review_skill(self, compiler, tmp_path: Path):
        """Test compiling code review skill."""
        output_dir = tmp_path / "output"
        skill_dir = compiler.compile_code_review_skill(output_dir)

        assert skill_dir.exists()
        assert (skill_dir / "skill.yaml").exists()

    def test_compile_freshness_skill(self, compiler, tmp_path: Path):
        """Test compiling freshness monitoring skill."""
        output_dir = tmp_path / "output"
        skill_dir = compiler.compile_freshness_skill(output_dir)

        assert skill_dir.exists()
        assert (skill_dir / "skill.yaml").exists()

    def test_compile_all(self, compiler, tmp_path: Path):
        """Test compiling all skills at once."""
        output_dir = tmp_path / "output"
        results = compiler.compile_all(output_dir)

        assert len(results) == 4  # 4 default skills
        for skill_dir in results:
            assert skill_dir.exists()
            assert (skill_dir / "skill.yaml").exists()
            assert (skill_dir / "prompt.md").exists()
