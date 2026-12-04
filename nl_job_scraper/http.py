"""Polite HTTP helper: one shared session, a delay before every request,
timeouts, and two retries on network errors / 429 / 5xx."""
from __future__ import annotations

import time

import requests

USER_AGENT = (
    "nl-job-scraper/1.0 (+https://github.com/dindy01/nl-job-scraper; "
    "personal job search, ~1 request/second)"
)
TIMEOUT = 30          # seconds per request
DELAY = 1.0           # seconds to wait before each request
RETRIES = 2           # extra attempts after the first one
RETRY_STATUSES = {429, 500, 502, 503, 504}


class Http:
    def __init__(self, delay: float = DELAY, retries: int = RETRIES, timeout: float = TIMEOUT):
        self.delay = delay
        self.retries = retries
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
            "Accept-Language": "en",
        })
        self.requests_made = 0

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        kwargs.setdefault("timeout", self.timeout)
        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            time.sleep(self.delay * (attempt + 1))
            try:
                self.requests_made += 1
                resp = self.session.request(method, url, **kwargs)
            except requests.RequestException as exc:
                last_exc = exc
                continue
            if resp.status_code in RETRY_STATUSES and attempt < self.retries:
                continue
            resp.raise_for_status()
            return resp
        assert last_exc is not None
        raise last_exc

    def get(self, url: str, **kwargs) -> requests.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> requests.Response:
        return self.request("POST", url, **kwargs)

    def get_json(self, url: str, **kwargs):
        return self.get(url, **kwargs).json()

    def post_json(self, url: str, **kwargs):
        return self.post(url, **kwargs).json()

    def get_text(self, url: str, **kwargs) -> str:
        resp = self.get(url, **kwargs)
        resp.encoding = resp.encoding or "utf-8"
        if resp.encoding.lower() == "iso-8859-1":  # requests' default when no charset
            resp.encoding = resp.apparent_encoding or "utf-8"
        return resp.text
