"""Bounded extraction of accessible public HTML and text pages."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from .models import SourceEvidence
from .security import validate_public_http_url


class SourceFetchError(RuntimeError):
    """Raised when a public source cannot be safely retrieved."""


_REDIRECT_CODES = {301, 302, 303, 307, 308}
_ALLOWED_CONTENT_TYPES = {
    "text/html", "application/xhtml+xml", "text/plain", "text/markdown", "application/json"
}


class WebInspector:
    """Fetch a public page with redirect, timeout and response-size limits."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 12.0,
        max_bytes: int = 1_500_000,
        max_redirects: int = 4,
        max_text_chars: int = 30_000,
    ) -> None:
        if timeout_seconds <= 0 or max_bytes <= 0 or max_redirects < 0 or max_text_chars <= 0:
            raise ValueError("Fetcher limits must be positive (max_redirects may be zero)")
        self.timeout_seconds = timeout_seconds
        self.max_bytes = max_bytes
        self.max_redirects = max_redirects
        self.max_text_chars = max_text_chars

    def _request_once(self, url: str) -> tuple[int, dict[str, str], bytes]:
        """Perform one non-following request while enforcing a streaming byte limit."""
        chunks: list[bytes] = []
        total = 0
        try:
            with httpx.stream(
                "GET",
                url,
                timeout=self.timeout_seconds,
                follow_redirects=False,
                headers={
                    "User-Agent": (
                        "ResearchIntelligenceSage/0.2 "
                        "(+https://github.com/satan06-linux/sage)"
                    ),
                    "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1",
                },
                trust_env=False,
            ) as response:
                headers = {key.lower(): value for key, value in response.headers.items()}
                if response.status_code not in _REDIRECT_CODES and response.status_code >= 400:
                    raise SourceFetchError(f"Source returned HTTP {response.status_code}")
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > self.max_bytes:
                        raise SourceFetchError(f"Response exceeded {self.max_bytes} bytes")
                    chunks.append(chunk)
                return response.status_code, headers, b"".join(chunks)
        except httpx.TimeoutException as exc:
            raise SourceFetchError("Source request timed out") from exc
        except httpx.HTTPError as exc:
            raise SourceFetchError(f"HTTP request failed: {type(exc).__name__}") from exc

    def inspect(self, url: str) -> SourceEvidence:
        current = validate_public_http_url(url)
        response_headers: dict[str, str] = {}
        body = b""
        for redirect_count in range(self.max_redirects + 1):
            # Validate every hop, not only the initial URL.
            current = validate_public_http_url(current)
            status, response_headers, body = self._request_once(current)
            if status not in _REDIRECT_CODES:
                break
            location = response_headers.get("location")
            if not location:
                raise SourceFetchError("Redirect response did not include a Location header")
            if redirect_count >= self.max_redirects:
                raise SourceFetchError("Maximum redirect count exceeded")
            current = urljoin(current, location)
        else:  # pragma: no cover - loop always exits or raises
            raise SourceFetchError("Could not retrieve source")

        content_type = response_headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if content_type and content_type not in _ALLOWED_CONTENT_TYPES:
            raise SourceFetchError(f"Unsupported content type: {content_type}")
        encoding_match = re.search(
            r"charset=([\w-]+)", response_headers.get("content-type", ""), re.I
        )
        encoding = encoding_match.group(1) if encoding_match else "utf-8"
        try:
            raw_text = body.decode(encoding, errors="replace")
        except LookupError:
            raw_text = body.decode("utf-8", errors="replace")

        if content_type in {"text/plain", "text/markdown", "application/json"}:
            title = current
            extracted = raw_text
        else:
            soup = BeautifulSoup(raw_text, "html.parser")
            title = soup.title.get_text(" ", strip=True) if soup.title else current
            for node in soup(["script", "style", "noscript", "svg", "canvas", "iframe", "form"]):
                node.decompose()
            main = soup.find("main") or soup.find("article") or soup.body or soup
            extracted = main.get_text("\n", strip=True)

        lines = [re.sub(r"\s+", " ", line).strip() for line in extracted.splitlines()]
        extracted = "\n".join(line for line in lines if line)
        extracted = extracted[: self.max_text_chars]
        digest = hashlib.sha256(extracted.encode("utf-8")).hexdigest()
        return SourceEvidence(
            source_type="web",
            url=current,
            title=title[:300],
            text=extracted,
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            content_sha256=digest,
            verification_status="retrieved_not_verified",
            metadata={
                "http_status": status,
                "content_type": content_type or "unknown",
                "bytes_received": len(body),
                "truncated": len(extracted) >= self.max_text_chars,
            },
        )
