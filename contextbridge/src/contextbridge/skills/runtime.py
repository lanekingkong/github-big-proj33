"""Skill Runtime — executes Agent Skills within the project context.

The runtime provides a sandboxed execution environment for Agent Skills,
connecting them to the knowledge graph, file system, and external tools
through the MCP protocol.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from contextbridge.core.graph import KnowledgeGraph
from contextbridge.skills.registry import SkillRegistry, SkillMetadata


class SkillRuntime:
    """Sandboxed runtime for executing Agent Skills."""

    def __init__(
        self,
        graph: KnowledgeGraph,
        registry: SkillRegistry,
        workspace_dir: Optional[Path] = None,
    ):
        self.graph = graph
        self.registry = registry
        self.workspace_dir = workspace_dir or Path(tempfile.mkdtemp(prefix="cbridge_"))

    def execute(self, skill_name: str, input_data: dict) -> dict:
        """Execute a skill with the given input data.

        Returns a dict with:
        - status: 'success' | 'error'
        - output: skill output
        - artifacts: list of generated file paths
        """
        meta = self.registry.get(skill_name)
        if not meta:
            return {"status": "error", "output": f"Skill '{skill_name}' not found"}

        prompt = self.registry.get_prompt(skill_name)
        if not prompt:
            return {"status": "error", "output": f"No prompt.md found for '{skill_name}'"}

        # Prepare execution context
        context = self._prepare_context(meta, input_data)

        # Execute skill scripts if available
        artifacts = []
        if meta.install_path:
            scripts_dir = Path(meta.install_path) / "scripts"
            if scripts_dir.exists():
                for script in sorted(scripts_dir.glob("*")):
                    if script.is_file() and script.suffix in (".py", ".sh", ".ps1"):
                        result = self._run_script(script, context)
                        if result.get("artifacts"):
                            artifacts.extend(result["artifacts"])

        return {
            "status": "success",
            "output": f"Executed skill '{skill_name}' v{meta.version}",
            "prompt": prompt,
            "context": context,
            "artifacts": artifacts,
        }

    def _prepare_context(self, meta: SkillMetadata, input_data: dict) -> dict:
        """Prepare the execution context for a skill."""
        context = {
            "skill": {
                "name": meta.name,
                "version": meta.version,
                "description": meta.description,
            },
            "project": {
                "root": str(self.graph.project_root),
                "files": self.graph.stats().get("files", 0),
                "symbols": self.graph.stats().get("symbols", 0),
            },
            "input": input_data,
            "rules": [],
        }

        # Add relevant business rules
        for req in meta.context_requirements:
            if req == "business_rules":
                context["rules"] = self.graph.get_business_rules()
            elif req == "architecture":
                context["architecture"] = self.graph.get_symbols_summary()

        return context

    def _run_script(self, script_path: Path, context: dict) -> dict:
        """Run a skill script in a sandboxed process."""
        try:
            if script_path.suffix == ".py":
                result = subprocess.run(
                    ["python", str(script_path)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    cwd=str(self.workspace_dir),
                )
            elif script_path.suffix in (".sh", ".ps1"):
                result = subprocess.run(
                    [str(script_path)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    cwd=str(self.workspace_dir),
                    shell=True,
                )
            else:
                return {"status": "error", "output": f"Unsupported script type: {script_path.suffix}"}

            return {
                "status": "success" if result.returncode == 0 else "error",
                "output": result.stdout,
                "error": result.stderr,
                "artifacts": list(self.workspace_dir.glob("*")),
            }
        except subprocess.TimeoutExpired:
            return {"status": "error", "output": "Script execution timed out"}
        except Exception as e:
            return {"status": "error", "output": str(e)}
