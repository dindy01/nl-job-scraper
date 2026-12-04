"""Jibe / iCIMS Attract job sites (Booking.com uses jobs.booking.com).
The search page loads GET https://<host>/api/jobs?location=Netherlands&page=N&limit=100."""
from ..models import iso_date, make_job

SOURCE = "jibe"
PAGE = 100


def fetch(company: dict, http) -> list[dict]:
    base = company["base_url"].rstrip("/")
    jobs, page = [], 1
    while True:
        params = {"page": page, "limit": PAGE}
        if company.get("location"):
            params["location"] = company["location"]
        data = http.get_json(f"{base}/api/jobs", params=params)
        batch = parse(data, company["name"])
        jobs += batch
        total = data.get("totalCount") or 0
        if not batch or len(jobs) >= total or page >= 30:
            return jobs
        page += 1


def parse(data: dict, name: str) -> list[dict]:
    jobs = []
    for item in data.get("jobs", []):
        j = item.get("data", item)
        loc = j.get("full_location") or ", ".join(x for x in (j.get("city"), j.get("country")) if x)
        url = (j.get("meta_data") or {}).get("canonical_url") or j.get("apply_url")
        if url:
            url = url.split("?")[0]
        jobs.append(make_job(SOURCE, name, j.get("req_id") or j.get("slug"), j.get("title"),
                             url, loc, iso_date(j.get("posted_date") or j.get("create_date"))))
    return jobs
