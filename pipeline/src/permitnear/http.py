"""A polite HTTP client for agency websites.

* identifies itself with a descriptive User-Agent,
* waits between requests to the same host,
* retries transient failures with exponential backoff.
"""

from __future__ import annotations

import io
import time
from collections.abc import Mapping
from urllib.parse import urlsplit

import httpx

from permitnear import __version__

# Keep this plain: some government firewalls reset connections when the
# User-Agent contains words such as "alert".
USER_AGENT = f"Permitnear/{__version__} (+https://github.com/lobojoel2003/Permitnear)"
RETRY_STATUS = {429, 500, 502, 503, 504, 520, 522, 524}
# Services with published or observed rate limits get more room between requests.
HOST_INTERVALS = {
    "frs-public.epa.gov": 2.5,
    "nominatim.openstreetmap.org": 1.1,  # usage policy: at most 1 request per second
}


def _retry_after(value: str | None, attempt: int) -> float:
    """Seconds to wait after HTTP 429: the server's Retry-After, capped at a minute."""
    try:
        return min(max(float(value or ""), 1.0), 60.0)
    except ValueError:
        return float(min(5 * 2**attempt, 60))


class FetchError(RuntimeError):
    """Raised when a page cannot be fetched after all retries."""


class HttpClient:
    def __init__(
        self,
        *,
        timeout: float = 45.0,
        retries: int = 3,
        min_interval: float = 1.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._client = client or httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.8"},
        )
        self._retries = retries
        self._min_interval = min_interval
        self._host_intervals = HOST_INTERVALS if min_interval else {}
        self._last_request: dict[str, float] = {}

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _throttle(self, url: str) -> None:
        host = urlsplit(url).netloc
        last = self._last_request.get(host)
        if last is not None:
            interval = self._host_intervals.get(host, self._min_interval)
            wait = interval - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
        self._last_request[host] = time.monotonic()

    def get(self, url: str, *, params: Mapping[str, str] | None = None) -> httpx.Response:
        error: Exception | None = None
        for attempt in range(self._retries + 1):
            self._throttle(url)
            try:
                response = self._client.get(url, params=params)
            except httpx.TransportError as exc:
                error = exc
            else:
                if response.status_code not in RETRY_STATUS:
                    if response.is_error:
                        raise FetchError(f"GET {url} -> HTTP {response.status_code}")
                    return response
                error = FetchError(f"GET {url} -> HTTP {response.status_code}")
                if response.status_code == 429 and attempt < self._retries:
                    time.sleep(_retry_after(response.headers.get("Retry-After"), attempt))
                    continue
            if attempt < self._retries:
                time.sleep(min(2**attempt, 20))
        raise FetchError(f"GET {url} failed after {self._retries + 1} attempts: {error}")

    def get_text(self, url: str, *, params: Mapping[str, str] | None = None) -> str:
        return self.get(url, params=params).text

    def get_json(self, url: str, *, params: Mapping[str, str] | None = None) -> object:
        return self.get(url, params=params).json()

    def get_pdf_text(self, url: str) -> str:
        """Download a PDF and return its text (empty string for scanned images)."""
        from pypdf import PdfReader

        response = self.get(url)
        if not response.content.startswith(b"%PDF"):
            raise FetchError(f"{url} did not return a PDF")
        reader = PdfReader(io.BytesIO(response.content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
