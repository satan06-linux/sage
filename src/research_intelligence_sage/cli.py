"""Command-line interface for Research Intelligence Sage."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .engine import run_preflight
from .github import GitHubResearch
from .receipts import ReceiptStore
from .web import WebInspector


def _print_json(value: object) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def _store_for_project(project: str | None) -> ReceiptStore:
    root = Path(project).resolve() if project else Path.cwd()
    return ReceiptStore(root / ".sage" / "receipts.sqlite3")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sage", description="Research before reasoning. Verify before execution."
    )
    parser.add_argument("--version", action="version", version=f"Sage {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    inspect = commands.add_parser("inspect-url", help="Inspect an accessible public webpage")
    inspect.add_argument("url")

    repos = commands.add_parser("find-repos", help="Discover public GitHub repositories")
    repos.add_argument("query")
    repos.add_argument("--limit", type=int, default=5)

    code = commands.add_parser(
        "search-code", help="Search public GitHub code (requires GITHUB_TOKEN)"
    )
    code.add_argument("query")
    code.add_argument("--limit", type=int, default=5)

    preflight = commands.add_parser("preflight", help="Research before a proposed implementation")
    preflight.add_argument("task")
    preflight.add_argument("--project", default=None)
    preflight.add_argument("--source-url", action="append", default=[])
    preflight.add_argument("--local-only", action="store_true")
    preflight.add_argument("--max-tokens", type=int, default=1800)
    preflight.add_argument("--repository-limit", type=int, default=5)

    receipt = commands.add_parser("show-receipt", help="Show a locally saved research receipt")
    receipt.add_argument("receipt_id")
    receipt.add_argument("--project", default=None)

    commands.add_parser("mcp", help="Start the optional MCP stdio server")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect-url":
            _print_json(WebInspector().inspect(args.url).to_dict())
        elif args.command == "find-repos":
            candidates = GitHubResearch(os.getenv("GITHUB_TOKEN")).search_repositories(
                args.query, args.limit
            )
            _print_json([candidate.to_dict() for candidate in candidates])
        elif args.command == "search-code":
            candidates = GitHubResearch(os.getenv("GITHUB_TOKEN")).search_code(
                args.query, args.limit
            )
            _print_json(candidates)
        elif args.command == "preflight":
            result = run_preflight(
                args.task,
                project_path=args.project,
                source_urls=args.source_url,
                local_only=args.local_only,
                max_tokens=args.max_tokens,
                repository_limit=args.repository_limit,
            )
            if args.project:
                receipt_id = _store_for_project(args.project).save(result)
                result["receipt_id"] = receipt_id
            _print_json(result)
        elif args.command == "show-receipt":
            result = _store_for_project(args.project).get(args.receipt_id)
            if result is None:
                print("Receipt not found", file=sys.stderr)
                return 1
            _print_json(result)
        elif args.command == "mcp":
            from .mcp_server import run_server

            run_server()
        return 0
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"sage: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
