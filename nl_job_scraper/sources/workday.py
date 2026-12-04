"""Workday candidate-experience API:
POST https://<host>/wday/cxs/<tenant>/<site>/jobs
     {"appliedFacets": {...}, "limit": 20, "offset": N, "searchText": ""}

companies.yaml keys: host, tenant, site, facets (optional, e.g. a Netherlands
country facet), location_hint (appended to the location text when the facet
already restricts results to NL, because Workday often only says "2 Locations").
"""
import re

from ..models import make_job, workday_posted

SOURCE = "workday"
PAGE = 20
MAX_JOBS = 2000


def fetch(company: dict, http) -> list[dict]:
    """Workday first; if it fails and the company has a Phenom front end, use that."""
    try:
        return fetch_workday(company, http)
    except Exception as exc:
        if not company.get("phenom"):
            raise
        from . import phenom
        jobs = phenom.fetch(company, http)
        company["_via"] = f"via Phenom fallback (Workday failed: {type(exc).__name__}: {str(exc)[:80]})"
        return jobs


def fetch_workday(company: dict, http) -> list[dict]:
    host, tenant, site = company["host"], company["tenant"], company["site"]
    url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    jobs, offset, total = [], 0, None
    while True:
        body = {"appliedFacets": company.get("facets") or {}, "limit": PAGE,
                "offset": offset, "searchText": ""}
        data = http.post_json(url, json=body, headers={"Content-Type": "application/json"})
        if total is None:
            total = data.get("total") or 0   # Workday only sends total on the first page
        page = parse(data, company["name"], host, site, company.get("location_hint"))
        jobs += page
        offset += PAGE
        if not page or offset >= total or offset >= MAX_JOBS:
            return jobs


def parse(data: dict, name: str, host: str, site: str, location_hint: str | None = None) -> list[dict]:
    jobs = []
    for j in data.get("jobPostings", []):
        path = j.get("externalPath") or ""
        job_id = (j.get("bulletFields") or [path.rsplit("_", 1)[-1]])[0]
        # Several bulletFields entries can exist; the req id is the one with digits.
        for b in j.get("bulletFields") or []:
            if any(c.isdigit() for c in b):
                job_id = b
                break
        loc = j.get("locationsText") or ""
        # "2 Locations" says nothing; the first location is in the path: /job/<City>/<Title>_<id>
        parts = path.split("/")
        if re.match(r"\d+ Locations", loc) and len(parts) > 2:
            loc = f"{parts[2].replace('-', ' ')} (+{int(loc.split()[0]) - 1} more)"
        if location_hint:
            loc = f"{loc} ({location_hint})" if loc else location_hint
        jobs.append(make_job(SOURCE, name, job_id, j.get("title"),
                             f"https://{host}/{site}{path}", loc,
                             workday_posted(j.get("postedOn"))))
    return jobs
