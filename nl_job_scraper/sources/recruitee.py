"""Recruitee offers API: https://<slug>.recruitee.com/api/offers/
Companies on a custom domain set `base_url` instead (e.g. https://careers.itility.nl)."""
from ..models import iso_date, make_job

SOURCE = "recruitee"


def fetch(company: dict, http) -> list[dict]:
    base = company.get("base_url") or f"https://{company['slug']}.recruitee.com"
    data = http.get_json(base.rstrip("/") + "/api/offers/")
    return parse(data, company["name"])


def parse(data: dict, name: str) -> list[dict]:
    jobs = []
    for j in data.get("offers", []):
        if j.get("status") not in (None, "published"):
            continue
        loc = j.get("location") or ", ".join(x for x in (j.get("city"), j.get("country")) if x)
        if j.get("country_code"):
            loc = f"{loc}, {j['country_code'].upper()}"
        if j.get("remote"):
            loc += " (remote)"
        jobs.append(make_job(SOURCE, name, j["id"], j.get("title"), j.get("careers_url"),
                             loc, iso_date(j.get("published_at") or j.get("created_at"))))
    return jobs
