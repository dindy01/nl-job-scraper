import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(ROOT))


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def fixture_json(name: str):
    return json.loads(fixture_text(name))


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


class FakeHttp:
    """Stands in for nl_job_scraper.http.Http. `routes` maps a URL substring to a
    payload (dict/list/str) or to a callable(url, kwargs) -> payload."""

    def __init__(self, routes: dict):
        self.routes = routes
        self.calls = []
        self.requests_made = 0

    def _lookup(self, method, url, kwargs):
        self.calls.append((method, url, kwargs))
        self.requests_made += 1
        for key, payload in self.routes.items():
            if key in url:
                if isinstance(payload, Exception):
                    raise payload
                return payload(url, kwargs) if callable(payload) else payload
        raise AssertionError(f"no fake route for {url}")

    def get(self, url, **kw):
        return FakeResponse(self._lookup("GET", url, kw))

    def get_json(self, url, **kw):
        return self._lookup("GET", url, kw)

    def post_json(self, url, **kw):
        return self._lookup("POST", url, kw)

    def get_text(self, url, **kw):
        return self._lookup("GET", url, kw)


@pytest.fixture
def fake_http():
    return FakeHttp
