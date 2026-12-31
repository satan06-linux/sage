"""Bounded local project inventory; sensitive files are excluded by default."""

from __future__ import annotations

import os
import re
from pathlib import Path

from .models import LocalMatch

SKIP_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules", "__pycache__",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".idea", ".aws", ".ssh",
    ".gnupg", ".kube", ".docker", "dist", "build", "target",
}
SENSITIVE_NAMES = {
    ".env", ".env.local", ".env.production", "id_rsa", "id_ed25519", "credentials.json",
    "secrets.json", "service-account.json",
}
SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}
TEXT_SUFFIXES = {
    ".py", ".java", ".kt", ".kts", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".php", ".rb", ".swift", ".html", ".css",
    ".scss", ".json", ".yaml", ".yml", ".toml", ".md", ".txt", ".xml", ".sql",
    ".sh", ".ps1", ".gradle", ".properties", ".vue", ".svelte",
}


def _terms(query: str) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9_+-]{2,}", query.lower())
    return list(dict.fromkeys(words))[:20]


def inspect_project(
    root: str | Path,
    query: str,
    *,
    max_files: int = 2000,
    max_file_bytes: int = 512_000,
    max_results: int = 12,
) -> list[LocalMatch]:
    """Find potentially relevant local files without uploading their contents.

    Only relative paths and short excerpts are returned. Secret-like filenames and
    common environment/build directories are skipped; symlinks are not traversed.
    """
    project_root = Path(root).expanduser().resolve(strict=True)
    if not project_root.is_dir():
        raise ValueError("Project path must be a directory")
    terms = _terms(query)
    if not terms:
        return []

    matches: list[LocalMatch] = []
    visited = 0
    for current, dirnames, filenames in os.walk(project_root, followlinks=False):
        dirnames[:] = [
            name for name in dirnames
            if name not in SKIP_DIRS and not (Path(current) / name).is_symlink()
        ]
        for filename in filenames:
            path = Path(current) / filename
            if path.is_symlink() or filename.lower() in SENSITIVE_NAMES:
                continue
            if filename.lower().startswith(".env") and filename.lower() != ".env.example":
                continue
            if path.suffix.lower() in SENSITIVE_SUFFIXES:
                continue
            if (
                path.suffix.lower() not in TEXT_SUFFIXES
                and filename not in {"Dockerfile", "Makefile"}
            ):
                continue
            visited += 1
            if visited > max_files:
                break
            try:
                if path.stat().st_size > max_file_bytes:
                    continue
                raw = path.read_bytes()
                if b"\x00" in raw:
                    continue
                content = raw.decode("utf-8", errors="replace")
            except OSError:
                continue

            relative = path.relative_to(project_root).as_posix()
            haystack = f"{relative}\n{content}".lower()
            matched = [term for term in terms if term in haystack]
            if not matched:
                continue
            score = len(matched) * 2
            excerpt_lines: list[str] = []
            for line in content.splitlines():
                if any(term in line.lower() for term in matched):
                    excerpt_lines.append(line.strip()[:240])
                if len(excerpt_lines) >= 4:
                    break
            excerpt = "\n".join(excerpt_lines) or relative
            matches.append(LocalMatch(relative, score, matched, excerpt[:900]))
        if visited > max_files:
            break

    matches.sort(key=lambda item: (-item.score, item.path.lower()))
    return matches[:max_results]
