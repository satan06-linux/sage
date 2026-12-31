import pytest

from research_intelligence_sage.security import UnsafeURLError, validate_public_http_url


def test_rejects_non_http_schemes():
    with pytest.raises(UnsafeURLError):
        validate_public_http_url("file:///etc/passwd")


def test_rejects_localhost_without_dns(monkeypatch):
    with pytest.raises(UnsafeURLError, match="Localhost"):
        validate_public_http_url("http://localhost/admin")


def test_rejects_embedded_credentials(monkeypatch):
    with pytest.raises(UnsafeURLError, match="credentials"):
        validate_public_http_url("https://user:pass@example.com/path")


def test_rejects_non_default_ports(monkeypatch):
    with pytest.raises(UnsafeURLError, match="default"):
        validate_public_http_url("https://example.com:8443/")


def test_rejects_private_dns_resolution(monkeypatch):
    monkeypatch.setattr(
        "research_intelligence_sage.security.resolve_host_ips", lambda host: {"10.0.0.8"}
    )
    with pytest.raises(UnsafeURLError, match="Non-public"):
        validate_public_http_url("https://example.com/")


def test_accepts_public_dns_resolution_and_drops_fragment(monkeypatch):
    monkeypatch.setattr(
        "research_intelligence_sage.security.resolve_host_ips", lambda host: {"93.184.216.34"}
    )
    assert validate_public_http_url("https://example.com/path#section") == (
        "https://example.com/path"
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[fc00::1]/",
    ],
)
def test_rejects_non_public_ip_literals(url):
    with pytest.raises(UnsafeURLError):
        validate_public_http_url(url)
