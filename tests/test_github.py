import pytest

from research_intelligence_sage.github import GitHubResearch, GitHubSearchError, query_from_task


class FakeResponse:
    status_code = 200

    def json(self):
        return {
            "items": [
                {
                    "full_name": "example/auth-lib",
                    "description": "Authentication helper",
                    "html_url": "https://github.com/example/auth-lib",
                    "stargazers_count": 12,
                    "language": "Python",
                    "license": {"spdx_id": "MIT"},
                    "pushed_at": "2026-12-01T00:00:00Z",
                }
            ]
        }


def test_repository_search_maps_metadata(monkeypatch):
    def fake_get(*args, **kwargs):
        return FakeResponse()

    monkeypatch.setattr("research_intelligence_sage.github.httpx.get", fake_get)
    result = GitHubResearch().search_repositories("python auth", limit=1)
    assert result[0].full_name == "example/auth-lib"
    assert result[0].license_spdx == "MIT"
    assert result[0].verification_status == "metadata_only"


def test_code_search_requires_token():
    with pytest.raises(GitHubSearchError, match="requires GITHUB_TOKEN"):
        GitHubResearch().search_code("auth language:python")


def test_query_from_task_excludes_common_verbs():
    query = query_from_task("Please implement authentication using Python in our application")
    assert "implement" not in query
    assert "authentication" in query
    assert "python" in query


def test_search_rejects_empty_query():
    with pytest.raises(ValueError):
        GitHubResearch().search_repositories("   ")


def test_inspects_repository_readme_and_labels_it_unverified(monkeypatch):
    import base64

    markdown = b"# Auth Library\n\nA sample authentication project."
    payload = {
        "type": "file",
        "encoding": "base64",
        "content": base64.b64encode(markdown).decode(),
        "name": "README.md",
        "html_url": "https://github.com/example/auth-lib/blob/main/README.md",
    }

    class ReadmeResponse(FakeResponse):
        def json(self):
            return payload

    monkeypatch.setattr(
        "research_intelligence_sage.github.httpx.get", lambda *args, **kwargs: ReadmeResponse()
    )
    result = GitHubResearch().inspect_repository_readme("example/auth-lib")
    assert "Auth Library" in result["text"]
    assert result["verification_status"] == "readme_inspected_not_code_verified"


def test_readme_rejects_invalid_repository_identifier():
    with pytest.raises(ValueError, match="owner/name"):
        GitHubResearch().inspect_repository_readme("https://evil.example/x")


def test_readme_rejects_oversized_content(monkeypatch):
    import base64

    payload = {
        "type": "file",
        "encoding": "base64",
        "content": base64.b64encode(b"x" * 20).decode(),
        "name": "README.md",
        "html_url": "https://github.com/example/auth-lib",
    }

    class ReadmeResponse(FakeResponse):
        def json(self):
            return payload

    monkeypatch.setattr(
        "research_intelligence_sage.github.httpx.get", lambda *args, **kwargs: ReadmeResponse()
    )
    with pytest.raises(GitHubSearchError, match="inspection limit"):
        GitHubResearch().inspect_repository_readme("example/auth-lib", max_bytes=10)


def test_inspects_public_source_file_and_marks_unexecuted(monkeypatch):
    import base64

    source = b"def authenticate(user):\n    return user.is_valid()\n"
    payload = {
        "type": "file",
        "encoding": "base64",
        "content": base64.b64encode(source).decode(),
        "html_url": "https://github.com/example/auth-lib/blob/main/auth.py",
    }

    class SourceResponse(FakeResponse):
        def json(self):
            return payload

    monkeypatch.setattr(
        "research_intelligence_sage.github.httpx.get", lambda *args, **kwargs: SourceResponse()
    )
    result = GitHubResearch().inspect_code_file("example/auth-lib", "src/auth.py")
    assert "authenticate" in result["text"]
    assert result["verification_status"] == "source_inspected_not_executed"


def test_source_file_rejects_path_traversal():
    with pytest.raises(ValueError, match="safe relative path"):
        GitHubResearch(token="test").inspect_code_file("example/auth-lib", "../secrets.txt")


def test_search_code_maps_matches(monkeypatch):
    class CodeResponse(FakeResponse):
        def json(self):
            return {
                "items": [{
                    "name": "auth.py",
                    "path": "src/auth.py",
                    "html_url": "https://github.com/example/auth-lib/blob/main/src/auth.py",
                    "repository": {"full_name": "example/auth-lib"},
                }]
            }

    monkeypatch.setattr(
        "research_intelligence_sage.github.httpx.get", lambda *args, **kwargs: CodeResponse()
    )
    results = GitHubResearch(token="test").search_code("authenticate language:python")
    assert results[0]["repository"] == "example/auth-lib"
    assert results[0]["verification_status"] == "search_match_not_verified"
