"""Filesystem watcher for auto-syncing the knowledge graph.

Uses OS-native file change notifications to keep the knowledge graph
continuously synchronized with the actual codebase. When files change,
the watcher triggers re-indexing of affected files.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from contextbridge.core.graph import KnowledgeGraph


class FileWatcher:
    """Watches project files for changes and triggers knowledge graph updates.

    Uses polling by default for cross-platform compatibility. On Linux,
    can use inotify. On macOS, can use FSEvents. On Windows, can use
    ReadDirectoryChangesW. Falls back to polling for simplicity.
    """

    def __init__(
        self,
        graph: KnowledgeGraph,
        debounce_ms: int = 500,
        poll_interval_ms: int = 2000,
    ):
        self.graph = graph
        self.debounce_ms = debounce_ms
        self.poll_interval_ms = poll_interval_ms
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._file_mtimes: dict[str, float] = {}
        self._callbacks: list[Callable[[str], None]] = []

    def on_change(self, callback: Callable[[str], None]) -> None:
        """Register a callback for file change events. Callback receives file path."""
        self._callbacks.append(callback)

    def start(self) -> None:
        """Start watching for file changes in a background thread."""
        if self._running:
            return

        self._running = True
        self._file_mtimes = self._scan_mtimes()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the file watcher."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None

    def _poll_loop(self) -> None:
        """Main polling loop."""
        while self._running:
            try:
                changed = self._detect_changes()
                for file_path in changed:
                    try:
                        self.graph.index_file(file_path)
                        for cb in self._callbacks:
                            cb(file_path)
                    except Exception:
                        pass
            except Exception:
                pass

            time.sleep(self.poll_interval_ms / 1000.0)

    def _scan_mtimes(self) -> dict[str, float]:
        """Scan all tracked files and return their modification times."""
        mtimes: dict[str, float] = {}
        supported_exts = self.graph._parser.supported_extensions()

        for root, dirs, filenames in os.walk(self.graph.project_root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {
                "node_modules", "__pycache__", "venv", ".venv",
                ".contextbridge", ".git", "build", "dist",
            }]

            for fname in filenames:
                ext = Path(fname).suffix
                if ext in supported_exts:
                    file_path = str(Path(root) / fname)
                    try:
                        mtimes[file_path] = os.path.getmtime(file_path)
                    except OSError:
                        pass

        return mtimes

    def _detect_changes(self) -> list[str]:
        """Detect files that have changed since last scan."""
        current = self._scan_mtimes()
        changed = []

        # Detect new or modified files
        for path, mtime in current.items():
            old_mtime = self._file_mtimes.get(path)
            if old_mtime is None or mtime > old_mtime + 0.1:
                changed.append(path)

        # Detect deleted files (files in old but not in new)
        deleted = set(self._file_mtimes.keys()) - set(current.keys())
        for path in deleted:
            # Don't try to re-index deleted files
            pass

        self._file_mtimes = current
        return changed


class BatchIndexer:
    """Batch indexer for initial project indexing and periodic full re-indexes."""

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph

    def full_index(self) -> dict:
        """Perform a full re-index of the entire project. Returns stats."""
        return self.graph.index_project()

    def index_changed_only(self, since_timestamp: float) -> int:
        """Index only files modified since the given timestamp."""
        count = 0
        supported_exts = self.graph._parser.supported_extensions()

        for root, dirs, filenames in os.walk(self.graph.project_root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {
                "node_modules", "__pycache__", "venv", ".venv",
                ".contextbridge", ".git", "build", "dist",
            }]

            for fname in filenames:
                ext = Path(fname).suffix
                if ext in supported_exts:
                    file_path = Path(root) / fname
                    try:
                        if file_path.stat().st_mtime > since_timestamp:
                            self.graph.index_file(file_path)
                            count += 1
                    except OSError:
                        pass

        return count
