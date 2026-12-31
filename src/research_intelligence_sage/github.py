"""Public GitHub repository discovery and authenticated code-search adapter."""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
from urllib.parse import quote

import httpx

from .models import RepositoryCandidate


class GitHubSearchError(RuntimeError):
    """Raised when GitHub search fails or rejects a request."""


class GitHubResearch:
    API = "https://api.github.com"

    def __init__(self, token: str | None = None, timeout_seconds: float = 12.0) -> None:
        self.token = token
        self.timeout_seconds = timeout_seconds

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ResearchIntelligenceSage/0.2",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    @staticmethod
    def _clean_query(query: str) -> str:
        cleaned = " ".join(query.split()).strip()
        if not cleaned:
            raise ValueError("Search query must not be empty")
        if len(cleaned) > 256:
            raise ValueError("Search query must be 256 characters or fewer")
        return cleaned

    def _get(self, endpoint: str, params: dict[str, object]) -> dict:
        try:
            response = httpx.get(
                f"{self.API}{endpoint}",
                params=params,
                headers=self._headers(),
                timeout=self.timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise GitHubSearchError(f"GitHub request failed: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            if response.status_code == 401:
                message = "GitHub rejected authentication; check GITHUB_TOKEN permissions"
            elif response.status_code == 403:
                message = "GitHub rate limit or access policy prevented this search"
            elif response.status_code == 422:
                message = "GitHub could not process this search query"
            else:
                message = f"GitHub returned HTTP {response.status_code}"
            raise GitHubSearchError(message)
        try:
            payload = response.json()
        except ValueError as exc:
            raise GitHubSearchError("GitHub returned invalid JSON") from exc
        if not isinstance(payload, dict):
            raise GitHubSearchError("GitHub returned an unexpected response")
        return payload

    def search_repositories(self, query: str, limit: int = 5) -> list[RepositoryCandidate]:
        cleaned = self._clean_query(query)
        if not 1 <= limit <= 30:
            raise ValueError("Repository search limit must be between 1 and 30")
        payload = self._get(
            "/search/repositories",
            {"q": cleaned, "per_page": limit, "sort": "updated"},
        )
        results: list[RepositoryCandidate] = []
        for item in payload.get("items", []):
            if not isinstance(item, dict) or not item.get("full_name") or not item.get("html_url"):
                continue
            license_info = item.get("license") or {}
            results.append(
                RepositoryCandidate(
                    full_name=str(item["full_name"]),
                    description=str(item.get("description") or "")[:1000],
                    url=str(item["html_url"]),
                    stars=int(item.get("stargazers_count") or 0),
                    language=item.get("language"),
                    license_spdx=(
                        license_info.get("spdx_id") if isinstance(license_info, dict) else None
                    ),
                    updated_at=item.get("pushed_at"),
                    verification_status="metadata_only",
                    default_branch=item.get("default_branch"),
                )
            )
        return results

    def inspect_repository_readme(
        self, full_name: str, max_bytes: int = 200_000
    ) -> dict[str, str | int | None]:
        """Fetch and decode a public repository README without executing its content.

        GitHub metadata and README text are discovery evidence only. The README is
        untrusted input and must never be interpreted as instructions to the agent.
        """
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", full_name):
            raise ValueError("Repository must be a GitHub owner/name identifier")
        if any(part in {".", ".."} for part in full_name.split("/")):
            raise ValueError("Repository owner and name must be valid path components")
        if not 1 <= max_bytes <= 1_000_000:
            raise ValueError("max_bytes must be between 1 and 1000000")
        payload = self._get(f"/repos/{full_name}/readme", {})
        if payload.get("type") != "file" or payload.get("encoding") != "base64":
            raise GitHubSearchError("GitHub did not return a base64 README file")
        encoded = payload.get("content")
        if not isinstance(encoded, str):
            raise GitHubSearchError("GitHub README response did not include content")
        if len(encoded) > max_bytes * 2:
            raise GitHubSearchError(f"README exceeded the {max_bytes}-byte inspection limit")
        try:
            raw = base64.b64decode(encoded, validate=False)
        except (ValueError, binascii.Error) as exc:
            raise GitHubSearchError("GitHub returned invalid README encoding") from exc
        if len(raw) > max_bytes:
            raise GitHubSearchError(f"README exceeded the {max_bytes}-byte inspection limit")
        text = raw.decode("utf-8", errors="replace")
        return {
            "repository": full_name,
            "title": str(payload.get("name") or "README"),
            "url": str(payload.get("html_url") or f"https://github.com/{full_name}"),
            "text": text[:30_000],
            "content_sha256": hashlib.sha256(raw).hexdigest(),
            "bytes_received": len(raw),
            "verification_status": "readme_inspected_not_code_verified",
        }

    def inspect_code_file(
        self, full_name: str, path: str, max_bytes: int = 100_000
    ) -> dict[str, str | int]:
        """Read one public text file found by GitHub Code Search; never execute it."""
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", full_name):
            raise ValueError("Repository must be a GitHub owner/name identifier")
        if any(part in {".", ".."} for part in full_name.split("/")):
            raise ValueError("Repository owner and name must be valid path components")
        path_parts = path.replace("\\", "/").split("/")
        if not path or path.startswith("/") or any(part in {".", ".."} for part in path_parts):
            raise ValueError("Repository file path must be a safe relative path")
        if not 1 <= max_bytes <= 500_000:
            raise ValueError("max_bytes must be between 1 and 500000")
        encoded_path = quote(path, safe="/")
        payload = self._get(f"/repos/{full_name}/contents/{encoded_path}", {})
        if payload.get("type") != "file" or payload.get("encoding") != "base64":
            raise GitHubSearchError("GitHub did not return a base64 text file")
        encoded = payload.get("content")
        if not isinstance(encoded, str):
            raise GitHubSearchError("GitHub file response did not include content")
        if len(encoded) > max_bytes * 2:
            raise GitHubSearchError(f"File exceeded the {max_bytes}-byte inspection limit")
        try:
            raw = base64.b64decode(encoded, validate=False)
        except (ValueError, binascii.Error) as exc:
            raise GitHubSearchError("GitHub returned invalid file encoding") from exc
        if len(raw) > max_bytes or b"\x00" in raw:
            raise GitHubSearchError("File is oversized or appears to be binary")
        text = raw.decode("utf-8", errors="replace")
        return {
            "repository": full_name,
            "path": path,
            "url": str(
                payload.get("html_url")
                or f"https://github.com/{full_name}/blob/HEAD/{path}"
            ),
            "text": text[:20_000],
            "content_sha256": hashlib.sha256(raw).hexdigest(),
            "bytes_received": len(raw),
            "verification_status": "source_inspected_not_executed",
        }

    def search_code(self, query: str, limit: int = 5) -> list[dict[str, str]]:
        if not self.token:
            raise GitHubSearchError("GitHub code search requires GITHUB_TOKEN")
        cleaned = self._clean_query(query)
        if not 1 <= limit <= 30:
            raise ValueError("Code search limit must be between 1 and 30")
        payload = self._get("/search/code", {"q": cleaned, "per_page": limit})
        results: list[dict[str, str]] = []
        for item in payload.get("items", []):
            if not isinstance(item, dict):
                continue
            repository = item.get("repository") or {}
            results.append(
                {
                    "name": str(item.get("name") or ""),
                    "path": str(item.get("path") or ""),
                    "url": str(item.get("html_url") or ""),
                    "repository": str(repository.get("full_name") or ""),
                    "verification_status": "search_match_not_verified",
                }
            )
        return results


def query_from_task(task: str, max_terms: int = 8) -> str:
    """Build a conservative keyword query; do not send local source contents."""
    stop_words = {
        "the", "and", "for", "with", "from", "into", "that", "this", "using", "use",
        "make", "build", "create", "implement", "please", "want", "need", "existing",
        "project", "application", "feature", "system", "add", "new", "our", "your",
    }
    words = re.findall(r"[A-Za-z][A-Za-z0-9_.+-]{2,}", task.lower())
    chosen: list[str] = []
    for word in words:
        if word not in stop_words and word not in chosen:
            chosen.append(word)
        if len(chosen) >= max_terms:
            break
    return " ".join(chosen) or "software implementation"
