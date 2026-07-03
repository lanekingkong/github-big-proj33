"""ContextBridge CLI — the command-line interface for managing AI context.

Usage:
    contextbridge init          Initialize ContextBridge in the current project
    contextbridge index         Index the current project into the knowledge graph
    contextbridge extract       Extract business rules from the codebase
    contextbridge analyze       Run context debt analysis
    contextbridge serve         Start the MCP server for AI agent integration
    contextbridge skill         Manage Agent Skills (list, install, compile)
    contextbridge gate          Run AI code quality gate on a file
    contextbridge watch         Start the file watcher for auto-sync
    contextbridge stats         Show knowledge graph statistics
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from contextbridge.core.graph import KnowledgeGraph
from contextbridge.core.analyzer import ContextAnalyzer
from contextbridge.skills.registry import SkillRegistry, SkillStatus
from contextbridge.skills.compiler import SkillCompiler
from contextbridge.agents.mcp_server import MCPServer
from contextbridge.agents.gate import QualityGate
from contextbridge.storage.watcher import FileWatcher, BatchIndexer

app = typer.Typer(
    name="contextbridge",
    help="Bridge the gap between AI tools and your codebase context.",
    no_args_is_help=True,
)

console = Console()

# ── Shared state ──────────────────────────────────────────────────

_project_graph: Optional[KnowledgeGraph] = None


def _get_graph() -> KnowledgeGraph:
    global _project_graph
    if _project_graph is None:
        _project_graph = KnowledgeGraph(Path.cwd())
        _project_graph.initialize()
    return _project_graph


# ── Commands ──────────────────────────────────────────────────────

@app.command()
def init(
    path: str = typer.Argument(".", help="Project root directory"),
    force: bool = typer.Option(False, "--force", "-f", help="Re-initialize even if already initialized"),
):
    """Initialize ContextBridge in a project directory."""
    project_root = Path(path).resolve()
    bridge_dir = project_root / ".contextbridge"

    if bridge_dir.exists() and not force:
        console.print(f"[yellow]ContextBridge already initialized at {project_root}[/yellow]")
        console.print("[dim]Use --force to re-initialize[/dim]")
        return

    bridge_dir.mkdir(parents=True, exist_ok=True)
    (bridge_dir / "config.yaml").write_text(
        "version: 1\nlanguage: auto\nwatch: true\n", encoding="utf-8"
    )

    # Initialize the knowledge graph
    graph = KnowledgeGraph(project_root)
    graph.initialize()

    console.print(f"[bold green]✓[/bold green] ContextBridge initialized at [bold]{project_root}[/bold]")
    console.print(f"  Knowledge graph: {graph._db_path}")
    console.print(f"  Skills directory: {bridge_dir / 'skills'}")

    stats = graph.stats()
    console.print(f"  Schema version: {KnowledgeGraph.SCHEMA_VERSION}")
    console.print(f"  DB size: {stats['db_size_mb']} MB")


@app.command()
def index(
    path: str = typer.Option(".", "--path", "-p", help="Project root directory"),
    full: bool = typer.Option(False, "--full", "-f", help="Force full re-index"),
):
    """Index project source files into the knowledge graph."""
    project_root = Path(path).resolve()
    graph = KnowledgeGraph(project_root)
    graph.initialize()

    with Progress(
        SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console
    ) as progress:
        progress.add_task("Indexing project files...", total=None)
        stats = graph.index_project()

    console.print(f"[bold green]✓[/bold green] Indexing complete")
    table = Table(title="Index Results")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")
    table.add_row("Files indexed", str(stats["files_indexed"]))
    table.add_row("Symbols found", str(stats["symbols_found"]))
    table.add_row("Relationships built", str(stats["relationships_built"]))
    console.print(table)


@app.command()
def extract(
    path: str = typer.Option(".", "--path", "-p", help="Project root directory"),
    output: str = typer.Option("", "--output", "-o", help="Output file path for rules"),
):
    """Extract business rules and architecture constraints from code."""
    from contextbridge.core.extractor import ContextExtractor

    project_root = Path(path).resolve()
    extractor = ContextExtractor()

    all_rules = []
    supported_exts = [".py", ".js", ".ts", ".java", ".go", ".rs"]

    for root, dirs, filenames in os.walk(project_root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {
            "node_modules", "__pycache__", "venv", ".venv", ".git", ".contextbridge",
        }]

        for fname in filenames:
            ext = Path(fname).suffix
            if ext in supported_exts:
                file_path = Path(root) / fname
                try:
                    rules = extractor.extract_from_file(file_path)
                    all_rules.extend(rules)
                except Exception:
                    pass

    # Also extract from config files
    for config_file in project_root.rglob("*.yaml"):
        try:
            all_rules.extend(extractor.extract_from_config(config_file))
        except Exception:
            pass
    for config_file in project_root.rglob("*.yml"):
        try:
            all_rules.extend(extractor.extract_from_config(config_file))
        except Exception:
            pass

    if output:
        output_path = Path(output)
        rules_data = [r.to_dict() for r in all_rules]
        output_path.write_text(json.dumps(rules_data, indent=2, ensure_ascii=False), encoding="utf-8")
        console.print(f"[bold green]✓[/bold green] Exported {len(all_rules)} rules to {output_path}")
    else:
        console.print(f"[bold green]✓[/bold green] Extracted {len(all_rules)} business rules")
        for rule in all_rules[:20]:
            icon = {"critical": "🔴", "high": "🟡", "medium": "🟠", "low": "🔵", "info": "⚪"}.get(
                rule.severity.value, "⚪"
            )
            console.print(f"  {icon} [{rule.severity.value.upper()}] {rule.description[:80]}")


@app.command()
def analyze(
    path: str = typer.Option(".", "--path", "-p", help="Project root directory"),
):
    """Run context debt analysis on the project."""
    graph = KnowledgeGraph(Path(path).resolve())
    graph.initialize()

    # Index first if not already done
    if graph.stats()["files"] == 0:
        console.print("[yellow]No files indexed. Running index first...[/yellow]")
        graph.index_project()

    score = graph.analyze_context()

    # Display results
    color = "green" if score.score >= 70 else "yellow" if score.score >= 50 else "red"
    console.print(Panel(
        f"[bold {color}]{score.grade}[/bold {color}] — {score.score}/100",
        title="ContextBridge Analysis",
    ))

    table = Table(title="Details")
    table.add_column("Metric", style="cyan")
    table.add_column("Value")
    table.add_row("Files", str(score.file_count))
    table.add_row("Symbols", str(score.symbol_count))
    table.add_row("Documented", str(score.documented_symbols))
    table.add_row("Documentation Ratio", f"{score.documentation_ratio:.0%}")
    table.add_row("Business Rules Found", str(score.business_rules_found))
    console.print(table)

    if score.gaps:
        console.print("\n[bold yellow]Context Gaps:[/bold yellow]")
        for gap in score.gaps:
            console.print(f"  [{gap.severity.upper()}] {gap.description}")

    if score.recommendations:
        console.print("\n[bold green]Recommendations:[/bold green]")
        for rec in score.recommendations:
            console.print(f"  • {rec}")


@app.command()
def serve(
    path: str = typer.Option(".", "--path", "-p", help="Project root directory"),
    port: int = typer.Option(8765, "--port", help="Port to listen on"),
):
    """Start the MCP server for AI agent integration."""
    import os

    server = MCPServer(Path(path).resolve())

    console.print(f"[bold green]ContextBridge MCP Server[/bold green]")
    console.print(f"  Project: {server.project_root}")
    console.print(f"  Protocol: {MCPServer.PROTOCOL_VERSION}")
    console.print(f"  Port: {port}")
    console.print(f"  Tools: {len(server.list_tools())} loaded")
    console.print("\n[dim]Waiting for MCP connections... Press Ctrl+C to stop.[/dim]")

    try:
        # In a real implementation, this would start an HTTP/SSE or stdio server
        # Here we just keep the process alive for integration testing
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        console.print("\n[dim]Shutting down...[/dim]")
        server.shutdown()


@app.command()
def skill(
    action: str = typer.Argument(..., help="Action: list, install, compile, uninstall"),
    name: str = typer.Option("", "--name", "-n", help="Skill name"),
    path: str = typer.Option("", "--path", "-p", help="Skill path or output path"),
):
    """Manage Agent Skills."""
    registry = SkillRegistry(Path.cwd())

    if action == "list":
        skills = registry.list()
        if not skills:
            console.print("[yellow]No skills installed.[/yellow]")
            console.print("[dim]Run 'contextbridge skill compile' to generate skills.[/dim]")
            return

        table = Table(title="Installed Skills")
        table.add_column("Name", style="cyan")
        table.add_column("Version")
        table.add_column("Status")
        table.add_column("Description")
        for s in skills:
            table.add_row(s.name, s.version, s.status.value, s.description[:50])
        console.print(table)

    elif action == "install":
        if not path:
            console.print("[red]--path is required for install[/red]")
            return
        meta = registry.install(Path(path))
        console.print(f"[bold green]✓[/bold green] Installed skill: {meta.name} v{meta.version}")

    elif action == "compile":
        graph = _get_graph()
        compiler = SkillCompiler(graph)

        output_dir = Path(path) if path else Path.cwd() / ".contextbridge" / "generated_skills"
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            progress.add_task("Compiling skills from knowledge graph...", total=None)
            skill_paths = compiler.compile_all(output_dir)

        console.print(f"[bold green]✓[/bold green] Compiled {len(skill_paths)} skills to {output_dir}")
        for sp in skill_paths:
            console.print(f"  • {sp.name}")

    elif action == "uninstall":
        if not name:
            console.print("[red]--name is required for uninstall[/red]")
            return
        if registry.uninstall(name):
            console.print(f"[bold green]✓[/bold green] Uninstalled skill: {name}")
        else:
            console.print(f"[yellow]Skill '{name}' not found[/yellow]")


@app.command()
def gate(
    file: str = typer.Argument(..., help="File to check"),
    language: str = typer.Option("auto", "--language", "-l", help="Programming language"),
):
    """Run AI code quality gate on a file."""
    file_path = Path(file)
    if not file_path.exists():
        console.print(f"[red]File not found: {file}[/red]")
        return

    code = file_path.read_text(encoding="utf-8", errors="replace")

    if language == "auto":
        lang = file_path.suffix.lstrip(".")
        if lang in ("py", "pyi"):
            language = "python"
        elif lang in ("js", "jsx", "mjs", "cjs"):
            language = "javascript"
        elif lang in ("ts", "tsx"):
            language = "typescript"

    graph = _get_graph()
    gate = QualityGate(graph)
    result = gate.check(code, str(file_path), language)

    color = "green" if result["overall"] == "pass" else "yellow" if result["overall"] == "warn" else "red"
    console.print(Panel(
        f"[bold {color}]{result['overall'].upper()}[/bold {color}]",
        title=f"Quality Gate: {file_path.name}",
    ))

    for check in result["checks"]:
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}.get(check["status"], "?")
        color = {"pass": "green", "warn": "yellow", "fail": "red"}.get(check["status"], "white")
        console.print(f"  [{color}]{icon} {check['check']}[/{color}]")
        if check["detail"]:
            console.print(f"    [dim]{check['detail']}[/dim]")

    console.print(f"\n[dim]Pass: {result['summary']['pass']}  "
                  f"Warn: {result['summary']['warn']}  "
                  f"Fail: {result['summary']['fail']}[/dim]")


@app.command()
def watch(
    path: str = typer.Option(".", "--path", "-p", help="Project root directory"),
):
    """Start the file watcher for continuous knowledge graph sync."""
    graph = KnowledgeGraph(Path(path).resolve())
    graph.initialize()

    watcher = FileWatcher(graph)

    def on_change(file_path: str):
        console.print(f"[dim]  ⟳ {file_path}[/dim]")

    watcher.on_change(on_change)

    console.print(f"[bold green]File Watcher[/bold green]")
    console.print(f"  Project: {graph.project_root}")
    console.print(f"  Mode: polling (every {watcher.poll_interval_ms}ms)")
    console.print("\n[dim]Watching for changes... Press Ctrl+C to stop.[/dim]")

    try:
        watcher.start()
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        console.print("\n[dim]Stopping watcher...[/dim]")
        watcher.stop()


@app.command()
def stats(
    path: str = typer.Option(".", "--path", "-p", help="Project root directory"),
):
    """Show knowledge graph statistics."""
    graph = KnowledgeGraph(Path(path).resolve())
    graph.initialize()

    stats = graph.stats()

    table = Table(title="Knowledge Graph Statistics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")
    table.add_row("Files indexed", str(stats["files"]))
    table.add_row("Symbols tracked", str(stats["symbols"]))
    table.add_row("Relationships", str(stats["relationships"]))
    table.add_row("Business rules", str(stats["business_rules"]))
    table.add_row("Architecture constraints", str(stats["constraints"]))
    table.add_row("DB size", f"{stats['db_size_mb']} MB")
    console.print(table)

    summary = graph.get_symbols_summary()
    if summary.get("by_kind"):
        console.print("\n[bold]Symbols by Kind:[/bold]")
        for kind, count in sorted(summary["by_kind"].items(), key=lambda x: -x[1]):
            console.print(f"  {kind}: {count}")


def main():
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
