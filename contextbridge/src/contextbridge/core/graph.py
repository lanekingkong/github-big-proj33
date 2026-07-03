"""Core knowledge graph engine — builds semantic code knowledge graphs.

The KnowledgeGraph is the heart of ContextBridge. It ingests parsed code symbols
and relationships, stores them in a local SQLite database with FTS5 full-text
search, and exposes graph queries for AI agents via MCP protocol.

Design principles:
- 100% local: no cloud dependency, no API keys, data never leaves the machine
- Auto-sync: native OS file watchers keep the graph fresh on every file change
- FTS5: full-text search for natural language code queries
- Relationship tracking: call graphs, import chains, inheritance hierarchies
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from contextbridge.core.parser import CodeParser, SymbolInfo, Relationship
from contextbridge.core.extractor import BusinessRule, ArchitectureConstraint
from contextbridge.core.analyzer import ContextAnalyzer, ContextScore


class KnowledgeGraph:
    """Semantic code knowledge graph backed by SQLite + FTS5.

    Stores:
    - Symbols (functions, classes, methods, types, interfaces)
    - Relationships (calls, imports, inheritance, composition)
    - Files (with language detection and metadata)
    - Business rules (extracted from comments, decorators, configs)
    - Architecture constraints (layer violations, dependency rules)
    """

    SCHEMA_VERSION = 2

    def __init__(self, project_root: str | Path):
        self.project_root = Path(project_root).resolve()
        self._db_dir = self.project_root / ".contextbridge"
        self._db_dir.mkdir(exist_ok=True, parents=True)
        self._db_path = self._db_dir / "graph.db"
        self._lock = threading.Lock()
        self._conn: Optional[sqlite3.Connection] = None
        self._parser = CodeParser()
        self._analyzer = ContextAnalyzer()

    # ── Database Lifecycle ──────────────────────────────────────────

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(
                str(self._db_path), check_same_thread=False
            )
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA foreign_keys=ON")
        return self._conn

    def initialize(self) -> None:
        """Create all tables and indices. Idempotent."""
        conn = self._get_conn()
        with self._lock:
            conn.executescript(self._schema_sql())
            conn.commit()

    def _schema_sql(self) -> str:
        return f"""
        CREATE TABLE IF NOT EXISTS _meta (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        INSERT OR REPLACE INTO _meta (key, value) VALUES ('schema_version', '{self.SCHEMA_VERSION}');

        CREATE TABLE IF NOT EXISTS files (
            id TEXT PRIMARY KEY,
            path TEXT UNIQUE NOT NULL,
            language TEXT NOT NULL,
            last_indexed REAL NOT NULL,
            file_hash TEXT NOT NULL,
            line_count INTEGER DEFAULT 0,
            size_bytes INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS symbols (
            id TEXT PRIMARY KEY,
            file_id TEXT NOT NULL REFERENCES files(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            signature TEXT,
            start_line INTEGER,
            end_line INTEGER,
            docstring TEXT,
            decorators TEXT,
            visibility TEXT DEFAULT 'public',
            exported INTEGER DEFAULT 1,
            metadata TEXT
        );

        CREATE TABLE IF NOT EXISTS relationships (
            id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
            target_id TEXT NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
            rel_type TEXT NOT NULL,
            context TEXT,
            metadata TEXT
        );

        CREATE TABLE IF NOT EXISTS business_rules (
            id TEXT PRIMARY KEY,
            symbol_id TEXT REFERENCES symbols(id) ON DELETE SET NULL,
            file_id TEXT REFERENCES files(id) ON DELETE CASCADE,
            rule_type TEXT NOT NULL,
            description TEXT NOT NULL,
            severity TEXT DEFAULT 'info',
            source TEXT,
            confidence REAL DEFAULT 0.5,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS architecture_constraints (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            constraint_type TEXT NOT NULL,
            description TEXT NOT NULL,
            layer_from TEXT,
            layer_to TEXT,
            allowed INTEGER DEFAULT 0,
            enforced INTEGER DEFAULT 1,
            metadata TEXT
        );

        CREATE TABLE IF NOT EXISTS context_scores (
            id TEXT PRIMARY KEY,
            file_id TEXT REFERENCES files(id) ON DELETE CASCADE,
            score REAL NOT NULL,
            gaps TEXT,
            recommendations TEXT,
            evaluated_at REAL NOT NULL
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS symbols_fts USING fts5(
            name, kind, signature, docstring, content='symbols', content_rowid='rowid'
        );

        CREATE TRIGGER IF NOT EXISTS symbols_ai AFTER INSERT ON symbols BEGIN
            INSERT INTO symbols_fts(rowid, name, kind, signature, docstring)
            VALUES (new.rowid, new.name, new.kind, new.signature, new.docstring);
        END;

        CREATE TRIGGER IF NOT EXISTS symbols_ad AFTER DELETE ON symbols BEGIN
            INSERT INTO symbols_fts(symbols_fts, rowid, name, kind, signature, docstring)
            VALUES ('delete', old.rowid, old.name, old.kind, old.signature, old.docstring);
        END;

        CREATE TRIGGER IF NOT EXISTS symbols_au AFTER UPDATE ON symbols BEGIN
            INSERT INTO symbols_fts(symbols_fts, rowid, name, kind, signature, docstring)
            VALUES ('delete', old.rowid, old.name, old.kind, old.signature, old.docstring);
            INSERT INTO symbols_fts(rowid, name, kind, signature, docstring)
            VALUES (new.rowid, new.name, new.kind, new.signature, new.docstring);
        END;

        CREATE INDEX IF NOT EXISTS idx_symbols_file ON symbols(file_id);
        CREATE INDEX IF NOT EXISTS idx_symbols_name ON symbols(name);
        CREATE INDEX IF NOT EXISTS idx_symbols_kind ON symbols(kind);
        CREATE INDEX IF NOT EXISTS idx_rel_source ON relationships(source_id);
        CREATE INDEX IF NOT EXISTS idx_rel_target ON relationships(target_id);
        CREATE INDEX IF NOT EXISTS idx_rel_type ON relationships(rel_type);
        CREATE INDEX IF NOT EXISTS idx_rules_file ON business_rules(file_id);
        CREATE INDEX IF NOT EXISTS idx_rules_severity ON business_rules(severity);
        """

    # ── Indexing ────────────────────────────────────────────────────

    def index_file(self, file_path: str | Path) -> list[SymbolInfo]:
        """Parse a single file and insert its symbols into the graph.

        Returns the list of extracted symbols. Auto-skips unsupported languages.
        """
        file_path = Path(file_path)
        if not self._parser.supports(file_path):
            return []

        conn = self._get_conn()
        symbols = self._parser.parse(file_path)

        with self._lock:
            file_id = self._upsert_file(conn, file_path)
            self._upsert_symbols(conn, file_id, symbols)
            self._build_relationships(conn, symbols)
            conn.commit()

        return symbols

    def index_project(self, extensions: Optional[list[str]] = None) -> dict:
        """Index all supported source files in the project.

        Returns statistics: {files_indexed, symbols_found, relationships_built}
        """
        stats = {"files_indexed": 0, "symbols_found": 0, "relationships_built": 0}

        supported_exts = extensions or self._parser.supported_extensions()
        for root, dirs, filenames in os.walk(self.project_root):
            # Skip hidden and common non-source directories
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {
                "node_modules", "__pycache__", "venv", ".venv", "build",
                "dist", ".git", "target", "vendor", ".contextbridge"
            }]

            for fname in filenames:
                ext = Path(fname).suffix
                if ext not in supported_exts:
                    continue
                file_path = Path(root) / fname
                try:
                    symbols = self.index_file(file_path)
                    stats["files_indexed"] += 1
                    stats["symbols_found"] += len(symbols)
                except Exception:
                    continue

        # Count relationships
        conn = self._get_conn()
        row = conn.execute("SELECT COUNT(*) FROM relationships").fetchone()
        stats["relationships_built"] = row[0] if row else 0

        return stats

    def _upsert_file(self, conn: sqlite3.Connection, file_path: Path) -> str:
        import hashlib
        rel_path = str(file_path.relative_to(self.project_root))
        file_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()
        language = self._parser.detect_language(file_path)
        line_count = len(file_path.read_text(encoding="utf-8", errors="replace").splitlines())
        size = file_path.stat().st_size

        row = conn.execute(
            "SELECT id FROM files WHERE path = ?", (rel_path,)
        ).fetchone()
        fid = row[0] if row else str(uuid.uuid4())
        conn.execute(
            """INSERT OR REPLACE INTO files (id, path, language, last_indexed, file_hash, line_count, size_bytes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (fid, rel_path, language, time.time(), file_hash, line_count, size),
        )
        return fid

    def _upsert_symbols(self, conn: sqlite3.Connection, file_id: str, symbols: list[SymbolInfo]) -> None:
        conn.execute("DELETE FROM symbols WHERE file_id = ?", (file_id,))
        for sym in symbols:
            sym_id = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO symbols (id, file_id, name, kind, signature, start_line, end_line,
                       docstring, decorators, visibility, exported, metadata)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    sym_id, file_id, sym.name, sym.kind.value, sym.signature,
                    sym.start_line, sym.end_line, sym.docstring,
                    ",".join(sym.decorators) if sym.decorators else None,
                    sym.visibility, 1 if sym.exported else 0,
                    sym.metadata_json(),
                ),
            )

    def _build_relationships(self, conn: sqlite3.Connection, symbols: list[SymbolInfo]) -> None:
        for sym in symbols:
            for rel in sym.relationships:
                source_row = conn.execute(
                    "SELECT id FROM symbols WHERE name = ?", (sym.name,)
                ).fetchone()
                target_row = conn.execute(
                    "SELECT id FROM symbols WHERE name = ?", (rel.target,)
                ).fetchone()
                if source_row and target_row:
                    rid = str(uuid.uuid4())
                    conn.execute(
                        """INSERT OR IGNORE INTO relationships (id, source_id, target_id, rel_type, context)
                           VALUES (?, ?, ?, ?, ?)""",
                        (rid, source_row[0], target_row[0], rel.rel_type.value, rel.context),
                    )

    # ── Query Interface ─────────────────────────────────────────────

    def search_symbols(self, query: str, kind: Optional[str] = None, limit: int = 50) -> list[dict]:
        """Full-text search for symbols matching the query."""
        conn = self._get_conn()
        sql = """
            SELECT s.id, s.name, s.kind, s.signature, s.docstring, s.file_id, f.path
            FROM symbols_fts ft
            JOIN symbols s ON ft.rowid = s.rowid
            JOIN files f ON s.file_id = f.id
            WHERE symbols_fts MATCH ?
        """
        params: list = [query]
        if kind:
            sql += " AND s.kind = ?"
            params.append(kind)
        sql += f" LIMIT {limit}"

        rows = conn.execute(sql, params).fetchall()
        return [
            {
                "id": r[0], "name": r[1], "kind": r[2], "signature": r[3],
                "docstring": r[4], "file_id": r[5], "file_path": r[6],
            }
            for r in rows
        ]

    def get_call_graph(self, symbol_name: str, direction: str = "both", depth: int = 3) -> dict:
        """Get the call graph for a symbol (callers, callees, or both)."""
        conn = self._get_conn()
        result = {"symbol": symbol_name, "callers": [], "callees": []}

        if direction in ("callers", "both"):
            rows = conn.execute("""
                WITH RECURSIVE caller_chain(id, name, kind, depth) AS (
                    SELECT s.id, s.name, s.kind, 0 FROM symbols s WHERE s.name = ?
                    UNION ALL
                    SELECT s.id, s.name, s.kind, cc.depth + 1
                    FROM symbols s
                    JOIN relationships r ON r.source_id = s.id
                    JOIN caller_chain cc ON r.target_id = cc.id
                    WHERE r.rel_type = 'calls' AND cc.depth < ?
                )
                SELECT DISTINCT name, kind, depth FROM caller_chain WHERE depth > 0
            """, (symbol_name, depth)).fetchall()
            result["callers"] = [{"name": r[0], "kind": r[1], "depth": r[2]} for r in rows]

        if direction in ("callees", "both"):
            rows = conn.execute("""
                WITH RECURSIVE callee_chain(id, name, kind, depth) AS (
                    SELECT s.id, s.name, s.kind, 0 FROM symbols s WHERE s.name = ?
                    UNION ALL
                    SELECT s.id, s.name, s.kind, cc.depth + 1
                    FROM symbols s
                    JOIN relationships r ON r.target_id = s.id
                    JOIN callee_chain cc ON r.source_id = cc.id
                    WHERE r.rel_type = 'calls' AND cc.depth < ?
                )
                SELECT DISTINCT name, kind, depth FROM callee_chain WHERE depth > 0
            """, (symbol_name, depth)).fetchall()
            result["callees"] = [{"name": r[0], "kind": r[1], "depth": r[2]} for r in rows]

        return result

    def get_import_chain(self, module_name: str) -> list[dict]:
        """Trace where a module is imported and what it imports."""
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT s.name, s.kind, f.path, r.rel_type
            FROM relationships r
            JOIN symbols s ON r.source_id = s.id OR r.target_id = s.id
            JOIN files f ON s.file_id = f.id
            WHERE r.rel_type = 'imports' AND (s.name = ?)
        """, (module_name,)).fetchall()
        return [{"name": r[0], "kind": r[1], "file": r[2], "direction": r[3]} for r in rows]

    # ── Context Analysis ────────────────────────────────────────────

    def analyze_context(self) -> ContextScore:
        """Run context debt analysis on the entire project.

        Returns a ContextScore with gaps and recommendations.
        """
        conn = self._get_conn()
        file_count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        symbol_count = conn.execute("SELECT COUNT(*) FROM symbols").fetchone()[0]
        rule_count = conn.execute("SELECT COUNT(*) FROM business_rules").fetchone()[0]

        return self._analyzer.evaluate(
            self.project_root, file_count, symbol_count, rule_count,
            self.get_symbols_summary(),
        )

    def get_symbols_summary(self) -> dict:
        """Get a high-level summary of the codebase."""
        conn = self._get_conn()
        by_kind = conn.execute(
            "SELECT kind, COUNT(*) FROM symbols GROUP BY kind ORDER BY COUNT(*) DESC"
        ).fetchall()
        by_lang = conn.execute(
            "SELECT f.language, COUNT(s.id) FROM symbols s JOIN files f ON s.file_id = f.id GROUP BY f.language"
        ).fetchall()

        return {
            "total_symbols": sum(r[1] for r in by_kind),
            "by_kind": {r[0]: r[1] for r in by_kind},
            "by_language": {r[0]: r[1] for r in by_lang},
        }

    def get_business_rules(self, severity: Optional[str] = None) -> list[dict]:
        """Retrieve extracted business rules."""
        conn = self._get_conn()
        sql = """
            SELECT br.id, br.rule_type, br.description, br.severity, br.confidence,
                   s.name as symbol_name, f.path as file_path, br.created_at
            FROM business_rules br
            LEFT JOIN symbols s ON br.symbol_id = s.id
            LEFT JOIN files f ON br.file_id = f.id
        """
        params: list = []
        if severity:
            sql += " WHERE br.severity = ?"
            params.append(severity)
        sql += " ORDER BY br.confidence DESC"

        rows = conn.execute(sql, params).fetchall()
        return [
            {
                "id": r[0], "type": r[1], "description": r[2], "severity": r[3],
                "confidence": r[4], "symbol": r[5], "file": r[6], "created_at": r[7],
            }
            for r in rows
        ]

    def update_business_rule(self, rule_id: str, updates: dict) -> None:
        """Update a business rule's properties."""
        conn = self._get_conn()
        with self._lock:
            for key, value in updates.items():
                conn.execute(
                    f"UPDATE business_rules SET {key} = ?, updated_at = ? WHERE id = ?",
                    (value, time.time(), rule_id),
                )
            conn.commit()

    # ── Statistics ──────────────────────────────────────────────────

    def stats(self) -> dict:
        """Return comprehensive graph statistics."""
        conn = self._get_conn()
        return {
            "files": conn.execute("SELECT COUNT(*) FROM files").fetchone()[0],
            "symbols": conn.execute("SELECT COUNT(*) FROM symbols").fetchone()[0],
            "relationships": conn.execute("SELECT COUNT(*) FROM relationships").fetchone()[0],
            "business_rules": conn.execute("SELECT COUNT(*) FROM business_rules").fetchone()[0],
            "constraints": conn.execute("SELECT COUNT(*) FROM architecture_constraints").fetchone()[0],
            "db_size_mb": round(self._db_path.stat().st_size / (1024 * 1024), 2) if self._db_path.exists() else 0,
        }

    def close(self) -> None:
        """Close the database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None
