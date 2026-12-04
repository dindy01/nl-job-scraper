"""Generic HTML scraping (requests + BeautifulSoup) for sites with no JSON feed.

Each site gets a small parser function registered in PARSERS. companies.yaml picks one
with `parser:` and gives `list_url` (with `{page}` / `{offset}` placeholders when the
site paginates) plus paging options:
  first_page (default 1), max_pages (default 1), page_step (for offset paging).
Paging stops early when a page adds no job we haven't seen yet.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..models import clean, make_job

SOURCE = "html"


def _text(node) -> str:
    return clean(node.get_text(" ", strip=True)) if node else ""


def prodrive(soup, base):
    for a in soup.select("a.c-vacancy-tile"):
        yield (a["href"].rstrip("/").rsplit("/", 1)[-1], _text(a.select_one(".c-vacancy-tile__title")),
               urljoin(base, a["href"]), _text(a.select_one('[data-icon="location"]')))


def daf(soup, base):
    for item in soup.select(".vacancy-item"):
        a = item.select_one("a.js-vac-title") or item.select_one("a")
        if not a:
            continue
        yield (a["href"].rstrip("/").rsplit("/", 1)[-1], _text(a), urljoin(base, a["href"]),
               _text(item.select_one(".js-vac-metalocation")))


def ridder(soup, base):
    for a in soup.select("a.job-card-link"):
        loc = _text(a.select_one(".location-text"))
        yield (a["href"].rstrip("/").rsplit("/", 1)[-1], _text(a.select_one(".card-title")),
               urljoin(base, a["href"]), f"{loc}, Netherlands" if loc else "Netherlands")


def sioux(soup, base):
    for a in soup.select("a.act-item-job"):
        m = re.search(r"_(\d{5,})_\d+\.html", a["href"])
        title = _text(a.select_one(".act-item-title")) or a.get("title", "")
        yield (m.group(1) if m else a["href"], title, urljoin(base, a["href"]),
               _text(a.select_one(".vacancy-top-overlay")))


NL_PROVINCES = {"ZH", "NH", "NB", "UT", "GE", "OV", "LI", "FL", "GR", "DR", "ZE"}


def allseas_location(href: str) -> str:
    """SuccessFactors puts the location only in the URL:
    /job/DELFT-Network-Engineer-ZH-2612-PA/1165569955/      -> Delft, Netherlands
    /job/Nieuw-Vennep-Third-Mate-ZH/1458...                 -> Nieuw-Vennep, Netherlands
    /job/CHÂTEL-ST-DENIS-Group-...-FR-1618/...              -> Châtel-St-Denis
    A Dutch postcode (4 digits + 2 letters) or a Dutch province code at the end marks NL."""
    from urllib.parse import unquote
    slug = unquote(href).split("/job/", 1)[-1].split("/", 1)[0]
    tokens = slug.split("-")
    city = []
    for tok in tokens:
        if tok.isupper() and (len(tok) > 2 or tok == "ST"):
            city.append(tok)
        else:
            break
    if not city:  # mixed-case city such as Nieuw-Vennep
        city = tokens[:2] if tokens[0] in ("Nieuw", "Den", "Bergen") else tokens[:1]
    name = "-".join(city).title()
    nl = bool(re.search(r"-\d{4}-[A-Z]{2}$", slug)) or tokens[-1] in NL_PROVINCES
    return f"{name}, Netherlands" if nl else name


def allseas(soup, base):
    seen = set()
    for a in soup.select("a.jobTitle-link"):
        m = re.search(r"/(\d{6,})/?$", a["href"])
        job_id = m.group(1) if m else a["href"]
        if job_id in seen:            # SuccessFactors renders desktop + mobile copies
            continue
        seen.add(job_id)
        yield job_id, _text(a), urljoin(base, a["href"]), allseas_location(a["href"])


def ing(soup, base):
    for li in soup.select("li.search-results-item") or soup.select("#search-results-list > li"):
        a = li.select_one('a[href*="/job/"]')
        if not a:
            continue
        m = re.search(r"/(\d{6,})/?$", a["href"])
        title = _text(li.select_one("h2, h3")) or _text(a)
        loc = _text(li.select_one(".job-location")) or ""
        if not loc:
            parts = [p.strip() for p in li.get_text("|", strip=True).split("|")]
            loc = parts[1] if len(parts) > 1 else ""
        yield (m.group(1) if m else a["href"]), title, urljoin(base, a["href"]), loc


PARSERS = {"prodrive": prodrive, "daf": daf, "ridder": ridder, "sioux": sioux,
           "allseas": allseas, "ing": ing}


def parse(html: str, name: str, parser: str, base_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    return [make_job(SOURCE, name, job_id, title, url, loc)
            for job_id, title, url, loc in PARSERS[parser](soup, base_url) if title]


def fetch(company: dict, http) -> list[dict]:
    parser = company["parser"]
    list_url = company["list_url"]
    first = company.get("first_page", 1)
    max_pages = company.get("max_pages", 1)
    step = company.get("page_step", 1)
    # Some sites (OTYS/Sioux) keep the search in a server session: open the start URL first.
    if company.get("start_url"):
        http.get(company["start_url"])
    jobs: dict[str, dict] = {}
    for i in range(max_pages):
        page = first + i
        url = list_url.format(page=page, offset=(page - first) * step)
        batch = parse(http.get_text(url), company["name"], parser, url)
        new = [j for j in batch if j["id"] not in jobs]
        for j in new:
            jobs[j["id"]] = j
        if not new or "{" not in list_url:
            break
    return list(jobs.values())
