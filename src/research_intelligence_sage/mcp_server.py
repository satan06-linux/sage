"""Optional MCP server. Install with: pip install '.[mcp]'"""

from __future__ import annotations

from pathlib import Path

from .engine import run_preflight
from .github import GitHubResearch
from .web import WebInspector


def run_server() -> None:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise RuntimeError("MCP support is optional; install with pip install '.[mcp]'") from exc

    server = FastMCP("Research Intelligence Sage")

    @server.tool()
    def sage_inspect_url(url: str) -> dict:
        """Inspect an accessible public HTTP(S) webpage and return source provenance."""
        return WebInspector().inspect(url).to_dict()

    @server.tool()
    def sage_find_related_repositories(query: str, limit: int = 5) -> list[dict]:
        """Find public GitHub repositories related to a research query."""
        return [
            item.to_dict()
            for item in GitHubResearch().search_repositories(query, limit=limit)
        ]

    @server.tool()
    def sage_preflight(task: str, project_path: str = ".", max_tokens: int = 1800) -> dict:
        """Research a task against local project paths and public repository metadata."""
        return run_preflight(task, project_path=Path(project_path), max_tokens=max_tokens)

    server.run(transport="stdio")
