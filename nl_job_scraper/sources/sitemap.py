"""Job URLs from an XML sitemap (Optiver). The URL pattern is a regex with named
groups `city` and `slug`; the title is rebuilt from the slug."""
import re

from ..models import iso_date, make_job

SOURCE = "sitemap"


def fetch(company: dict, http) -> list[dict]:
    xml = http.get_text(company["sitemap_url"])
    return parse(xml, company["name"], company["url_pattern"])


def parse(xml: str, name: str, url_pattern: str) -> list[dict]:
    pat = re.compile(url_pattern)
    jobs = []
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc_m = re.search(r"<loc>\s*([^<]+?)\s*</loc>", block)
        if not loc_m:
            continue
        url = loc_m.group(1)
        m = pat.search(url)
        if not m:
            continue
        slug = m.group("slug")
        city = m.groupdict().get("city") or ""
        title = re.sub(r"-\d+$", "", slug).replace("-", " ").strip().title()
        lastmod = re.search(r"<lastmod>([^<]+)</lastmod>", block)
        jobs.append(make_job(SOURCE, name, f"{city}/{slug}", title, url,
                             city.replace("-", " ").title(),
                             iso_date(lastmod.group(1)) if lastmod else None))
    return jobs
