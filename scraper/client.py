"""HTTP client tipis di atas Scrapling ``Fetcher`` dengan rate-limit & retry sopan.

Situs siperindu.online menyajikan data lewat endpoint PHP berupa HTML murni
(bukan SPA / JS-render), jadi cukup HTTP request biasa. Tidak perlu browser
kecuali ada halaman yang benar-benar butuh render JS.
"""

from __future__ import annotations

import logging
import random
import time
from typing import Any, Optional

from scrapling.fetchers import Fetcher

from . import config

log = logging.getLogger("scraper")


class PoliteClient:
    """Wrapper ``Fetcher`` yang membatasi laju request dan mengulang saat gagal."""

    def __init__(
        self,
        base_url: str = config.BASE_URL,
        delay_range: tuple[float, float] = config.DEFAULT_DELAY_RANGE,
        retries: int = config.DEFAULT_RETRIES,
        timeout: int = config.REQUEST_TIMEOUT,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.delay_range = delay_range
        self.retries = retries
        self.timeout = timeout
        self._last_request_at: Optional[float] = None

    # -- internal helpers -------------------------------------------------
    def _url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return f"{self.base_url}/{path.lstrip('/')}"

    def _throttle(self) -> None:
        if self._last_request_at is None:
            return
        target = random.uniform(*self.delay_range)
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < target:
            time.sleep(target - elapsed)

    def _request(self, method: str, path: str, **kwargs: Any):
        url = self._url(path)
        last_exc: Optional[Exception] = None
        for attempt in range(1, self.retries + 1):
            self._throttle()
            try:
                fn = Fetcher.post if method == "POST" else Fetcher.get
                resp = fn(url, timeout=self.timeout, **kwargs)
                self._last_request_at = time.monotonic()
                if resp.status and resp.status >= 500:
                    raise RuntimeError(f"HTTP {resp.status} for {url}")
                log.info("%s %s -> %s (%d bytes)", method, url, resp.status, len(resp.html_content or ""))
                return resp
            except Exception as exc:  # noqa: BLE001 - retry any transport error
                self._last_request_at = time.monotonic()
                last_exc = exc
                wait = config.RETRY_BACKOFF * attempt + random.uniform(0, 1.0)
                log.warning(
                    "%s %s gagal (percobaan %d/%d): %s -> retry dalam %.1fs",
                    method, url, attempt, self.retries, exc, wait,
                )
                if attempt < self.retries:
                    time.sleep(wait)
        assert last_exc is not None
        raise last_exc

    # -- public API -------------------------------------------------------
    def get(self, path: str, params: Optional[dict] = None, **kwargs: Any):
        if params:
            kwargs["params"] = params
        return self._request("GET", path, **kwargs)

    def post(self, path: str, data: Optional[dict] = None, **kwargs: Any):
        return self._request("POST", path, data=data or {}, **kwargs)

    def get_bytes(self, path: str, params: Optional[dict] = None) -> tuple[bytes, dict]:
        """GET biner (untuk file .xls/.csv). Mengembalikan (bytes, headers)."""
        url = self._url(path)
        self._throttle()
        try:
            resp = Fetcher.get(url, params=params or {}, timeout=self.timeout)
        finally:
            self._last_request_at = time.monotonic()
        headers = {k.lower(): v for k, v in dict(getattr(resp, "headers", {}) or {}).items()}
        return (resp.body or b""), headers
