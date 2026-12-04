"""Getnoticed career sites (werkenbijvdl.nl). The vacancy page loads
GET <base>/<lang>/api/vacancy/?page=N. The English side only lists English-language posts,
which is what we want."""
from ..models import iso_date, make_job

SOURCE = "getnoticed"


def fetch(company: dict, http) -> list[dict]:
    base = company["base_url"].rstrip("/")
    jobs, page = [], 1
    while True:
        data = _get_page(http, base, page)
        batch = parse(data, company["name"], base, company.get("detail_path", "vacancies"))
        jobs += batch
        meta = data.get("meta") or {}
        if not batch or page >= (meta.get("totalPageCount") or 1) or page >= 50:
            return jobs
        page += 1


def _get_page(http, base: str, page: int) -> dict:
    """The platform is picky about the query string: ?page=1 alone 404s, and from some
    networks the bare URL 404s too. Try the forms that have worked, in order."""
    headers = {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest",
               "Referer": f"{base}/vacancies"}
    variants = [{"page": page, "limit": 8}, None] if page == 1 else [{"page": page, "limit": 8}]
    last_exc = None
    for params in variants:
        try:
            return http.get_json(f"{base}/api/vacancy/", params=params, headers=headers)
        except Exception as exc:  # try the next form
            last_exc = exc
    raise last_exc


def parse(data: dict, name: str, base: str, detail_path: str = "vacancies") -> list[dict]:
    jobs = []
    for j in data.get("vacancies", []):
        loc = ", ".join(x for x in (j.get("city"), j.get("country")) if x)
        url = j.get("url") or f"{base}/{detail_path}/{j['id']}/{j.get('slug', '')}"
        jobs.append(make_job(SOURCE, name, j["id"], j.get("title"), url, loc,
                             iso_date(j.get("created"))))
    return jobs
