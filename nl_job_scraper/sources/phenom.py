"""Phenom career sites (careers.thalesgroup.com, careers.signify.com, careers.philips.com).

These are front ends for the companies' Workday tenants. Their search page calls
POST https://<site>/widgets with ddoKey "refineSearch"; with selected_fields
{"country": ["Netherlands"]} and size 100 one request returns every NL job.

Used as the fallback when Workday rate-limits the runner (see workday.py). Jobs keep
source "workday" and the Workday requisition id, so seen_ids stay the same whichever
path delivered them.

companies.yaml (inside a workday entry):
  phenom: {base_url: https://careers.thalesgroup.com, page_id: page18, country: Netherlands}
"""
from __future__ import annotations

import re

from ..models import iso_date, make_job

SOURCE = "workday"
PAGE = 100


def _body(cfg: dict, offset: int) -> dict:
    locale = cfg.get("locale", "en_global")
    return {
        "lang": locale, "deviceType": "desktop", "country": locale.split("_", 1)[-1],
        "pageName": "search-results", "ddoKey": "refineSearch", "sortBy": "Most recent",
        "subsearch": "", "from": offset, "jobs": True, "counts": True, "all_fields": ["country"],
        "size": PAGE, "clearAll": False, "jdsource": "facets", "isSliderEnable": False,
        "pageId": cfg["page_id"], "siteType": "external", "keywords": "", "global": True,
        "selected_fields": {"country": [cfg.get("country", "Netherlands")]}, "locationData": {},
    }


def fetch(company: dict, http) -> list[dict]:
    cfg = company["phenom"]
    url = cfg["base_url"].rstrip("/") + "/widgets"
    jobs, offset = [], 0
    while True:
        data = http.post_json(url, json=_body(cfg, offset), headers={"Content-Type": "application/json"})
        block = data.get("refineSearch") or {}
        batch = parse(block, company["name"], cfg.get("country", "Netherlands"))
        jobs += batch
        offset += PAGE
        if not batch or offset >= (block.get("totalHits") or 0) or offset >= 2000:
            return jobs


def parse(block: dict, name: str, country: str = "Netherlands") -> list[dict]:
    jobs = []
    for j in (block.get("data") or {}).get("jobs", []):
        url = re.sub(r"/apply/?(\?.*)?$", "", j.get("applyUrl") or "")
        locs = j.get("multi_location") or [j.get("location") or j.get("cityStateCountry") or ""]
        nl = [l for l in locs if country.lower() in l.lower()] or locs
        loc = nl[0]
        if country.lower() not in loc.lower():
            loc = f"{loc} ({country})"
        if len(locs) > 1:
            loc += f" (+{len(locs) - 1} more)"
        jobs.append(make_job(SOURCE, name, j.get("jobId") or j.get("reqId"), j.get("title"),
                             url, loc, iso_date(j.get("postedDate") or j.get("dateCreated"))))
    return jobs
