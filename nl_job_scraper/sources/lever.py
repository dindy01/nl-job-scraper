"""Lever postings API. EU boards live on api.eu.lever.co, the rest on api.lever.co.
companies.yaml: `region: eu` for EU boards."""
from ..models import iso_date, make_job

SOURCE = "lever"


def fetch(company: dict, http) -> list[dict]:
    host = "api.eu.lever.co" if company.get("region") == "eu" else "api.lever.co"
    data = http.get_json(f"https://{host}/v0/postings/{company['slug']}", params={"mode": "json"})
    return parse(data, company["name"])


def parse(data: list, name: str) -> list[dict]:
    jobs = []
    for j in data:
        cats = j.get("categories") or {}
        locs = cats.get("allLocations") or [cats.get("location")]
        loc = " / ".join(l for l in locs if l)
        if j.get("country"):
            loc = f"{loc}, {j['country']}" if loc else j["country"]
        if j.get("workplaceType") == "remote":
            loc = f"{loc} (remote)"
        jobs.append(make_job(SOURCE, name, j["id"], j.get("text"), j.get("hostedUrl"),
                             loc, iso_date(j.get("createdAt"))))
    return jobs
