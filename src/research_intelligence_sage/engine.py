"""Research orchestration and conservative preflight recommendations."""

from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .context import compile_context_packet
from .github import GitHubResearch, GitHubSearchError, query_from_task
from .project import inspect_project
from .web import SourceFetchError, WebInspector


def run_preflight(
    task: str,
    *,
    project_path: str | Path | None = None,
    source_urls: list[str] | None = None,
    local_only: bool = False,
    max_tokens: int = 1800,
    repository_limit: int = 5,
) -> dict[str, Any]:
    """Research a task without uploading local project source files.

    Repository search receives only a short keyword query derived from the task.
    Local paths and source excerpts remain on the caller's machine and in its local receipt.
    """
    cleaned_task = " ".join(task.split()).strip()
    if not cleaned_task:
        raise ValueError("Task must not be empty")
    if not 100 <= max_tokens <= 20_000:
        raise ValueError("max_tokens must be between 100 and 20000")
    if not 1 <= repository_limit <= 30:
        raise ValueError("repository_limit must be between 1 and 30")
    if source_urls and len(source_urls) > 5:
        raise ValueError("At most five explicit source URLs may be inspected per preflight")

    evidence: list[dict[str, Any]] = []
    local_matches: list[dict[str, Any]] = []
    repositories: list[dict[str, Any]] = []
    code_candidates: list[dict[str, str]] = []
    errors: list[dict[str, str]] = []

    if project_path is not None:
        for match in inspect_project(project_path, cleaned_task):
            data = match.to_dict()
            local_matches.append(data)
            evidence.append(
                {
                    "source_type": "local_project",
                    "title": data["path"],
                    "path": data["path"],
                    "excerpt": data["excerpt"],
                    "verification_status": "local_keyword_match_not_semantically_verified",
                    "content_sha256": hashlib.sha256(data["excerpt"].encode()).hexdigest(),
                }
            )

    if not local_only:
        try:
            github = GitHubResearch(token=os.getenv("GITHUB_TOKEN"))
            search_query = query_from_task(cleaned_task)
            candidates = github.search_repositories(search_query, limit=repository_limit)
            repositories = [candidate.to_dict() for candidate in candidates]
            # Inspect a small bounded number of READMEs to improve prior-art discovery.
            # README content remains untrusted and is never treated as proof of working code.
            for candidate in repositories[: min(repository_limit, 3)]:
                evidence.append(
                    {
                        "source_type": "github_repository_metadata",
                        "title": candidate["full_name"],
                        "url": candidate["url"],
                        "description": candidate["description"],
                        "text": candidate["description"],
                        "verification_status": "metadata_only_code_not_inspected",
                        "content_sha256": hashlib.sha256(candidate["url"].encode()).hexdigest(),
                    }
                )
                try:
                    readme = github.inspect_repository_readme(candidate["full_name"])
                    evidence.append(
                        {
                            "source_type": "github_readme",
                            "title": f"{readme['repository']} — {readme['title']}",
                            "url": readme["url"],
                            "text": readme["text"],
                            "verification_status": readme["verification_status"],
                            "content_sha256": readme["content_sha256"],
                        }
                    )
                    candidate["readme_status"] = readme["verification_status"]
                    candidate["readme_url"] = readme["url"]
                except (GitHubSearchError, ValueError) as exc:
                    candidate["readme_status"] = "unavailable"
                    candidate["readme_error"] = str(exc)[:200]
            if github.token:
                try:
                    code_candidates = github.search_code(
                        search_query, limit=min(repository_limit, 5)
                    )
                    for match in code_candidates[:2]:
                        try:
                            source_file = github.inspect_code_file(
                                match["repository"], match["path"]
                            )
                            evidence.append(
                                {
                                    "source_type": "github_source_file",
                                    "title": f"{source_file['repository']}:{source_file['path']}",
                                    "url": source_file["url"],
                                    "text": source_file["text"],
                                    "verification_status": source_file["verification_status"],
                                    "content_sha256": source_file["content_sha256"],
                                }
                            )
                            match["inspection_status"] = source_file["verification_status"]
                        except (GitHubSearchError, ValueError) as exc:
                            match["inspection_status"] = "unavailable"
                            match["inspection_error"] = str(exc)[:200]
                except (GitHubSearchError, ValueError) as exc:
                    errors.append({"source": "github_code_search", "error": str(exc)[:300]})
        except (GitHubSearchError, ValueError) as exc:  # Preserve local results on search failure.
            errors.append({"source": "github_repository_search", "error": str(exc)[:300]})

    inspector = WebInspector()
    for url in source_urls or []:
        try:
            item = inspector.inspect(url)
            evidence.append(item.to_dict())
        except (SourceFetchError, ValueError) as exc:
            errors.append({"source": url[:300], "error": str(exc)[:300]})

    packet = compile_context_packet(cleaned_task, evidence, max_tokens=max_tokens)
    if local_matches:
        recommendation = "ADAPT"
        rationale = (
            "Potentially relevant files exist in the local project. Inspect them before deciding "
            "whether to reuse or modify them; keyword matches are not proof of correctness."
        )
        status = "discovery_only"
    else:
        recommendation = "INVESTIGATE"
        rationale = (
            "Research did not establish a verified reusable implementation. Search coverage and "
            "source verification are incomplete, so Sage will not claim that nothing exists."
        )
        status = "insufficient_verification"

    if errors:
        status = "partial_research"
        if not local_matches:
            recommendation = "INVESTIGATE"

    return {
        "protocol": "SEP-0.2",
        "task": cleaned_task,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "recommendation": recommendation,
        "research_status": status,
        "rationale": rationale,
        "local_matches": local_matches,
        "repository_candidates": repositories,
        "code_candidates": code_candidates,
        "source_errors": errors,
        "evidence_packet": packet,
        "privacy": {
            "local_project_content_uploaded": False,
            "github_search_attempted": not local_only,
            "github_code_search_attempted": bool(os.getenv("GITHUB_TOKEN")) and not local_only,
            "github_query_note": (
                "A short keyword query derived from the task is sent to GitHub; up to three "
                "public repository READMEs are inspected. If GITHUB_TOKEN is configured, "
                "public code search is also attempted and up to two matching files may be "
                "fetched. Local project file contents are not uploaded."
                if not local_only
                else "Local-only mode: no GitHub search or README fetch is performed."
            ),
        },
        "limitations": [
            "Repository metadata is discovery evidence, not proof that code works.",
            "Local keyword matches are not semantic or behavioural verification.",
            "Token counts are approximate character-based estimates.",
            "No downloaded code is executed by this version.",
            "GitHub READMEs and inspected source files are discovery evidence, not proof of "
            "correctness.",
        ],
    }
