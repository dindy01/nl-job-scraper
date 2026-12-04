"""SmartRecruiters public postings API:
https://api.smartrecruiters.com/v1/companies/<slug>/postings?country=nl&offset=N&limit=100"""
from ..models import iso_date, make_job

SOURCE = "smartrecruiters"
PAGE = 100


def fetch(company: dict, http) -> list[dict]:
    jobs, offset = [], 0
    params = {"limit": PAGE}
    if company.get("country"):
        params["country"] = company["country"]
    while True:
        data = http.get_json(
            f"https://api.smartrecruiters.com/v1/companies/{company['slug']}/postings",
            params={**params, "offset": offset},
        )
        page = parse(data, company["name"], company["slug"])
        jobs += page
        offset += PAGE
        if not page or offset >= data.get("totalFound", 0) or offset >= 2000:
            return jobs


def parse(data: dict, name: str, slug: str) -> list[dict]:
    jobs = []
    for j in data.get("content", []):
        loc = j.get("location") or {}
        loc_text = ", ".join(x for x in (loc.get("city"), (loc.get("country") or "").upper()) if x)
        if loc.get("remote"):
            loc_text += " (remote)"
        jobs.append(make_job(
            SOURCE, name, j["id"], j.get("name"),
            f"https://jobs.smartrecruiters.com/{slug}/{j['id']}",
            loc_text, iso_date(j.get("releasedDate")),
        ))
    return jobs
