import json
from pathlib import Path

from research_intelligence_sage.cli import main
from research_intelligence_sage.engine import run_preflight
from research_intelligence_sage.receipts import ReceiptStore


def test_local_preflight_is_honest_and_private(tmp_path: Path, monkeypatch):
    (tmp_path / "auth.py").write_text("def create_auth_token(): pass", encoding="utf-8")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    result = run_preflight(
        "create auth token",
        project_path=tmp_path,
        local_only=True,
        max_tokens=500,
    )
    assert result["recommendation"] == "ADAPT"
    assert result["research_status"] == "discovery_only"
    assert result["privacy"]["local_project_content_uploaded"] is False
    assert result["privacy"]["github_search_attempted"] is False
    assert "not proof of correctness" in result["rationale"]


def test_preflight_without_hits_does_not_claim_build(tmp_path: Path):
    result = run_preflight(
        "invent a completely new feature", project_path=tmp_path, local_only=True
    )
    assert result["recommendation"] == "INVESTIGATE"
    assert "nothing exists" in result["rationale"]


def test_receipt_store_saves_and_reads(tmp_path: Path):
    store = ReceiptStore(tmp_path / ".sage" / "receipts.sqlite3")
    receipt_id = store.save({"task": "test", "recommendation": "INVESTIGATE"})
    loaded = store.get(receipt_id)
    assert loaded["receipt_id"] == receipt_id
    assert loaded["task"] == "test"


def test_cli_local_only_preflight_prints_json(tmp_path: Path, capsys):
    (tmp_path / "main.py").write_text("def authentication(): pass", encoding="utf-8")
    code = main(["preflight", "authentication", "--project", str(tmp_path), "--local-only"])
    captured = capsys.readouterr()
    assert code == 0
    payload = json.loads(captured.out)
    assert payload["recommendation"] == "ADAPT"
    assert payload["receipt_id"]


def test_cli_missing_receipt_returns_error(tmp_path: Path, capsys):
    code = main(["show-receipt", "missing", "--project", str(tmp_path)])
    assert code == 1
    assert "Receipt not found" in capsys.readouterr().err


def test_online_preflight_inspects_repository_readmes(monkeypatch, tmp_path: Path):
    from research_intelligence_sage.models import RepositoryCandidate

    class FakeGitHub:
        token = None

        def __init__(self, token=None):
            self.token = token

        def search_repositories(self, query, limit=5):
            return [RepositoryCandidate(
                full_name="example/auth",
                description="Example authentication library",
                url="https://github.com/example/auth",
                stars=42,
                language="Python",
                license_spdx="MIT",
                updated_at="2026-12-01T00:00:00Z",
                default_branch="main",
            )]

        def inspect_repository_readme(self, full_name):
            return {
                "repository": full_name,
                "title": "README.md",
                "url": "https://github.com/example/auth/blob/main/README.md",
                "text": "Authentication library for Python applications.",
                "content_sha256": "abc123",
                "verification_status": "readme_inspected_not_code_verified",
            }

    monkeypatch.setattr("research_intelligence_sage.engine.GitHubResearch", FakeGitHub)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    result = run_preflight("authentication for Python", project_path=tmp_path, max_tokens=500)
    assert result["recommendation"] == "INVESTIGATE"
    assert result["repository_candidates"][0]["readme_status"] == (
        "readme_inspected_not_code_verified"
    )
    assert any(
        item["source_type"] == "github_readme"
        for item in result["evidence_packet"]["items"]
    )
    assert result["privacy"]["local_project_content_uploaded"] is False


def test_online_preflight_does_not_call_code_search_without_token(monkeypatch, tmp_path: Path):
    calls = {"code": 0}

    class FakeGitHub:
        token = None

        def __init__(self, token=None):
            self.token = token

        def search_repositories(self, query, limit=5):
            return []

        def search_code(self, query, limit=5):
            calls["code"] += 1
            raise AssertionError("code search should not run without a token")

    monkeypatch.setattr("research_intelligence_sage.engine.GitHubResearch", FakeGitHub)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    run_preflight("authentication", project_path=tmp_path, max_tokens=500)
    assert calls["code"] == 0


def test_preflight_limits_explicit_source_urls(tmp_path: Path):
    import pytest

    with pytest.raises(ValueError, match="At most five"):
        run_preflight(
            "research task",
            project_path=tmp_path,
            local_only=True,
            source_urls=[f"https://example{i}.org" for i in range(6)],
        )


def test_preflight_uses_code_search_only_when_token_is_configured(monkeypatch, tmp_path: Path):
    from research_intelligence_sage.models import RepositoryCandidate

    calls = {"code_search": 0, "inspect": 0}

    class FakeGitHub:
        def __init__(self, token=None):
            self.token = token

        def search_repositories(self, query, limit=5):
            return [RepositoryCandidate(
                full_name="example/auth", description="Auth",
                url="https://github.com/example/auth", stars=1, language="Python",
                license_spdx="MIT", updated_at=None, default_branch="main",
            )]

        def inspect_repository_readme(self, full_name):
            return {
                "repository": full_name, "title": "README.md",
                "url": "https://github.com/example/auth/blob/main/README.md",
                "text": "Authentication", "content_sha256": "readme",
                "verification_status": "readme_inspected_not_code_verified",
            }

        def search_code(self, query, limit=5):
            calls["code_search"] += 1
            return [{
                "name": "auth.py", "path": "src/auth.py",
                "url": "https://github.com/example/auth/blob/main/src/auth.py",
                "repository": "example/auth",
                "verification_status": "search_match_not_verified",
            }]

        def inspect_code_file(self, full_name, path):
            calls["inspect"] += 1
            return {
                "repository": full_name, "path": path,
                "url": "https://github.com/example/auth/blob/main/src/auth.py",
                "text": "def authenticate(): return True",
                "content_sha256": "source", "bytes_received": 32,
                "verification_status": "source_inspected_not_executed",
            }

    monkeypatch.setattr("research_intelligence_sage.engine.GitHubResearch", FakeGitHub)
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    result = run_preflight("authentication Python", project_path=tmp_path, max_tokens=500)
    assert calls == {"code_search": 1, "inspect": 1}
    assert result["code_candidates"][0]["inspection_status"] == "source_inspected_not_executed"
    assert any(
        item["source_type"] == "github_source_file"
        for item in result["evidence_packet"]["items"]
    )
    assert result["privacy"]["github_code_search_attempted"] is True
