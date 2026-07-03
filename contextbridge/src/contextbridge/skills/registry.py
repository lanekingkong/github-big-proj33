"""Skill Registry — the npm for Agent Skills.

Manages discovery, installation, versioning, and publishing of Agent Skills.
Skills are portable packages that teach AI agents how to perform specific tasks
within a given codebase context.

A Skill package contains:
- skill.yaml: metadata (name, version, description, author, dependencies)
- prompt.md: the skill prompt/instructions for the agent
- scripts/: optional executable scripts the agent can run
- context.yaml: context requirements (what knowledge graph entities are needed)
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class SkillStatus(str, Enum):
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    EXPERIMENTAL = "experimental"
    BROKEN = "broken"


@dataclass
class SkillMetadata:
    """Metadata for an Agent Skill package."""
    name: str
    version: str
    description: str
    author: str = "unknown"
    license: str = "MIT"
    status: SkillStatus = SkillStatus.ACTIVE
    dependencies: list[str] = field(default_factory=list)
    triggers: list[str] = field(default_factory=list)
    agent_compatibility: list[str] = field(default_factory=list)
    context_requirements: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    installed_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    install_path: str = ""
    checksum: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "author": self.author,
            "license": self.license,
            "status": self.status.value,
            "dependencies": self.dependencies,
            "triggers": self.triggers,
            "agent_compatibility": self.agent_compatibility,
            "context_requirements": self.context_requirements,
            "tags": self.tags,
            "installed_at": self.installed_at,
            "updated_at": self.updated_at,
        }


class SkillRegistry:
    """Local skill registry with installation, versioning, and discovery.

    Skills are stored in:
    - Project-level: .contextbridge/skills/
    - Global: ~/.contextbridge/skills/
    """

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = project_root or Path.cwd()
        self._local_dir = self.project_root / ".contextbridge" / "skills"
        self._global_dir = Path.home() / ".contextbridge" / "skills"
        self._local_dir.mkdir(parents=True, exist_ok=True)
        self._global_dir.mkdir(parents=True, exist_ok=True)
        self._registry_file = self._local_dir / "registry.json"
        self._skills: dict[str, SkillMetadata] = {}
        self._load()

    def _load(self) -> None:
        """Load the local skill registry from disk."""
        if self._registry_file.exists():
            try:
                data = json.loads(self._registry_file.read_text())
                for name, meta_dict in data.get("skills", {}).items():
                    meta_dict["status"] = SkillStatus(meta_dict.get("status", "active"))
                    self._skills[name] = SkillMetadata(**meta_dict)
            except Exception:
                pass

    def _save(self) -> None:
        """Persist the registry to disk."""
        data = {
            "version": 1,
            "updated_at": time.time(),
            "skills": {name: meta.to_dict() for name, meta in self._skills.items()},
        }
        self._registry_file.write_text(json.dumps(data, indent=2, ensure_ascii=False))

    def install(self, skill_path: Path) -> SkillMetadata:
        """Install a skill from a local directory or .cbridge package file.

        If the skill already exists, it will be updated if the version is newer.
        """
        if skill_path.is_file() and skill_path.suffix == ".cbridge":
            return self._install_from_package(skill_path)
        elif skill_path.is_dir():
            return self._install_from_directory(skill_path)
        else:
            raise ValueError(f"Invalid skill path: {skill_path}")

    def _install_from_directory(self, skill_dir: Path) -> SkillMetadata:
        """Install an unpackaged skill from a directory."""
        meta_file = skill_dir / "skill.yaml"
        if not meta_file.exists():
            raise FileNotFoundError(f"No skill.yaml found in {skill_dir}")

        import yaml
        with open(meta_file, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        name = data["name"]
        version = data.get("version", "0.1.0")

        # Check if already installed
        existing = self._skills.get(name)
        if existing and self._version_gte(existing.version, version):
            return existing  # Already up to date

        # Copy skill files to local registry
        dest = self._local_dir / name
        self._copy_tree(skill_dir, dest)

        # Read the prompt file for checksum
        prompt_file = dest / "prompt.md"
        checksum = ""
        if prompt_file.exists():
            checksum = hashlib.sha256(prompt_file.read_bytes()).hexdigest()[:16]

        meta = SkillMetadata(
            name=name,
            version=version,
            description=data.get("description", ""),
            author=data.get("author", "unknown"),
            license=data.get("license", "MIT"),
            status=SkillStatus(data.get("status", "active")),
            dependencies=data.get("dependencies", []),
            triggers=data.get("triggers", []),
            agent_compatibility=data.get("agent_compatibility", []),
            context_requirements=data.get("context_requirements", []),
            tags=data.get("tags", []),
            install_path=str(dest),
            checksum=checksum,
        )

        self._skills[name] = meta
        self._save()
        return meta

    def _install_from_package(self, package_path: Path) -> SkillMetadata:
        """Install a skill from a .cbridge package file."""
        import zipfile
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            with zipfile.ZipFile(package_path, "r") as zf:
                zf.extractall(tmpdir)
            return self._install_from_directory(Path(tmpdir))

    def uninstall(self, name: str) -> bool:
        """Remove a skill from the registry."""
        if name not in self._skills:
            return False

        meta = self._skills[name]
        if meta.install_path:
            import shutil
            install_path = Path(meta.install_path)
            if install_path.exists():
                shutil.rmtree(install_path, ignore_errors=True)

        del self._skills[name]
        self._save()
        return True

    def list(self, status: Optional[SkillStatus] = None) -> list[SkillMetadata]:
        """List all installed skills, optionally filtered by status."""
        skills = list(self._skills.values())
        if status:
            skills = [s for s in skills if s.status == status]
        return sorted(skills, key=lambda s: s.name)

    def get(self, name: str) -> Optional[SkillMetadata]:
        """Get a skill by name."""
        return self._skills.get(name)

    def search(self, query: str) -> list[SkillMetadata]:
        """Search installed skills by name, description, or tags."""
        q = query.lower()
        results = []
        for meta in self._skills.values():
            if (
                q in meta.name.lower()
                or q in meta.description.lower()
                or any(q in tag.lower() for tag in meta.tags)
            ):
                results.append(meta)
        return results

    def update(self, name: str, skill_path: Path) -> SkillMetadata:
        """Update an installed skill to a newer version."""
        if name not in self._skills:
            raise KeyError(f"Skill '{name}' is not installed")
        return self.install(skill_path)

    def get_prompt(self, name: str) -> Optional[str]:
        """Read the prompt.md content for a skill."""
        meta = self._skills.get(name)
        if not meta or not meta.install_path:
            return None

        prompt_file = Path(meta.install_path) / "prompt.md"
        if prompt_file.exists():
            return prompt_file.read_text(encoding="utf-8")
        return None

    def export(self, name: str, output_path: Path) -> Path:
        """Export a skill as a .cbridge package file."""
        meta = self._skills.get(name)
        if not meta or not meta.install_path:
            raise KeyError(f"Skill '{name}' not found")

        import zipfile

        output_path = output_path.with_suffix(".cbridge")
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
            install_dir = Path(meta.install_path)
            for file_path in install_dir.rglob("*"):
                if file_path.is_file():
                    arcname = str(file_path.relative_to(install_dir))
                    zf.write(file_path, arcname)

        return output_path

    def discover_builtin(self) -> list[str]:
        """Discover built-in skills shipped with ContextBridge."""
        import contextbridge

        pkg_dir = Path(contextbridge.__file__).parent.parent.parent
        builtin = pkg_dir / "skills"
        if builtin.exists():
            return [d.name for d in builtin.iterdir() if d.is_dir()]
        return []

    def install_builtin(self, name: str) -> Optional[SkillMetadata]:
        """Install a built-in skill."""
        import contextbridge

        pkg_dir = Path(contextbridge.__file__).parent.parent.parent
        skill_dir = pkg_dir / "skills" / name
        if skill_dir.exists():
            return self.install(skill_dir)
        return None

    # ── Helpers ────────────────────────────────────────────────────

    @staticmethod
    def _version_gte(v1: str, v2: str) -> bool:
        """Compare two semver strings: v1 >= v2."""
        def parse(v):
            try:
                return tuple(int(x) for x in v.split(".")[:3])
            except ValueError:
                return (0, 0, 0)
        return parse(v1) >= parse(v2)

    @staticmethod
    def _copy_tree(src: Path, dst: Path) -> None:
        """Copy directory tree from src to dst."""
        import shutil
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
