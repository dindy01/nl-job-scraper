"""seen_ids.json bookkeeping plus the one-off seed from the manual job log.

data/seed_seen.json (built by scripts/build_seed.py from the private job log) holds:
  urls            - job URLs already reported/applied/filtered
  company_titles  - "company|title" keys, normalised
  id_tokens       - requisition ids mentioned in the log (J-00351686, R0347561, JR_00148260 ...)
A fetched job that matches any of these is marked seen without being reported.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def norm(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"\(.*?\)", " ", text)          # drop "(m/f/d)", "(junior)" ...
    text = re.sub(r"[^a-z0-9+#]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def norm_url(url: str) -> str:
    url = (url or "").strip().lower()
    url = re.sub(r"^https?://(www\.)?", "", url)
    url = url.split("?")[0].split("#")[0]
    return url.rstrip("/")


def company_key(name: str) -> str:
    """First word of the company name: 'Booking.com' -> 'booking', 'ASML' -> 'asml'."""
    n = norm(name.replace(".", " "))
    return n.split(" ")[0] if n else ""


class Seed:
    def __init__(self, data: dict | None = None):
        data = data or {}
        self.urls = {norm_url(u) for u in data.get("urls", [])}
        self.company_titles = {self._ct(*k.split("|", 1)) for k in data.get("company_titles", []) if "|" in k}
        tokens = {t.lower() for t in data.get("id_tokens", []) if len(t) >= 6}
        tokens |= {re.sub(r"^j-", "j", t) for t in tokens}   # ASML URLs write J-00351686 as j00351686
        # A token must not be glued to other digits/letters: "352516" must not match "13525169".
        self.id_res = [re.compile(r"(?<![0-9a-z])" + re.escape(t) + r"(?![0-9a-z])") for t in tokens]
        self.short_ids = set(data.get("short_ids", []))   # exact native ids only (Booking reqs)

    @staticmethod
    def _ct(company: str, title: str) -> str:
        return f"{company_key(company)}|{norm(title)}"

    @classmethod
    def load(cls, path: Path) -> "Seed":
        if path.exists():
            return cls(json.loads(path.read_text(encoding="utf-8")))
        return cls()

    def matches(self, job: dict) -> bool:
        if norm_url(job.get("url", "")) in self.urls:
            return True
        if self._ct(job["company"], job["title"]) in self.company_titles:
            return True
        native_id = job["id"].split(":", 2)[-1].lower()
        if native_id in self.short_ids:
            return True
        haystack = f"{native_id} {job.get('url', '').lower()}"
        return any(r.search(haystack) for r in self.id_res)


def load_seen(path: Path) -> set[str]:
    if path.exists():
        return set(json.loads(path.read_text(encoding="utf-8")))
    return set()


def save_seen(path: Path, seen: set[str]) -> None:
    path.write_text(json.dumps(sorted(seen), indent=0, ensure_ascii=False) + "\n", encoding="utf-8")


def diff(jobs: list[dict], seen: set[str], seed: Seed) -> tuple[list[dict], int]:
    """Return (new jobs, how many were silenced by the seed). Mutates `seen`."""
    new, seeded = [], 0
    for job in jobs:
        if job["id"] in seen:
            continue
        seen.add(job["id"])
        if seed.matches(job):
            seeded += 1
            continue
        new.append(job)
    return new, seeded
