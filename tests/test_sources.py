"""Every source module parses a saved real response into the common job shape."""
import re

from conftest import FakeHttp, fixture_json, fixture_text

from nl_job_scraper.sources import (ashby, getnoticed, greenhouse, html, jibe, lever, recruitee,
                                    sitecore, sitemap, smartrecruiters, workday)

KEYS = {"id", "company", "title", "url", "location", "posted", "source"}


def check(jobs, source, company, n=None):
    assert jobs, "parser returned nothing"
    if n is not None:
        assert len(jobs) == n
    for j in jobs:
        assert set(j) == KEYS
        assert j["source"] == source
        assert j["company"] == company
        assert j["id"].startswith(f"{source}:{company}:")
        assert j["id"].split(":", 2)[2], "empty native id"
        assert j["title"] and j["title"] == j["title"].strip()
        assert j["url"].startswith("https://")
        assert j["posted"] is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", j["posted"])
    assert len({j["id"] for j in jobs}) == len(jobs), "duplicate ids"


def test_greenhouse():
    data = fixture_json("greenhouse_adyen.json")
    jobs = greenhouse.fetch({"name": "Adyen", "slug": "adyen"}, FakeHttp({"boards-api.greenhouse.io/v1/boards/adyen/jobs": data}))
    check(jobs, "greenhouse", "Adyen", len(data["jobs"]))
    assert any("Amsterdam" in j["location"] for j in jobs)


def test_lever_eu_host():
    data = fixture_json("lever_tomtom.json")
    http = FakeHttp({"api.eu.lever.co/v0/postings/tomtom": data})
    jobs = lever.fetch({"name": "TomTom", "slug": "tomtom", "region": "eu"}, http)
    check(jobs, "lever", "TomTom", len(data))
    assert http.calls[0][2]["params"] == {"mode": "json"}


def test_lever_global_host():
    http = FakeHttp({"https://api.lever.co/v0/postings/mendix": []})
    assert lever.fetch({"name": "Mendix", "slug": "mendix"}, http) == []


def test_ashby():
    data = fixture_json("ashby_prosus.json")
    jobs = ashby.fetch({"name": "Prosus", "slug": "prosus"}, FakeHttp({"job-board/prosus": data}))
    check(jobs, "ashby", "Prosus")


def test_recruitee_slug_and_custom_domain():
    data = fixture_json("recruitee_micompany.json")
    jobs = recruitee.fetch({"name": "MIcompany", "slug": "micompany"}, FakeHttp({"micompany.recruitee.com/api/offers/": data}))
    check(jobs, "recruitee", "MIcompany", len(data["offers"]))
    http = FakeHttp({"careers.itility.nl/api/offers/": data})
    recruitee.fetch({"name": "Itility", "base_url": "https://careers.itility.nl/"}, http)
    assert http.calls[0][1] == "https://careers.itility.nl/api/offers/"


def test_smartrecruiters_paginates():
    page = fixture_json("smartrecruiters_kpn.json")
    first = dict(page, totalFound=150)
    second = dict(page, totalFound=150, content=[dict(c, id=c["id"] + "x") for c in page["content"]])
    http = FakeHttp({"companies/KPN/postings": lambda url, kw: first if kw["params"]["offset"] == 0 else second})
    jobs = smartrecruiters.fetch({"name": "KPN", "slug": "KPN"}, http)
    assert len(http.calls) == 2
    check(jobs, "smartrecruiters", "KPN", 2 * len(page["content"]))
    assert jobs[0]["url"].startswith("https://jobs.smartrecruiters.com/KPN/")


def test_workday_paginates_and_sends_facets():
    page = fixture_json("workday_nxp.json")
    total = 25
    def route(url, kw):
        body = kw["json"]
        assert body["limit"] == 20 and body["searchText"] == ""
        assert body["appliedFacets"] == {"Location_Country": ["x"]}
        posts = [dict(p, bulletFields=[f"R-{body['offset'] + i:08d}"]) for i, p in enumerate(page["jobPostings"])]
        return {"total": total if body["offset"] == 0 else 0, "jobPostings": posts}
    http = FakeHttp({"/wday/cxs/nxp/careers/jobs": route})
    company = {"name": "NXP", "host": "nxp.myworkdayjobs.com", "tenant": "nxp", "site": "careers",
               "facets": {"Location_Country": ["x"]}, "location_hint": "Netherlands"}
    jobs = workday.fetch(company, http)
    assert [c[2]["json"]["offset"] for c in http.calls] == [0, 20]
    check(jobs, "workday", "NXP")
    assert all("Netherlands" in j["location"] for j in jobs)
    assert all(j["url"].startswith("https://nxp.myworkdayjobs.com/careers/job/") for j in jobs)


def test_workday_multi_location_text():
    data = {"total": 1, "jobPostings": [{"title": "Engineer", "externalPath": "/job/Nijmegen/Engineer_R-1",
                                         "locationsText": "3 Locations", "postedOn": "Posted Today",
                                         "bulletFields": ["R-10000001"]}]}
    [job] = workday.parse(data, "NXP", "h", "careers", "Netherlands")
    assert job["location"] == "Nijmegen (+2 more) (Netherlands)"
    assert job["id"] == "workday:NXP:R-10000001"


def test_jibe_booking():
    data = fixture_json("jibe_booking.json")
    jobs = jibe.fetch({"name": "Booking.com", "base_url": "https://jobs.booking.com", "location": "Netherlands"},
                      FakeHttp({"jobs.booking.com/api/jobs": data}))
    check(jobs, "jibe", "Booking.com", len(data["jobs"]))
    assert all("?" not in j["url"] for j in jobs)


def test_sitecore_asml():
    widget = fixture_json("sitecore_asml.json")
    http = FakeHttp({"/api/search-token": {"accessToken": "tok"}, "discover/v2": {"widgets": [widget]}})
    company = {"name": "ASML", "token_url": "https://www.asml.com/api/search-token",
               "search_url": "https://discover-euc1.sitecorecloud.io/discover/v2/1", "widget": "asml_job_search",
               "page_uri": "https://www.asml.com/en/careers/find-your-job", "country": "Netherlands"}
    jobs = sitecore.fetch(company, http)
    check(jobs, "sitecore", "ASML", len(widget["content"]))
    search_call = http.calls[1]
    assert search_call[2]["headers"]["authorization"] == "Bearer tok"
    filt = search_call[2]["json"]["widget"]["items"][0]["search"]["filter"]["filters"][0]
    assert filt == {"name": "job_country", "type": "anyOf", "values": ["Netherlands"]}
    assert all("Netherlands" in j["location"] for j in jobs)


def test_getnoticed_vdl_first_page_has_no_params():
    data = fixture_json("getnoticed_vdl.json")
    http = FakeHttp({"werkenbijvdl.nl/en/api/vacancy/": data})
    jobs = getnoticed.fetch({"name": "VDL", "base_url": "https://www.werkenbijvdl.nl/en"}, http)
    assert http.calls[0][2]["params"] == {"page": 1, "limit": 8}
    check(jobs, "getnoticed", "VDL", len(data["vacancies"]))


def test_sitemap_optiver():
    xml = fixture_text("sitemap_optiver.xml")
    company = {"name": "Optiver", "sitemap_url": "https://www.optiver.com/sitemap.xml",
               "url_pattern": "/join-us/jobs/[a-z0-9-]+/(?P<city>[a-z-]+)/(?P<slug>[a-z0-9-]+)/?$"}
    jobs = sitemap.fetch(company, FakeHttp({"sitemap.xml": xml}))
    check(jobs, "sitemap", "Optiver", 3)   # 2 Amsterdam + 1 London; the non-job URL is skipped
    assert sum(j["location"] == "Amsterdam" for j in jobs) == 2


def run_html(parser, fixture, name="Co"):
    return html.parse(fixture_text(fixture), name, parser, "https://example.com/list")


def test_html_prodrive():
    jobs = run_html("prodrive", "html_prodrive.html", "Prodrive Technologies")
    check(jobs, "html", "Prodrive Technologies", 3)
    assert all(j["location"] for j in jobs)


def test_html_daf():
    jobs = run_html("daf", "html_daf.html", "DAF Trucks")
    check(jobs, "html", "DAF Trucks")
    assert all(re.search(r"\((NL|BE)\)", j["location"]) for j in jobs)


def test_html_ridder():
    jobs = run_html("ridder", "html_ridder.html", "Ridder")
    check(jobs, "html", "Ridder", 3)
    assert all(j["location"].endswith("Netherlands") for j in jobs)


def test_html_sioux():
    jobs = run_html("sioux", "html_sioux.html", "Sioux")
    check(jobs, "html", "Sioux", 3)
    assert all(j["id"].split(":")[-1].isdigit() for j in jobs)


def test_html_allseas_dedupes_and_reads_location_from_url():
    jobs = run_html("allseas", "html_allseas.html", "Allseas")
    check(jobs, "html", "Allseas")
    assert all(j["location"] for j in jobs)


def test_allseas_location_rules():
    loc = html.allseas_location
    assert loc("/job/DELFT-Network-Engineer-ZH-2612-PA/1165569955/") == "Delft, Netherlands"
    assert loc("/job/Nieuw-Vennep-Third-Mate-ZH/1458/") == "Nieuw-Vennep, Netherlands"
    assert loc("/job/HEIJNINGEN-QC-Inspector-ZH-4794-TB/1/") == "Heijningen, Netherlands"
    assert "Netherlands" not in loc("/job/SPRING-Senior-Pipeline-Engineer-TX-77389/1/")
    assert "Netherlands" not in loc("/job/CH%C3%83%E2%80%9ATEL-ST-DENIS-Accountant-FR-1618/1/")


def test_html_ing():
    jobs = run_html("ing", "html_ing.html", "ING")
    check(jobs, "html", "ING", 3)
    assert all("Netherlands" in j["location"] for j in jobs)


def test_html_fetch_pages_until_nothing_new():
    page = fixture_text("html_prodrive.html")
    http = FakeHttp({"vacancies?page=": page})   # every page returns the same jobs
    company = {"name": "P", "parser": "prodrive", "list_url": "https://x/vacancies?page={page}", "max_pages": 9}
    jobs = html.fetch(company, http)
    assert len(http.calls) == 2      # page 2 added nothing new -> stop
    assert len(jobs) == 3


PHENOM_COMPANY = {"name": "Signify", "host": "lighting.wd3.myworkdayjobs.com", "tenant": "lighting",
                  "site": "jobs-and-careers", "location_hint": "Netherlands",
                  "phenom": {"base_url": "https://www.careers.signify.com", "page_id": "page7",
                             "country": "Netherlands"}}


def test_phenom_parse_keeps_workday_ids_and_urls():
    from nl_job_scraper.sources import phenom
    data = fixture_json("phenom_signify.json")
    http = FakeHttp({"careers.signify.com/widgets": data})
    jobs = phenom.fetch(dict(PHENOM_COMPANY), http)
    check(jobs, "workday", "Signify", 3)
    body = http.calls[0][2]["json"]
    assert body["selected_fields"] == {"country": ["Netherlands"]} and body["pageId"] == "page7"
    assert all(j["url"].startswith("https://lighting.wd3.myworkdayjobs.com/jobs-and-careers/job/") for j in jobs)
    assert not any(j["url"].endswith("/apply") for j in jobs)
    assert all("Netherlands" in j["location"] for j in jobs)


def test_workday_falls_back_to_phenom_on_429():
    import requests
    err = requests.HTTPError("429 Client Error: Too Many Requests")
    http = FakeHttp({"/wday/cxs/": err, "careers.signify.com/widgets": fixture_json("phenom_signify.json")})
    company = dict(PHENOM_COMPANY)
    jobs = workday.fetch(company, http)
    assert len(jobs) == 3 and jobs[0]["id"].startswith("workday:Signify:")
    assert "Phenom fallback" in company["_via"] and "429" in company["_via"]


def test_workday_without_fallback_raises():
    import pytest
    import requests
    http = FakeHttp({"/wday/cxs/": requests.HTTPError("429")})
    company = {k: v for k, v in PHENOM_COMPANY.items() if k != "phenom"}
    with pytest.raises(requests.HTTPError):
        workday.fetch(company, http)


RABO_COMPANY = {"name": "Rabobank", "host": "rabobank.wd3.myworkdayjobs.com", "tenant": "rabobank",
                "site": "jobs", "nl_only": True,
                "sitemap_fallback": {"url": "https://rabobank.jobs/sitemap.xml",
                                     "pattern": r"/(?:en/job|nl/vacature)/(?P<slug>[a-z0-9-]+)/(?P<id>JR_\d+)/?$",
                                     "prefer": "/en/job/", "location": "Location unknown"}}


def test_workday_falls_back_to_sitemap_on_429():
    import requests
    err = requests.HTTPError("429 Client Error: Too Many Requests")
    http = FakeHttp({"/wday/cxs/": err, "rabobank.jobs/sitemap.xml": fixture_text("sitemap_rabobank.xml")})
    company = dict(RABO_COMPANY)
    jobs = workday.fetch(company, http)
    check(jobs, "workday", "Rabobank", 2)   # nl+en copies merged, Portuguese postings and non-job URLs dropped
    by_id = {j["id"]: j for j in jobs}
    # same ids as the Workday API, so already-seen jobs don't come back as new
    assert set(by_id) == {"workday:Rabobank:JR_00148785", "workday:Rabobank:JR_00149238"}
    de = by_id["workday:Rabobank:JR_00148785"]
    assert de["url"] == "https://rabobank.jobs/en/job/junior-data-engineer-ecp/JR_00148785/"
    assert de["title"] == "Junior data engineer ecp" and de["posted"] == "2026-12-15"
    assert "sitemap fallback" in company["_via"] and "429" in company["_via"]
