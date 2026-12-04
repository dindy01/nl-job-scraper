"""Sitecore Search (ASML careers).

ASML's find-your-job page gets an anonymous token from POST /api/search-token and
then queries https://discover-euc1.sitecorecloud.io/discover/v2/<domain> with the
widget id `asml_job_search`. This is exactly what the public page does in a browser.

companies.yaml keys: token_url, search_url, widget, page_uri, country (facet value).
"""
from ..models import iso_date, make_job

SOURCE = "sitecore"
PAGE = 50


def _body(company: dict, offset: int, country_filter: bool) -> dict:
    search = {"limit": PAGE, "offset": offset, "content": {}}
    if country_filter and company.get("country"):
        search["filter"] = {"type": "and", "filters": [
            {"name": "job_country", "type": "anyOf", "values": [company["country"]]}]}
    return {
        "context": {"page": {"uri": company["page_uri"]},
                    "locale": {"country": "us", "language": "en"}},
        "widget": {"items": [{"entity": "content", "rfk_id": company["widget"], "search": search}]},
    }


def fetch(company: dict, http) -> list[dict]:
    token = http.post_json(company["token_url"], json={"force": False})["accessToken"]
    headers = {"authorization": f"Bearer {token}", "Content-Type": "application/json"}
    jobs, offset = [], 0
    while True:
        data = http.post_json(company["search_url"], json=_body(company, offset, True), headers=headers)
        widget = data["widgets"][0]
        batch = parse(widget, company["name"])
        jobs += batch
        offset += PAGE
        if not batch or offset >= (widget.get("total_item") or 0) or offset >= 2000:
            return jobs


def parse(widget: dict, name: str) -> list[dict]:
    jobs = []
    for j in widget.get("content", []):
        loc = j.get("job_location") or ", ".join(
            x for x in (j.get("job_city"), j.get("job_country")) if x)
        if j.get("job_country") and j["job_country"] not in loc:
            loc = f"{loc}, {j['job_country']}"
        jobs.append(make_job(SOURCE, name, j.get("job_id") or j.get("id"), j.get("name"),
                             j.get("url"), loc, iso_date(j.get("job_date_posted"))))
    return jobs
