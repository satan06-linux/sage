import pytest

from research_intelligence_sage.security import UnsafeURLError
from research_intelligence_sage.web import SourceFetchError, WebInspector


def test_inspects_html_and_removes_script_content(monkeypatch):
    monkeypatch.setattr(
        "research_intelligence_sage.web.validate_public_http_url",
        lambda url: url,
    )
    inspector = WebInspector(max_text_chars=1000)
    inspector._request_once = lambda url: (
        200,
        {"content-type": "text/html; charset=utf-8"},
        b"<html><head><title>Example Docs</title><script>bad()</script></head>"
        b"<body><main><h1>Authentication</h1><p>Use secure tokens.</p></main></body></html>",
    )
    result = inspector.inspect("https://example.com")
    assert result.title == "Example Docs"
    assert "Authentication" in result.text
    assert "bad()" not in result.text
    assert len(result.content_sha256) == 64


def test_revalidates_redirect_destination(monkeypatch):
    calls = []

    def validate(url):
        calls.append(url)
        if "internal" in url:
            raise UnsafeURLError("blocked redirect")
        return url

    monkeypatch.setattr("research_intelligence_sage.web.validate_public_http_url", validate)
    inspector = WebInspector()
    inspector._request_once = lambda url: (302, {"location": "http://internal/"}, b"")
    with pytest.raises(UnsafeURLError, match="blocked"):
        inspector.inspect("https://example.com")
    assert any("internal" in item for item in calls)


def test_rejects_unsupported_content_type(monkeypatch):
    monkeypatch.setattr(
        "research_intelligence_sage.web.validate_public_http_url", lambda url: url
    )
    inspector = WebInspector()
    inspector._request_once = lambda url: (200, {"content-type": "application/pdf"}, b"pdf")
    with pytest.raises(SourceFetchError, match="Unsupported content type"):
        inspector.inspect("https://example.com/file.pdf")


def test_inspects_json_as_text_without_html_parsing(monkeypatch):
    monkeypatch.setattr(
        "research_intelligence_sage.web.validate_public_http_url", lambda url: url
    )
    inspector = WebInspector()
    inspector._request_once = lambda url: (
        200, {"content-type": "application/json; charset=utf-8"},
        b'{"status":"ok","items":[1,2,3]}',
    )
    result = inspector.inspect("https://api.example.com/status")
    assert '"status":"ok"' in result.text
    assert result.metadata["content_type"] == "application/json"

class FakeStreamingResponse:
    def __init__(self, status_code=200, headers=None, chunks=None):
        self.status_code = status_code
        self.headers = headers or {"content-type": "text/plain"}
        self._chunks = chunks or [b"hello"]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def iter_bytes(self):
        yield from self._chunks


def test_request_once_streams_response_and_disables_environment_proxy(monkeypatch):
    calls = {}

    def fake_stream(method, url, **kwargs):
        calls.update(kwargs)
        return FakeStreamingResponse(chunks=[b"hello", b" world"])

    monkeypatch.setattr("research_intelligence_sage.web.httpx.stream", fake_stream)
    status, headers, body = WebInspector()._request_once("https://example.com")
    assert status == 200
    assert headers["content-type"] == "text/plain"
    assert body == b"hello world"
    assert calls["trust_env"] is False
    assert calls["follow_redirects"] is False


def test_request_once_rejects_oversized_response(monkeypatch):
    monkeypatch.setattr(
        "research_intelligence_sage.web.httpx.stream",
        lambda *args, **kwargs: FakeStreamingResponse(chunks=[b"12345", b"67890"]),
    )
    with pytest.raises(SourceFetchError, match="exceeded"):
        WebInspector(max_bytes=8)._request_once("https://example.com")


def test_request_once_rejects_http_error(monkeypatch):
    monkeypatch.setattr(
        "research_intelligence_sage.web.httpx.stream",
        lambda *args, **kwargs: FakeStreamingResponse(status_code=503),
    )
    with pytest.raises(SourceFetchError, match="HTTP 503"):
        WebInspector()._request_once("https://example.com")
