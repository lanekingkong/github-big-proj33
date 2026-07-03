"""Tests for the ContextBridge knowledge graph."""

import pytest
from pathlib import Path

from contextbridge.core.graph import KnowledgeGraph


class TestKnowledgeGraph:
    """Test the KnowledgeGraph core engine."""

    @pytest.fixture
    def graph(self, tmp_path: Path):
        """Create a temporary knowledge graph for testing."""
        kg = KnowledgeGraph(tmp_path)
        kg.initialize()
        return kg

    def test_initialize_creates_tables(self, graph):
        """Verify initialization creates the required SQL tables."""
        cursor = graph._conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [row[0] for row in cursor.fetchall()]

        assert "symbols" in tables
        assert "relationships" in tables
        assert "business_rules" in tables
        assert "constraints" in tables

    def test_stats_empty_graph(self, graph):
        """Stats on an empty graph should return zeros."""
        stats = graph.stats()
        assert stats["files"] == 0
        assert stats["symbols"] == 0
        assert stats["relationships"] == 0
        assert stats["business_rules"] == 0
        assert stats["constraints"] == 0

    def test_index_file_python(self, graph, tmp_path: Path):
        """Test indexing a simple Python file."""
        py_file = tmp_path / "test_module.py"
        py_file.write_text("""
def hello_world():
    \"\"\"Say hello to the world.\"\"\"
    return "Hello, World!"

class Greeter:
    def greet(self, name: str) -> str:
        \"\"\"Greet someone by name.\"\"\"
        return f"Hello, {name}!"
""")

        result = graph.index_file(py_file)
        assert result["symbols_found"] >= 2  # hello_world + Greeter.greet

        stats = graph.stats()
        assert stats["files"] == 1
        assert stats["symbols"] >= 2

    def test_search_symbols(self, graph, tmp_path: Path):
        """Test full-text search of symbols."""
        py_file = tmp_path / "search_test.py"
        py_file.write_text("""
def process_payment(amount: float) -> bool:
    return True

def refund_payment(order_id: str) -> bool:
    return False
""")
        graph.index_file(py_file)

        results = graph.search_symbols("payment")
        assert len(results) >= 2
        names = [r["name"] for r in results]
        assert "process_payment" in names
        assert "refund_payment" in names

    def test_get_call_graph(self, graph, tmp_path: Path):
        """Test call graph traversal."""
        py_file = tmp_path / "calls_test.py"
        py_file.write_text("""
def helper():
    return 42

def caller():
    result = helper()
    return result * 2
""")
        graph.index_file(py_file)

        call_graph = graph.get_call_graph("caller", direction="callees", depth=1)
        assert "callees" in call_graph
        callee_names = [c["name"] for c in call_graph.get("callees", [])]
        assert "helper" in callee_names

    def test_analyze_context(self, graph, tmp_path: Path):
        """Test context debt analysis."""
        py_file = tmp_path / "analyze_test.py"
        py_file.write_text("""
def documented_func():
    \"\"\"This function has a docstring.\"\"\"
    pass

def undocumented_func():
    pass
""")
        graph.index_file(py_file)

        score = graph.analyze_context()
        assert score is not None
        assert 0 <= score.score <= 100
        assert score.file_count == 1
        assert score.symbol_count >= 2
