"""Greenhouse job board API: https://boards-api.greenhouse.io/v1/boards/<slug>/jobs"""
from ..models import iso_date, make_job

SOURCE = "greenhouse"


def fetch(company: dict, http) -> list[dict]:
    data = http.get_json(f"https://boards-api.greenhouse.io/v1/boards/{company['slug']}/jobs")
    return parse(data, company["name"])


def parse(data: dict, name: str) -> list[dict]:
    jobs = []
    for j in data.get("jobs", []):
        jobs.append(make_job(
            SOURCE, name, j["id"], j.get("title"), j.get("absolute_url"),
            (j.get("location") or {}).get("name"),
            iso_date(j.get("first_published") or j.get("updated_at")),
        ))
    return jobs
