"""End-to-end run with fake HTTP: outputs, health statuses, stats row, and diffing."""
import csv
import json
import sys
from pathlib import Path

from conftest import FakeHttp, fixture_json

from nl_job_scraper.run import run

ROOT = Path(__file__).resolve().parent.parent

COMPANIES = """
companies:
  - name: Adyen
    type: greenhouse
    slug: adyen
  - name: Broken
    type: greenhouse
    slug: broken
  - name: Emptied
    type: recruitee
    slug: emptied
  - name: LinkedIn
    manual: true
    reason: ToS
"""


def make_http(emptied_payload):
    return FakeHttp({
        "boards/adyen/jobs": fixture_json("greenhouse_adyen.json"),
        "boards/broken/jobs": ConnectionError("boom"),
        "emptied.recruitee.com": emptied_payload,
    })


def test_full_run(tmp_path):
    data = tmp_path / "data"
    companies = tmp_path / "companies.yaml"
    companies.write_text(COMPANIES, encoding="utf-8")

    # run 1: Emptied has jobs
    rec = fixture_json("recruitee_micompany.json")
    res1 = run(data, companies, http=make_http(rec))
    health = json.loads((data / "health.json").read_text(encoding="utf-8"))
    assert health["companies"]["Adyen"]["status"] == "ok"
    assert health["companies"]["Broken"]["status"] == "error"
    assert "boom" in health["companies"]["Broken"]["message"]
    assert health["companies"]["Emptied"]["status"] == "ok"
    assert health["manual"] == {"LinkedIn": "ToS"}
    new1 = json.loads((data / "new_jobs.json").read_text(encoding="utf-8"))
    assert new1 and all(j["id"] for j in new1)
    assert len(new1) == res1["summary"]["new_jobs"]
    seen = json.loads((data / "seen_ids.json").read_text(encoding="utf-8"))
    assert {j["id"] for j in new1} <= set(seen)

    # run 2: Emptied now returns 0 -> zero_results alert; nothing is new
    run(data, companies, http=make_http({"offers": []}))
    health = json.loads((data / "health.json").read_text(encoding="utf-8"))
    emptied = health["companies"]["Emptied"]
    assert emptied["status"] == "zero_results"
    assert emptied["previous_count"] == len(rec["offers"])
    assert "Emptied" in health["alerts"] and "Broken" in health["alerts"]
    assert json.loads((data / "new_jobs.json").read_text(encoding="utf-8")) == []

    rows = list(csv.DictReader((data / "stats.csv").open(encoding="utf-8")))
    assert len(rows) == 2
    assert list(rows[0]) == ["date", "companies_ok", "companies_failed", "jobs_fetched", "new_jobs",
                             "new_jobs_json_chars", "est_tokens"]
    assert rows[0]["companies_ok"] == "2" and rows[0]["companies_failed"] == "1"
    assert int(rows[0]["new_jobs"]) == len(new1)
    assert int(rows[0]["est_tokens"]) == round(int(rows[0]["new_jobs_json_chars"]) / 4)
    assert rows[1]["new_jobs"] == "0" and rows[1]["companies_failed"] == "2"


def test_dry_run_writes_nothing(tmp_path):
    companies = tmp_path / "companies.yaml"
    companies.write_text(COMPANIES, encoding="utf-8")
    run(tmp_path / "data", companies, dry_run=True, http=make_http({"offers": []}))
    assert not any((tmp_path / "data").iterdir())


def test_companies_yaml_is_valid():
    import yaml
    from nl_job_scraper.sources import SOURCES
    doc = yaml.safe_load((ROOT / "companies.yaml").read_text(encoding="utf-8"))
    names = [c["name"] for c in doc["companies"]]
    assert len(names) == len(set(names))
    for c in doc["companies"]:
        if c.get("manual"):
            assert c.get("reason"), c["name"]
        else:
            assert c["type"] in SOURCES, c["name"]


def test_build_seed(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_seed
    text = """Seen on 24 Nov: ASML SE Java/C# J-00351686 (5+ yrs); NXP R-10067411; Thales R0347561;
Rabobank JR_00148260; Booking.com Full Stack Software Engineer I, req 14791; salary €3,500; 2026.
| Date | Title | Company | Link | Status |
|---|---|---|---|---|
| 2026-11-16 | Junior Software Engineer – Map Compilation Team | TomTom, Eindhoven | https://jobs.eu.lever.co/tomtom/38bcb97c-6e92 | CLOSED |
"""
    seed = build_seed.build(text)
    assert "https://jobs.eu.lever.co/tomtom/38bcb97c-6e92" in seed["urls"]
    assert "TomTom|Junior Software Engineer – Map Compilation Team" in seed["company_titles"]
    assert "TomTom|Map Compilation Team" in seed["company_titles"]
    for tok in ["J-00351686", "R-10067411", "R0347561", "JR_00148260"]:
        assert tok in seed["id_tokens"]
    assert "14791" in seed["short_ids"]
    assert "2026" not in seed["id_tokens"] and "3500" not in seed["id_tokens"]
