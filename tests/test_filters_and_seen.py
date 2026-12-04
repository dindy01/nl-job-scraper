from datetime import date

import pytest

from nl_job_scraper import filters
from nl_job_scraper.models import iso_date, make_job, workday_posted
from nl_job_scraper.seen import Seed, diff, norm_url


@pytest.mark.parametrize("title", [
    "Senior Software Engineer", "Sr. Data Engineer", "Tech Lead Payments", "Principal Engineer",
    "Staff Engineer", "Engineering Manager", "Director of Engineering", "Head of Data",
    "Team Lead - Backend",
])
def test_senior_titles_dropped(title):
    assert filters.is_too_senior(title)


@pytest.mark.parametrize("title", [
    "Junior Software Engineer", "Graduate Software Engineer 2027", "Software Engineer",
    "Data Engineer", "Internship: Embedded Software", "DevOps Engineer", "Leading-edge ML Engineer",
    "Test Automation Engineer", "Staffing Coordinator",
])
def test_other_titles_kept(title):
    assert not filters.is_too_senior(title)


@pytest.mark.parametrize("loc", [
    "Amsterdam, Netherlands", "Eindhoven (NL)", "Veldhoven, Netherlands", "The Netherlands - Eindhoven",
    "Utrecht Croeselaan 18 (Netherlands)", "Amsterdam, The Netherlands, NL", "Remote - Netherlands",
    "Delft", "'s-Hertogenbosch", "Best", "Rotterdam, NL", "Den Haag",
])
def test_nl_locations(loc):
    assert filters.is_nl(loc)


@pytest.mark.parametrize("loc", [
    "London, UK", "Westerlo (BE)", "San Francisco, CA", "Remote", "Remote - EMEA", "Berlin, Germany",
    "Cluj-Napoca", "Erlangen", "", "Bestwig, Germany", "Jackson, MS",
])
def test_non_nl_locations(loc):
    assert not filters.is_nl(loc)


def test_keep_uses_nl_only_flag():
    job = make_job("workday", "NXP", "R-1", "Software Engineer", "https://x", "2 Locations")
    assert not filters.keep(job)
    assert filters.keep(job, {"nl_only": True})
    senior = make_job("workday", "NXP", "R-2", "Senior Software Engineer", "https://x", "Eindhoven")
    assert not filters.keep(senior, {"nl_only": True})


def test_dates():
    assert iso_date("2026-11-26T11:17:00+0000") == "2026-11-26"
    assert iso_date(1796398803000) == iso_date(1796398803)
    assert iso_date(None) is None
    today = date(2026, 12, 4)
    assert workday_posted("Posted Today", today) == "2026-12-04"
    assert workday_posted("Posted Yesterday", today) == "2026-12-03"
    assert workday_posted("Posted 30+ Days Ago", today) == "2026-11-04"
    assert workday_posted("", today) is None


def job(company="ASML", jid="J-00351686", title="Software Engineer", url="https://www.asml.com/en/careers/find-your-job/x-j00351686"):
    return make_job("sitecore", company, jid, title, url, "Veldhoven")


def test_seed_matches_by_url_company_title_and_id():
    seed = Seed({
        "urls": ["https://jobs.eu.lever.co/tomtom/38bcb97c-6e92-4628-b7cd-fda2bef31206/"],
        "company_titles": ["Booking.com|Full Stack Software Engineer I", "Thales, Hengelo|Software Platform Engineer"],
        "id_tokens": ["J-00351686", "352516", "38bcb97c"],
        "short_ids": ["14791"],
    })
    assert seed.matches(make_job("lever", "TomTom", "38bcb97c-6e92-4628-b7cd-fda2bef31206", "Junior SE",
                                 "http://jobs.eu.lever.co/tomtom/38bcb97c-6e92-4628-b7cd-fda2bef31206"))
    assert seed.matches(make_job("jibe", "Booking.com", "99999", "Full Stack Software Engineer I", "https://b/99999"))
    assert seed.matches(make_job("jibe", "Booking.com", "14791", "Other title", "https://b/14791"))
    assert seed.matches(job())                                   # ASML id
    assert seed.matches(job(jid="J-1", url="https://www.asml.com/en/careers/find-your-job/y-j00351686"))
    assert seed.matches(make_job("html", "Sioux", "352516", "SE", "https://vacancy.sioux.eu/v_352516_31.html"))
    # id tokens must not match inside longer numbers
    assert not seed.matches(make_job("greenhouse", "Databricks", "13525169", "SE", "https://gh/13525169"))
    assert not seed.matches(make_job("jibe", "Booking.com", "147912", "Other", "https://b/147912"))
    assert not seed.matches(job(jid="J-00999999", url="https://www.asml.com/x-j00999999"))


def test_diff_marks_seen_and_respects_seed():
    seen = {"sitecore:ASML:old"}
    jobs = [job(jid="old"), job(jid="J-1", url="https://a/1"), job(jid="J-2", url="https://seeded/2")]
    new, seeded = diff(jobs, seen, Seed({"urls": ["https://seeded/2"]}))
    assert [j["id"] for j in new] == ["sitecore:ASML:J-1"]
    assert seeded == 1
    assert seen == {"sitecore:ASML:old", "sitecore:ASML:J-1", "sitecore:ASML:J-2"}
    again, _ = diff(jobs, seen, Seed())
    assert again == []


def test_norm_url():
    assert norm_url("HTTPS://www.Example.com/a/b/?x=1#y") == "example.com/a/b"
