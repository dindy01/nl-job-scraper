"""Entry point: python -m nl_job_scraper [--only NAME ...] [--dry-run]

Fetches every company in companies.yaml, prefilters, diffs against data/seen_ids.json
and writes data/new_jobs.json, data/health.json and one row of data/stats.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import filters
from .http import Http
from .seen import Seed, diff, load_seen, save_seen
from .sources import SOURCES

ROOT = Path(__file__).resolve().parent.parent
STATS_FIELDS = ["date", "companies_ok", "companies_failed", "jobs_fetched", "new_jobs",
                "new_jobs_json_chars", "est_tokens"]


def load_companies(path: Path) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["companies"]


def health_entry(name: str, company: dict, count: int | None, kept: int | None,
                 prev: dict | None, error: str | None, now: str) -> dict:
    prev_count = (prev or {}).get("count")
    entry = {"type": company["type"], "count": count, "kept_nl_non_senior": kept,
             "previous_count": prev_count, "checked": now}
    if error:
        entry.update(status="error", message=error)
    elif count == 0:
        msg = (f"returned 0 jobs, {prev_count} last run - scraper probably broken"
               if prev_count else "returned 0 jobs")
        entry.update(status="zero_results", message=msg)
    else:
        entry.update(status="ok", message="")
    entry["last_ok"] = now if entry["status"] == "ok" else (prev or {}).get("last_ok")
    return entry


def run(data_dir: Path, companies_file: Path, only: list[str] | None = None,
        dry_run: bool = False, http: Http | None = None) -> dict:
    http = http or Http()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    data_dir.mkdir(parents=True, exist_ok=True)

    health_path = data_dir / "health.json"
    old_health = json.loads(health_path.read_text(encoding="utf-8")) if health_path.exists() else {}
    old_companies = old_health.get("companies", {})

    companies = load_companies(companies_file)
    health: dict[str, dict] = {}
    manual: dict[str, str] = {}
    kept_jobs: list[dict] = []
    fetched_total = 0

    for company in companies:
        name = company["name"]
        if only and name.lower() not in {o.lower() for o in only}:
            continue
        if company.get("manual"):
            manual[name] = company.get("reason", "")
            continue
        try:
            module = SOURCES[company["type"]]
            jobs = module.fetch(company, http)
            kept = [j for j in jobs if filters.keep(j, company)]
            fetched_total += len(jobs)
            kept_jobs += kept
            health[name] = health_entry(name, company, len(jobs), len(kept), old_companies.get(name), None, now)
            if company.get("_via") and health[name]["status"] == "ok":
                health[name]["message"] = company["_via"]
            print(f"[ok]    {name:<28} {len(jobs):>4} fetched, {len(kept):>3} kept {company.get('_via', '')}", flush=True)
        except Exception as exc:  # one broken company must never stop the run
            msg = f"{type(exc).__name__}: {exc}"[:300]
            health[name] = health_entry(name, company, None, None, old_companies.get(name), msg, now)
            print(f"[error] {name:<28} {msg}", flush=True)
            if "--debug" in sys.argv:
                traceback.print_exc()

    # de-duplicate (some boards list one job twice)
    unique = {j["id"]: j for j in kept_jobs}
    seen_path = data_dir / "seen_ids.json"
    seen = load_seen(seen_path)
    seed = Seed.load(data_dir / "seed_seen.json")
    new_jobs, seeded = diff(list(unique.values()), seen, seed)
    new_jobs.sort(key=lambda j: (j["company"].lower(), j["title"].lower()))

    new_json = json.dumps(new_jobs, indent=1, ensure_ascii=False)
    ok = sum(1 for h in health.values() if h["status"] == "ok")
    failed = len(health) - ok
    stats_row = {
        "date": now[:10], "companies_ok": ok, "companies_failed": failed,
        "jobs_fetched": fetched_total, "new_jobs": len(new_jobs),
        "new_jobs_json_chars": len(new_json), "est_tokens": round(len(new_json) / 4),
    }
    summary = {"generated": now, "companies_ok": ok, "companies_failed": failed,
               "jobs_fetched": fetched_total, "jobs_kept": len(unique), "new_jobs": len(new_jobs),
               "silenced_by_seed": seeded, "requests": http.requests_made}
    print(json.dumps(summary), flush=True)

    if dry_run:
        return {"summary": summary, "new_jobs": new_jobs, "health": health}

    # keep health rows of companies not scraped this run (--only)
    merged = {**old_companies, **health} if only else health
    health_doc = {"generated": now, "summary": summary,
                  "alerts": sorted(n for n, h in merged.items() if h["status"] != "ok"),
                  "companies": dict(sorted(merged.items())),
                  "manual": manual or old_health.get("manual", {})}
    health_path.write_text(json.dumps(health_doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (data_dir / "new_jobs.json").write_text(new_json + "\n", encoding="utf-8")
    save_seen(seen_path, seen)

    stats_path = data_dir / "stats.csv"
    write_header = not stats_path.exists()
    with stats_path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=STATS_FIELDS)
        if write_header:
            w.writeheader()
        w.writerow(stats_row)
    return {"summary": summary, "new_jobs": new_jobs, "health": health}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", nargs="*", help="company names to scrape (default: all)")
    ap.add_argument("--dry-run", action="store_true", help="fetch and print, write nothing")
    ap.add_argument("--debug", action="store_true", help="print tracebacks")
    ap.add_argument("--data-dir", default=str(ROOT / "data"))
    ap.add_argument("--companies", default=str(ROOT / "companies.yaml"))
    args = ap.parse_args(argv)
    run(Path(args.data_dir), Path(args.companies), args.only, args.dry_run)
    return 0
