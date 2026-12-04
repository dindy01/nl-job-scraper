"""Ashby public posting API: https://api.ashbyhq.com/posting-api/job-board/<slug>"""
from ..models import iso_date, make_job

SOURCE = "ashby"


def fetch(company: dict, http) -> list[dict]:
    data = http.get_json(f"https://api.ashbyhq.com/posting-api/job-board/{company['slug']}")
    return parse(data, company["name"])


def parse(data: dict, name: str) -> list[dict]:
    jobs = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        parts = [j.get("location") or ""]
        for sec in j.get("secondaryLocations") or []:
            parts.append(sec.get("location") or "")
        addr = ((j.get("address") or {}).get("postalAddress") or {})
        if addr.get("addressCountry"):
            parts.append(addr["addressCountry"])
        loc = " / ".join(p for p in parts if p)
        if j.get("isRemote"):
            loc += " (remote)"
        jobs.append(make_job(SOURCE, name, j["id"], j.get("title"), j.get("jobUrl"),
                             loc, iso_date(j.get("publishedAt"))))
    return jobs
